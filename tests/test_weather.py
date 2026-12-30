"""Weather touch entry, SD recovery and the Dify response contract."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "board"))
import desktop
import deepseek
import ocean_chat
import weather
import weather_app
from weather_cities import point_for, REGIONS, POPULAR


def sample():
    return {
        "time": "2026-12-30T08:15", "temperature": 8, "feels": 6, "humidity": 85,
        "wind": 11, "code": 3, "daylight": 1,
        "days": [{"date": date, "min": -2, "max": 12, "code": 61, "pop": chance}
                 for date, chance in zip(("2026-12-30", "2026-12-31", "2027-01-01"),
                                         (35, None, 100))],
    }


class WeatherConnectionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(deepseek, "_last_address", {}))
        self.lookup = self.enterContext(patch("socket.getaddrinfo"))
        self.socket = self.enterContext(patch("socket.socket"))
        self.secure = self.enterContext(patch.object(deepseek, "_secure"))
        self.reply = self.enterContext(patch.object(deepseek, "_reply", return_value={"answer": "晴"}))
        self.secure.return_value.write.side_effect = len

    def fetch(self):
        mailbox = []
        weather.ask("weather wuhan", "app-test-weather", mailbox)
        return mailbox[0]

    def test_skips_unreachable_addresses_and_prefers_last_good_only_while_listed(self):
        # The board returns sockaddr bytearrays and may repeat an address.
        a, b, c = [bytearray([i]) for i in (1, 2, 3)]
        self.lookup.return_value = [(2, 1, 6, None, x) for x in (a, a, b, c)]
        first, second, third, again, changed = [Mock() for _ in range(5)]
        first.connect.side_effect = OSError(110)
        second.connect.side_effect = OSError(111)
        self.socket.side_effect = [first, second, third, again, changed]
        self.assertEqual(self.fetch(), ("晴", ""))
        for failed, addr in ((first, a), (second, b)):
            failed.connect.assert_called_once_with(addr)
            failed.close.assert_called_once()
            failed.write.assert_not_called()
        third.connect.assert_called_once_with(c)
        self.assertEqual(third.settimeout.call_args_list, [call(4), call(35)])
        self.secure.assert_called_once_with(third, "api.dify.ai", weather.CA_FILE)
        self.reply.assert_called_once()
        self.assertEqual(self.fetch(), ("晴", ""))
        again.connect.assert_called_once_with(c)
        self.lookup.return_value = [(2, 1, 6, None, b)]
        self.assertEqual(self.fetch(), ("晴", ""))
        changed.connect.assert_called_once_with(b)

    def test_no_repeat_post_after_read_timeout(self):
        self.lookup.return_value = [(2, 1, 6, None, x) for x in ("a", "b")]
        self.reply.side_effect = OSError(110)
        answer, error = self.fetch()
        self.assertFalse(answer)
        self.assertIn("超时", error)
        self.socket.assert_called_once()
        self.reply.assert_called_once()

    def test_dns_error_and_all_addresses_unreachable(self):
        self.lookup.side_effect = OSError("private")
        self.assertIn("域名解析失败", self.fetch()[1])
        self.lookup.side_effect = None
        self.lookup.return_value = [(2, 1, 6, None, x) for x in ("a", "b")]
        self.socket.return_value.connect.side_effect = OSError(110)
        with patch("weather.time.sleep") as pause:
            self.assertIn("无法连接", self.fetch()[1])
        pause.assert_called_once_with(1)
        self.assertEqual(self.socket.return_value.close.call_count, 4)
        self.secure.assert_not_called()
        self.reply.assert_not_called()


class WeatherTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.key = self.root / "weather.key"
        self.enterContext(patch.object(weather, "KEY_FILE", str(self.key)))
        self.enterContext(patch.object(desktop, "ROOT", str(self.root)))
        self.enterContext(patch.object(desktop.Desk, "load_paper"))
        self.wifi = self.enterContext(patch.object(desktop.online, "ifconnected", return_value=True))
        self.post = self.enterContext(patch("deepseek.post_https", return_value={"answer": json.dumps(sample())}))
        self.worker = self.enterContext(patch("_thread.start_new_thread"))
        self.desk = desktop.Desk(Mock())
        self.desk.step(800)

    def tap(self, x, y):
        self.desk.touch("tap", x, y)
        self.desk.touch("release", x, y)
        self.desk.step(300)
        self.desk.draw()

    def finish(self):
        fn, args = self.worker.call_args.args
        fn(*args)
        self.desk.step(50)
        self.desk.draw()

    def test_menu_selection_survives_restart_and_interrupted_write(self):
        self.tap(210, 430)
        self.tap(446, 292)
        self.assertEqual(self.desk.name, "weather")
        self.tap(490, 38)  # 按省份选
        self.tap(100, 243)  # 湖北
        self.tap(100, 135)  # 武汉
        self.assertIn("weather.key", self.desk.page.error)
        self.assertEqual(self.desk.page.city, "武汉")
        self.tap(405, 36)
        self.tap(722, 36)  # cancel
        self.assertEqual(self.desk.page.city, "武汉")
        self.tap(405, 36)
        self.tap(220, 135)  # Shanghai
        self.desk = desktop.Desk(Mock())
        self.desk.open("weather")
        self.assertFalse(self.desk.page.picking)
        self.assertEqual(self.desk.page.city, "上海")
        self.tap(400, 36)
        self.tap(220, 135)
        self.assertEqual(self.desk.page.revision, 2)
        (self.root / "weather_city0.json").write_bytes(b'[2,"')
        self.desk.open("weather")
        self.assertEqual(self.desk.page.city, "武汉")
        (self.root / "weather_city1.json").write_text('[1,"unknown"]')
        self.desk.open("weather")
        self.assertTrue(self.desk.page.picking)
        self.worker.assert_not_called()

    def test_read_only_card_does_not_claim_to_save(self):
        self.desk.open("weather")
        with patch.object(weather_app, "_save_city", side_effect=OSError()):
            self.tap(580, 135)
        self.assertIn("仅本次", self.desk.message)
        self.assertEqual(self.desk.page.saved, "")
        self.assertEqual(self.desk.page.city, "武汉")
        self.desk.open("weather")
        self.assertTrue(self.desk.page.picking)

    def test_wait_for_wifi_request_and_refresh_failure(self):
        self.key.write_text("app-test-weather\n")
        self.wifi.return_value = False
        self.desk.open("weather")
        self.tap(580, 135)
        self.assertEqual(self.desk.page.error, weather.OFFLINE)
        self.worker.assert_not_called()
        self.wifi.return_value = True
        self.desk.step(weather_app.WIFI_POLL_MS)
        self.tap(716, 38)  # duplicate refresh while waiting
        self.worker.assert_called_once()
        self.finish()
        host, ca, key, path, kind, parts = self.post.call_args.args
        self.assertEqual((host, ca, key, path, kind), ("api.dify.ai", weather.CA_FILE,
                         "app-test-weather", "/v1/chat-messages", "application/json"))
        body = json.loads(parts[0])
        self.assertEqual(body["query"], "K230 " + point_for("武汉"))
        self.assertEqual(body["response_mode"], "blocking")
        self.assertFalse(body["auto_generate_name"])
        self.assertEqual(self.desk.page.card, sample())
        self.desk.step(weather_app.UPDATE_MS)
        self.assertEqual(self.worker.call_count, 2)
        self.post.return_value = {"answer": '{"error":"unavailable"}'}
        self.finish()
        self.assertIn("暂时不可用", self.desk.page.error)
        self.assertEqual(self.desk.page.card, sample())
        self.tap(716, 38)
        self.assertEqual(self.worker.call_count, 3)
        self.assertEqual(self.desk.page.revision, 1)

    def test_late_results_never_replace_another_city(self):
        self.key.write_text("app-test-weather")
        self.desk.open("weather")
        self.tap(580, 135)
        self.tap(53, 35)
        self.desk.open("weather")
        self.tap(400, 36)
        self.tap(100, 135)
        self.worker.assert_called_once()
        self.finish()  # Wuhan finished, Beijing starts
        self.assertEqual(self.desk.page.city, "北京")
        self.assertIsNone(self.desk.page.card)
        self.assertEqual(self.worker.call_count, 2)
        self.assertIn(point_for("北京"), self.worker.call_args.args[1][0])
        self.finish()
        self.assertEqual(self.desk.page.card, sample())

    def test_invalid_reply_never_reaches_display(self):
        for body in ("天气不错", "[]", "null", "{}", json.dumps(dict(sample(), days=[])),
                     json.dumps(dict(sample(), humidity=-2)), json.dumps(dict(sample(), temperature="--"))):
            with self.subTest(body=body):
                self.post.return_value = {"answer": body}
                result = []
                weather.ask("K230 30 115", "app-test-weather", result, True)
                self.assertFalse(result[0][0])
                self.assertIn("格式异常", result[0][1])

    def test_chat_still_uses_the_text_response(self):
        self.key.write_text("app-test-weather")
        self.desk.open("assistant")
        self.desk.page.question = "weather wuhan"
        self.post.return_value = {"answer": "湖北 武汉 今天 多云"}
        with patch.object(ocean_chat, "_BUS", None):
            self.desk.page._send()
            self.finish()
        self.assertIn("武汉", "".join(self.desk.page.lines))
        self.assertFalse(self.desk.page.history)
        self.assertIsNone(weather.key_for("你好"))
        self.desk.page.question = "打开天气"
        self.desk.page._send()
        self.assertEqual(self.desk.name, "weather")
        self.assertTrue(self.desk.page.picking)

    def test_every_location_is_unique_and_fits_on_screen(self):
        self.desk.open("weather")
        page = self.desk.page
        cities = set()
        for region in REGIONS:
            for name, point in region[1]:
                self.assertNotIn(name, cities)
                cities.add(name)
                lat, lon = map(float, point.split())
                self.assertTrue(15 <= lat <= 54 and 73 <= lon <= 135)
        self.assertTrue(set(POPULAR).issubset(cities))
        for page.region in (None, "") + REGIONS:
            for x, y, w, h, name in page._tiles():
                self.assertTrue(x + w <= 774 and y + h <= 448, name)
