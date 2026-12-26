"""Offline Wi-Fi tests; never connect to real hardware or transmit anything."""
import sys
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
import connectivity as wifi


class WiFiTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(wifi, "PROFILES", str(Path(folder)/"test.json")))
        self.enterContext(patch.multiple(wifi, _working=False, _next=0, _synced=False,
                                        _status="", _paused=False))
        self.enterContext(patch.dict(sys.modules, {"_thread":SimpleNamespace(
            start_new_thread=lambda work, args:work(*args))}))
        self.sta = Mock()
        self.sta.isconnected.return_value = False
        self.sta.scan.return_value = [
            SimpleNamespace(ssid=b"Desk", rssi=-32, security=4),
            (b"Desk", None, 3, -82, 4, 0),
            (b"Park", None, 1, -54, 0, 0),
            (b"", None, 1, -31, 0, 0),
            (b"\xff", None, 1, -55, 0, 0),
        ]
        self.tick = 0
        timer = SimpleNamespace(ticks_ms=lambda: self.tick, ticks_diff=lambda a, b: a-b)
        keyboard = SimpleNamespace(Keyboard=lambda: SimpleNamespace(value="", draw=Mock()))
        self.enterContext(patch.object(wifi, "_sta", self.sta))
        self.enterContext(patch.object(wifi, "time", timer))
        self.enterContext(patch.dict(sys.modules, {"keyboard_ui": keyboard}))
        self.app = wifi.WiFiApp(Mock())
        self.u = Mock()
        self.redraw()

    def redraw(self):
        # One frame showing progress, then the driver request.
        self.app.draw(self.u)
        self.app.draw(self.u)

    def test_scan_and_cancel(self):
        self.assertEqual(self.app.rows, [("Desk", False, -32), ("Park", True, -54)])
        self.app.tap(180, 257)
        keyboard = self.app.keyboard
        keyboard.value = "test-input"
        self.app.draw(self.u)
        self.app.tap(80, 97)
        self.assertEqual(keyboard.value, "")
        self.sta.connect.assert_not_called()

    def test_join_and_disconnect(self):
        self.app.tap(180, 257)
        keyboard = self.app.keyboard
        keyboard.value = "test-input"
        self.app.tap(690, 100)
        self.redraw()
        self.sta.connect.assert_called_once_with("Desk", "test-input")
        self.assertEqual(keyboard.value, "")
        self.sta.isconnected.return_value = True
        self.sta.ifconfig.return_value = ("0.0.0.0",)
        self.assertFalse(wifi.ifconnected())
        self.assertEqual(self.app.job, "dhcp")
        self.sta.ifconfig.return_value = ("192.0.2.7",)
        self.app.draw(self.u)
        self.assertEqual(self.app.job, "")
        self.assertEqual(wifi.ip_address(), "192.0.2.7")
        self.assertEqual(wifi.saved(), [("Desk","test-input")])
        self.app.tap(562, 122)
        self.redraw()
        self.sta.disconnect.assert_called_once()
        self.sta.isconnected.return_value=False
        self.app.draw(self.u)
        wifi.maintain(1000)
        self.sta.connect.assert_called_once()
        self.sta.isconnected.return_value = False
        self.app.draw(self.u)
        self.assertEqual(self.app.job, "")

    def test_open_requires_confirmation_and_times_out(self):
        self.app.tap(180, 317)
        self.redraw()
        self.sta.connect.assert_not_called()
        self.app.tap(700, 95)
        self.redraw()
        self.sta.connect.assert_called_once_with("Park")
        self.tick += 18100
        self.app.draw(self.u)
        self.sta.disconnect.assert_called_once()
        self.assertEqual(self.app.job, "")
        self.assertIn("超时", self.app.message)

    def test_rejected_connection_drops_input(self):
        self.app.tap(180, 257)
        keyboard = self.app.keyboard
        keyboard.value = "test-input"
        self.sta.connect.side_effect = OSError("test-input")
        self.app.tap(690, 100)
        self.redraw()
        self.assertNotIn("test-input", self.app.message)
        self.assertEqual(keyboard.value, "")
        self.assertIsNone(self.app.keyboard)

    def test_auto_join_and_sync(self):
        wifi.remember("Desk","sample-key")
        self.sta.ifconfig.return_value = ("192.0.2.12",)
        def join(name, key):
            self.sta.isconnected.return_value=True
            return True
        self.sta.connect.side_effect=join
        with patch.object(wifi,"_synchronize",side_effect=[False,True]) as sync:
            wifi.maintain(800)
            self.sta.connect.assert_called_once_with("Desk","sample-key")
            self.assertFalse(wifi._synced)
            wifi.maintain(30000)
            self.assertEqual(sync.call_count,1)
            wifi.maintain(61000)
            self.assertTrue(wifi._synced)
            self.assertFalse(wifi.busy())
            self.assertEqual(sync.call_count,2)

    def test_skip_open_and_forget(self):
        wifi.remember("Park","fake")
        wifi.maintain(700)
        self.sta.connect.assert_not_called()
        wifi.remember("Desk","saved-key")
        app=wifi.WiFiApp(Mock())
        app.draw(self.u)
        app.draw(self.u)
        app.tap(131,250)
        self.assertEqual(app.keyboard.value,"saved-key")
        app.tap(530,152)
        self.assertEqual(app.keyboard.value,"")
        self.assertEqual(wifi.saved(),[("Park","fake")])
        self.assertNotIn("saved-key",Path(wifi.PROFILES).read_text())

    def test_rtc_beijing_time(self):
        rtc=Mock()
        rtc.timezone.return_value=0
        rtc.ntp_sync.return_value=True
        with patch.dict(sys.modules,machine=SimpleNamespace(RTC=lambda:rtc)), patch.object(
                wifi, "time",SimpleNamespace(localtime=lambda:(2026,12,27))):
            self.assertTrue(wifi._synchronize())
        rtc.timezone.assert_called_with(8)
        rtc.ntp_sync.assert_called_once()

    def test_unavailable(self):
        with patch.object(wifi, "_station", side_effect=OSError):
            self.assertFalse(wifi.ifconnected())
            self.app = wifi.WiFiApp(Mock())
            self.redraw()
            self.assertIn("无线网卡", self.app.message)


if __name__ == "__main__":
    unittest.main()
