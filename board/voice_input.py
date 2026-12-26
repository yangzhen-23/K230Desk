"""One shared CanMV microphone. Only an explicit recording starts capture."""

import time
import deepseek

_CHUNK = deepseek.RATE // 25
_audio = None
_owner = None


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
        self.status = ""
        self._result = None

    def start(self, lang="zh"):
        global _owner
        if self.active:
            return
        self._result = None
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
                self.status = "%s    %d / 10 秒" % (prompt, elapsed // 1000)
                frame = stream.read()
                if not frame:
                    if time.ticks_diff(time.ticks_ms(), last) > 1500:
                        raise deepseek.ServiceError("麦克风无数据，请检查设备")
                    time.sleep_ms(5)
                    continue
                last = time.ticks_ms()
                count = min(len(frame), len(buf)-n)
                buf[n:n+count] = memoryview(frame)[:count]
                n += count
        finally:
            try:
                stream.stop_stream()
            except Exception:
                pass
            stream.close()
        if n < deepseek.RATE:  # 250 ms of 16-bit stereo
            raise deepseek.ServiceError("录音太短，请再说一次")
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
        if self._result is not None:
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
        self._result = None
