"""Exercise recording and the DeepSeek wire format without live API access."""

import io
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "board"))
import deepseek
import translate
import voice_input as voice


def frame(amplitude=0, left=0, bias=0):
    """One 40 ms stereo block with independent channel and DC levels."""
    return struct.pack("<hhhh", left, bias+amplitude, -left, bias-amplitude) * 320


class DeepSeekTests(unittest.TestCase):
    def test_chat_is_bounded_and_uses_plain_text_only(self):
        reply = {"choices": [{"message": {"content": " 潮汐 "}}]}
        with patch.object(deepseek, "_post", return_value=reply) as post:
            out = []
            deepseek.ask("什么让海水涨落？", [("旧问题", "旧答案"), ("q", "a"), ("q2", "a2")], out)
        self.assertEqual(out, [("潮汐", "")])
        post.assert_called_once()
        route, kind, chunks = post.call_args.args
        self.assertEqual((route, kind), ("/chat/completions", "application/json"))
        body = json.loads(b"".join(chunks))
        self.assertEqual(body["model"], "deepseek-flash")
        self.assertEqual(body["thinking"], {"type": "disabled"})
        self.assertLessEqual(body["max_tokens"], 256)
        self.assertEqual([m["content"] for m in body["messages"][1:]],
                         ["q", "a", "q2", "a2", "什么让海水涨落？"])

    def test_chat_does_not_retry_or_echo_exceptions(self):
        for exc in (OSError("private"), deepseek.ServiceError("余额不足")):
            with patch.object(deepseek, "_post", side_effect=exc) as post:
                out = []
                deepseek.ask("问", [], out)
            post.assert_called_once()
            self.assertEqual(len(out), 1)
            self.assertEqual(out[0][0], "")
            self.assertTrue(out[0][1])
            self.assertNotIn("private", out[0][1])

    def test_wave_multipart_and_http_short_writes(self):
        reply = io.BytesIO(b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n'
                           b'\r\n8\r\n{"text":\r\n5\r\n"ok"}\r\n0\r\n\r\n')
        wire = bytearray()

        def partial(data):
            wire.extend(data[:571])
            return min(len(data), 571)

        stream = Mock(readline=reply.readline, read=reply.read, write=partial)
        audio = b"\0\0\x34\x12" * 16000
        with patch("socket.getaddrinfo", return_value=[(None, ("example", 443))]), \
             patch("socket.socket"), patch.object(deepseek, "_secure", return_value=stream), \
             patch.object(deepseek, "_key", return_value="placeholder"), \
             patch("connectivity.ifconnected", return_value=True):
            self.assertEqual(deepseek.transcribe(memoryview(audio), lambda: False), "ok")
        stream.close.assert_called_once()
        head, body = bytes(wire).split(b"\r\n\r\n", 1)
        self.assertIn(b"POST /v1/tools/asr HTTP/1.1", head)
        self.assertIn(b"Content-Length: %d" % len(body), head)
        self.assertIn(b'form-data; name="file"', body)
        wav = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0]
        with wave.open(io.BytesIO(wav)) as rec:
            self.assertEqual(rec.getparams()[:4], (1, 2, 16000, 16000))
            self.assertEqual(rec.readframes(16000), b"\x34\x12"*16000)

    def test_bad_http_and_missing_key_fail_closed(self):
        with self.assertRaisesRegex(deepseek.ServiceError, "余额"):
            deepseek._reply(io.BytesIO(b"HTTP/1.1 402 Payment Required\r\n"))
        with self.assertRaises(OSError):
            deepseek._reply(io.BytesIO(b'HTTP/1.1 200 OK\r\nContent-Length: 40\r\n\r\n{}'))
        with patch.object(deepseek, "KEY_FILE", "definitely-missing-key"), \
             patch("connectivity.ifconnected", return_value=True), patch("socket.socket") as sock:
            out = []
            deepseek.ask("hello", [], out)
            self.assertIn("deepseek.key", out[0][1])
            sock.assert_not_called()

    def test_ssl_checks_hostname_and_uses_ca(self):
        import ssl
        with patch.object(deepseek, "CA_FILE", ROOT / "board" / "deepseek.der"), \
             patch.object(ssl, "SSLContext") as context:
            raw = Mock()
            deepseek._secure(raw)
            options = context.return_value
            self.assertEqual(options.verify_mode, ssl.CERT_REQUIRED)
            options.wrap_socket.assert_called_once_with(raw, server_hostname="api.deepseek.com")
            self.assertGreater(len(options.load_verify_locations.call_args.kwargs["cadata"]), 500)


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.device = Mock()
        self.stream = self.device.open.return_value
        self.stream.read.return_value = b"\0\0\0\x01"*640
        backend = SimpleNamespace(PyAudio=lambda: self.device, paInt16=8, RIGHT=1)
        self.jobs = []
        self.enterContext(patch.dict(sys.modules, {"media.pyaudio": backend}))
        self.enterContext(patch("_thread.start_new_thread", side_effect=lambda f, a: self.jobs.append((f, a))))
        self.enterContext(patch.object(voice, "time", SimpleNamespace(
            ticks_ms=lambda: 0, ticks_diff=lambda a, b: a-b)))
        self.enterContext(patch.object(deepseek, "check_ready"))
        self.asr = self.enterContext(patch.object(deepseek, "transcribe", return_value="蓝鲸"))
        voice.initialize()
        self.addCleanup(self.finish)

    def run_job(self):
        target, args = self.jobs.pop(0)
        target(*args)

    def finish(self):
        while self.jobs:
            self.run_job()
        voice.terminate()

    def test_clip_to_ten_seconds_and_clean_up(self):
        rec = voice.Recorder()
        rec.start("en")
        self.assertTrue(rec.recording)
        self.run_job()
        self.device.initialize.assert_called_once_with(640)
        self.device.open.assert_called_once_with(format=8, channels=2, rate=16000,
                                                input=True, frames_per_buffer=640)
        self.stream.volume.assert_called_once_with(85, 1)
        self.stream.close.assert_called_once()
        self.assertEqual(len(self.asr.call_args.args[0]), 640000)
        self.assertEqual(rec.poll(), "蓝鲸")
        self.assertIsNone(rec.poll())
        self.assertFalse(rec.active)

    def test_auto_keeps_word_edges_and_short_pauses_across_reads(self):
        ambient = frame(180, left=14000, bias=500)
        word = frame(2400, bias=500)
        audio = ambient*30 + word*8 + ambient*12 + word*6 + ambient*24
        # Firmware may split a sample between reads or return multiple blocks.
        self.stream.read.side_effect = [audio[i:i+4901] for i in range(0, len(audio), 4901)]
        rec = voice.Recorder()
        rec.start("auto")
        self.run_job()
        self.assertEqual(rec.poll(), "蓝鲸")
        self.assertEqual(bytes(self.asr.call_args.args[0]),
                         ambient*6 + word*8 + ambient*12 + word*6 + ambient*8)
        self.stream.close.assert_called_once()
        self.assertEqual(rec.level, 0)

    def test_auto_accepts_immediate_voice_and_updates_live_meter(self):
        rec = voice.Recorder()
        rec.start("auto")
        readings = []
        samples = iter([frame(2100)]*10 + [frame(8)]*20)

        def read():
            readings.append((rec.level, rec.heard))
            return next(samples)

        self.stream.read.side_effect = read
        self.run_job()
        self.assertEqual(rec.poll(), "蓝鲸")
        self.assertEqual(self.stream.read.call_count, 30)
        self.assertGreater(readings[5][0], 50)
        self.assertTrue(readings[-1][1])
        self.assertLess(readings[-1][0], readings[5][0])
        self.assertEqual(len(self.asr.call_args.args[0]), 18 * voice._FRAME)

    def test_auto_does_not_submit_silence_noise_or_brief_bumps(self):
        for ambient in (frame(), frame(220, bias=-750), frame(left=10000)):
            with self.subTest(ambient=ambient[:4]):
                self.stream.read.reset_mock()
                self.stream.read.side_effect = [ambient]*20 + [frame(6000)]*2 + [ambient]*103
                rec = voice.Recorder()
                rec.start("auto")
                self.run_job()
                self.assertIsNone(rec.poll())
                self.assertIn("没听清", rec.status)
                self.assertFalse(rec.active)
                self.assertEqual(self.stream.read.call_count, 125)
                self.asr.assert_not_called()

    def test_auto_continuous_speech_still_stops_at_ten_seconds(self):
        self.stream.read.side_effect = [frame()]*4 + [frame(2000)]*246
        rec = voice.Recorder()
        rec.start("auto")
        self.run_job()
        self.assertEqual(rec.poll(), "蓝鲸")
        self.assertEqual(len(self.asr.call_args.args[0]), deepseek.MAX_AUDIO)

    def test_zero_filled_start_and_clicks_do_not_reset_the_silence_timer(self):
        ambient = frame(230)
        self.stream.read.side_effect = ([frame()]*2 + [ambient]*122 + [frame(3000)]*6
                                        + [ambient]*12 + [frame(7000)] + [ambient]*7)
        rec = voice.Recorder()
        rec.start("auto")
        self.run_job()
        self.assertEqual(rec.poll(), "蓝鲸")
        self.assertEqual(self.stream.read.call_count, 150)
        self.assertEqual(len(self.asr.call_args.args[0]), 20 * voice._FRAME)

    def test_startup_failure_and_cancel_before_capture_release_the_device(self):
        rec = voice.Recorder()
        with patch("_thread.start_new_thread", side_effect=MemoryError):
            rec.start("auto")
        self.assertFalse(rec.active)
        self.assertIn("启动失败", rec.status)
        rec.start("auto")
        rec.close()
        self.run_job()
        self.device.open.assert_not_called()
        self.assertIsNone(voice._owner)
        self.asr.assert_not_called()

    def test_manual_stop_during_auto_and_retry_after_asr_error(self):
        rec = voice.Recorder()
        self.asr.side_effect = [deepseek.ServiceError("暂时离线"), "相机"]

        def read():
            if rec.heard:
                rec.stop()
            return frame(2300) if self.stream.read.call_count % 8 >= 5 else frame()

        self.stream.read.side_effect = read
        rec.start("auto")
        self.run_job()
        self.assertIsNone(rec.poll())
        self.assertEqual(rec.status, "暂时离线")
        self.assertFalse(rec.active)
        rec.start("auto")
        self.assertFalse(rec.heard)
        self.run_job()
        self.assertEqual(rec.poll(), "相机")
        self.assertEqual(self.stream.read.call_count, 16)
        self.assertEqual(self.stream.close.call_count, 2)

    def test_cancel_during_asr_discards_late_result_and_allows_retry(self):
        rec = voice.Recorder()

        def late_result(pcm, cancelled):
            rec.close()
            self.assertTrue(cancelled())
            return "忽略"

        self.asr.side_effect = late_result
        self.stream.read.side_effect = ([frame()]*5 + [frame(1900)]*5 + [frame()]*20)*2
        rec.start("auto")
        self.run_job()
        self.assertIsNone(rec.poll())
        self.assertFalse(rec.active)
        self.asr.side_effect = None
        rec.start("auto")
        self.run_job()
        self.assertEqual(rec.poll(), "蓝鲸")

    def test_cancel_mid_recording_never_sends(self):
        rec = voice.Recorder()
        rec.start()

        def cancel():
            rec.close()
            return b"\0"*20000

        self.stream.read.side_effect = cancel
        self.run_job()
        self.asr.assert_not_called()
        self.stream.stop_stream.assert_called_once()
        self.stream.close.assert_called_once()
        self.assertIsNone(rec.poll())
        self.assertFalse(rec.active)

    def test_capture_failure_releases_stream(self):
        self.stream.read.side_effect = OSError("device lost")
        rec = voice.Recorder()
        rec.start()
        self.run_job()
        self.assertIsNone(rec.poll())
        self.assertIn("麦克风", rec.status)
        self.stream.close.assert_called_once()
        self.asr.assert_not_called()

    def test_stop_populates_translation_and_requires_explicit_send(self):
        desk = SimpleNamespace(draft="", uptime=0)
        app = translate.TranslatorApp(desk)
        app.tap(602, 36)
        self.assertEqual(app.lang, "zh")
        app.tap(432, 432)

        def stop():
            app.tap(550, 432)
            return b"\0\0\x10\x10"*8000

        self.stream.read.side_effect = stop
        self.run_job()
        app.draw(Mock())
        self.assertEqual(desk.draft, "蓝鲸")
        self.assertIsNone(app.pending)
        self.assertFalse(self.jobs)
        self.assertIsNone(app.rec)
        self.asr.assert_called_once()
        response = Mock(status_code=200)
        response.json.return_value = {"responseStatus": 200,
                                      "responseData": {"translatedText": "blue whale"}}
        requests = Mock()
        requests.get.return_value = response
        with patch.dict(sys.modules, requests=requests), patch("translate.ifconnected", return_value=True):
            app.tap(670, 432)
            self.run_job()
        self.assertIn("langpair=zh-CN%7Cen", requests.get.call_args.args[0])
        self.assertEqual(app.pending, [("blue whale", "")])
        self.assertEqual(translate.TranslatorApp(desk, "An English book").lang, "en")
        self.assertEqual(translate.TranslatorApp(desk, "中文").lang, "zh")
        self.assertIn("局域网", translate.translate("蓝鲸", "192.168.0.1", "zh")[1])


if __name__ == "__main__":
    unittest.main()
