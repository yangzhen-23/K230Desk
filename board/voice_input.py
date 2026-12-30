"""One shared CanMV microphone. Only an explicit recording starts capture."""

import time
from math import sqrt
import deepseek

_CHUNK = deepseek.RATE // 25
_FRAME = _CHUNK * 4  # 40 ms of stereo PCM16
_WAIT_FRAMES = 125  # 5 s to begin speaking
_QUIET_FRAMES = 20  # 800 ms of silence ends the utterance
_audio = None
_owner = None


def _rms(buf, offset):
    # The 01Studio board wires the microphone to the right channel. Ignore
    # DC bias and sample every third pair to keep the capture thread light.
    total = squares = count = 0
    for i in range(offset + 2, offset + _FRAME, 12):
        sample = buf[i] | (buf[i+1] << 8)
        if sample >= 32768:
            sample -= 65536
        total += sample
        squares += sample * sample
        count += 1
    return int(sqrt((squares * count - total * total) // (count * count)))


class _Speech:
    """Track a single utterance in 40 ms frames, regardless of read size."""

    def __init__(self):
        self.floor = None
        self.run = 0
        self.start = None
        self.last = 0

    def feed(self, index, volume):
        # Initial DMA reads can be zero-filled while the microphone starts.
        if self.floor is None or (self.floor == 0 and index < 3):
            self.floor = volume
        threshold = max(64, self.floor * 5 // 2)
        if self.start is not None:
            # Hysteresis keeps quieter syllables in the same utterance.
            threshold = max(42, self.floor * 8 // 5)
        if volume >= threshold:
            self.run += 1
            if self.start is None and self.run >= 3:
                # Include 240 ms of lead-in for quiet initial consonants.
                self.start = max(0, index - 8)
            if self.start is not None and (self.run >= 2 or index - self.last <= 2):
                # Isolated clicks during trailing silence needn't restart the timer.
                self.last = index
        else:
            # A person may already be speaking when the stream opens.
            # A sustained loud opening followed by a steep drop is speech.
            if (self.start is None and 3 <= index <= 25 and
                    self.floor >= 64 and volume * 4 < self.floor):
                self.start = 0
                self.last = index - 1
            self.run = 0
            if volume < self.floor:
                self.floor = volume
            elif self.start is None:
                self.floor = (15 * self.floor + volume) // 16
        return self.start is not None and self.run != 1 and index - self.last >= _QUIET_FRAMES


def initialize():
    """Reserve old firmware's audio buffers before MediaManager.init()."""
    global _audio
    if _audio is not None:
        return
    try:
        from media.pyaudio import PyAudio
        _audio = PyAudio()
        if hasattr(_audio, "initialize"):
            _audio.initialize(_CHUNK)
    except Exception:
        terminate()


def terminate():
    global _audio
    owner = _owner
    if owner is not None:
        owner.close()
        # A read may still be returning the last audio frame. Only the worker
        # touches the stream. Network processing never holds a microphone.
        while owner._capturing:
            time.sleep_ms(10)
    if _audio is not None:
        try:
            _audio.terminate()
        except Exception:
            pass
        _audio = None


class Recorder:
    def __init__(self):
        self.active = self.recording = False
        self._capturing = self._cancelled = False
        self.level = 0
        self.heard = False
        self.status = ""
        self._result = None

    def start(self, lang="zh"):
        """Use 'auto' for hands-free commands. Translation stops manually."""
        global _owner
        if self.active:
            return
        self._result = None
        self.level = 0
        self.heard = False
        if _owner is not None:
            self.status = "上一次录音还在结束，请稍后再试"
            return
        if _audio is None:
            self.status = "麦克风未就绪，请检查设备"
            return
        try:
            deepseek.check_ready()
        except deepseek.ServiceError as exc:
            self.status = str(exc)
            return
        except Exception:
            self.status = "语音服务未就绪，请检查网络"
            return
        self._cancelled = False
        self._capturing = self.active = self.recording = True
        self.status = "正在开启麦克风"
        _owner = self
        try:
            import _thread
            _thread.start_new_thread(self._run, (lang,))
        except Exception:
            _owner = None
            self.active = self.recording = self._capturing = False
            self.status = "录音启动失败，请稍后再试"

    def _capture(self, lang):
        from media.pyaudio import paInt16
        buf = memoryview(bytearray(deepseek.MAX_AUDIO))
        n = 0
        frames = 0
        speech = _Speech() if lang == "auto" else None
        stream = _audio.open(format=paInt16, channels=2, rate=deepseek.RATE,
                             input=True, frames_per_buffer=_CHUNK)
        try:
            try:
                from media.pyaudio import RIGHT
                stream.volume(85, RIGHT)
            except Exception:
                pass  # Older builds offer no per-channel volume control.
            prompt = {"en": "请说英文", "zh": "请说中文"}.get(lang, "请说话")
            start = last = time.ticks_ms()
            while self.recording and n < len(buf):
                now = time.ticks_ms()
                elapsed = time.ticks_diff(now, start)
                if elapsed >= 10000:
                    break
                if speech and not self.heard and elapsed >= 5000 and not speech.run:
                    break
                self.status = "%s    %d / 10 秒" % (prompt, elapsed // 1000)
                frame = stream.read()
                if self._cancelled:
                    return
                if not frame:
                    if time.ticks_diff(time.ticks_ms(), last) > 1500:
                        raise deepseek.ServiceError("麦克风无数据，请检查设备")
                    time.sleep_ms(5)
                    continue
                last = time.ticks_ms()
                count = min(len(frame), len(buf)-n)
                buf[n:n+count] = memoryview(frame)[:count]
                n += count
                while (frames + 1) * _FRAME <= n:
                    volume = _rms(buf, frames * _FRAME)
                    self.level = max(self.level * 3 // 4, min(100, int(sqrt(volume * 2))))
                    if speech:
                        ended = speech.feed(frames, volume)
                        self.heard = speech.start is not None
                        if ended:
                            # Keep 320 ms after the final voiced frame.
                            return buf[speech.start * _FRAME:(speech.last + 9) * _FRAME]
                        if not self.heard and frames + 1 >= _WAIT_FRAMES and not speech.run:
                            raise deepseek.ServiceError("没听清，请靠近麦克风再说一次")
                    frames += 1
        finally:
            try:
                stream.stop_stream()
            except Exception:
                pass
            stream.close()
        if n < deepseek.RATE:  # 250 ms of 16-bit stereo
            raise deepseek.ServiceError("录音太短，请再说一次")
        if speech:
            if not self.heard:
                raise deepseek.ServiceError("没听清，请靠近麦克风再说一次")
            return buf[speech.start * _FRAME:n]
        if not any(buf[:n]):
            raise deepseek.ServiceError("录音没有声音，请检查麦克风")
        return buf[:n]

    def _run(self, lang):
        global _owner
        value, error = None, "麦克风不可用，请稍后再试"
        try:
            if self._cancelled:
                return
            try:
                pcm = self._capture(lang)
            finally:
                self.recording = self._capturing = False
                self.level = 0
            if self._cancelled:
                return
            self.status = "正在识别语音…"
            error = "语音识别失败，请检查网络"
            value = deepseek.transcribe(pcm, lambda: self._cancelled)
            error = ""
        except deepseek.ServiceError as exc:
            error = str(exc)
        except Exception:
            pass
        finally:
            self.recording = self._capturing = False
            if not self._cancelled:
                self._result = (value, error)
            _owner = None

    def poll(self):
        if self.active and self._result is not None:
            value, self.status = self._result
            self._result = None
            self.active = False
            return value
        return None

    def stop(self):
        if self.recording:
            self.recording = False
            self.status = "正在结束录音…"

    def close(self):
        self._cancelled = True
        self.recording = self.active = False
        self.level = 0
        self.heard = False
        self._result = None
