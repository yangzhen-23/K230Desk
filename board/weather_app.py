"""Touch weather screen. The SD card stores only the selected city."""
import json
import os

import connectivity
import weather
from deepseek import ServiceError
from desk_ui import WHITE, inside
from pier import INK, PAPER, TEAL, BUTTER, MINT, plaque, control
from weather_cities import POPULAR, REGIONS, point_for

UPDATE_MS = 15 * 60 * 1000
WIFI_POLL_MS = 3000
WHEAT = (249, 231, 192)
DIVIDER = (219, 202, 164)
WATER = (62, 142, 206)
SKY = {
    0: "晴", 1: "晴间多云", 2: "多云", 3: "阴", 45: "雾", 48: "冻雾",
    51: "毛毛雨", 53: "毛毛雨", 55: "毛毛雨", 56: "冻雨", 57: "冻雨",
    61: "小雨", 63: "中雨", 65: "大雨", 66: "冻雨", 67: "冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "雪粒", 80: "阵雨",
    81: "阵雨", 82: "强阵雨", 85: "阵雪", 86: "强阵雪",
    95: "雷雨", 96: "雷雨冰雹", 99: "雷雨冰雹",
}


def _read_slot(root, slot):
    try:
        with open(root + "/weather_city%d.json" % slot) as f:
            revision, city = json.loads(f.read(160))
        if (type(revision) is int and 0 < revision and revision % 2 == slot
                and isinstance(city, str) and point_for(city)):
            return revision, city
    except (OSError, ValueError, TypeError):
        pass
    return 0, ""


def _save_city(root, revision, city):
    # Alternate slots so a power loss during this write leaves the last city readable.
    slot = revision % 2
    with open(root + "/weather_city%d.json" % slot, "w") as f:
        json.dump([revision, city], f)
    if hasattr(os, "sync"):
        os.sync()
    if _read_slot(root, slot) != (revision, city):
        raise OSError("city verification failed")


class WeatherApp:
    def __init__(self, desk):
        self.desk = desk
        self.revision, self.saved = max(_read_slot(desk.root, 0), _read_slot(desk.root, 1))
        self.city = self.saved
        self.picking = not self.city
        self.region = None  # None for popular cities, "" for the province list.
        self.card = None
        self.error = ""
        self.busy = False
        self.next_update = 0
        if self.city:
            self._refresh()

    def _select(self, city):
        self.picking = False
        if city != self.saved:
            try:
                _save_city(self.desk.root, self.revision + 1, city)
                self.saved = city
                self.revision += 1
            except OSError:
                self.desk.toast("城市仅本次生效，请检查 SD 卡")
        if self.city != city:
            self.city = city
            self.card = None
            self._refresh()

    def _refresh(self):
        self.error = ""
        self.busy = True
        self.next_update = 0
        self._poll()
        self.desk.dirty = True

    def _poll(self):
        # The desktop owns one in-flight request, even when the app is reopened.
        # Wait for an old city to finish, then fetch only the latest selection.
        desk = self.desk
        job = getattr(desk, "weather_job", None)
        if job:
            city, started, mailbox = job
            if not mailbox:
                return
            desk.weather_job = None
            if city == self.city and desk.uptime - started < UPDATE_MS:
                card, self.error = mailbox[0]
                if card:
                    self.card = card
                elif not connectivity.ifconnected():
                    self.error = weather.OFFLINE
                self.busy = False
                self.next_update = desk.uptime + (WIFI_POLL_MS if self.error == weather.OFFLINE else UPDATE_MS)
                desk.dirty = True
                return
        if connectivity.busy():
            return
        try:
            import _thread
            key = weather.credentials()
            query = "K230 " + point_for(self.city)
            mailbox = []
            _thread.start_new_thread(weather.ask, (query, key, mailbox, True))
            desk.weather_job = (self.city, desk.uptime, mailbox)
            return
        except ServiceError as exc:
            self.error = str(exc)
        except Exception:
            self.error = "暂时无法查询，请稍后刷新"
        self.busy = False
        if self.error == weather.OFFLINE:
            self.next_update = desk.uptime + WIFI_POLL_MS
        desk.dirty = True

    def tick(self):
        if self.picking:
            return
        if self.busy:
            self._poll()
        elif self.next_update and self.desk.uptime >= self.next_update:
            if connectivity.ifconnected():
                self._refresh()
            else:
                self.next_update = self.desk.uptime + WIFI_POLL_MS
                if self.error != weather.OFFLINE:
                    self.error = weather.OFFLINE
                    self.desk.dirty = True

    def _tiles(self):
        if self.region is None:
            names = POPULAR
        elif self.region == "":
            names = [name for name, _ in REGIONS]
        else:
            names = [name for name, _ in self.region[1]]
        # All regions fit on one screen. Use roomier keys for the shorter lists.
        step = 56 if len(names) > 24 else 73
        for i, name in enumerate(names):
            yield 47 + i % 6 * 119, 107 + i // 6 * step, 111, step - 8, name

    def tap(self, x, y):
        if not self.picking:
            if inside(x, y, 218, 6, 364, 66):
                self.region = None
                self.picking = True
            elif inside(x, y, 651, 6, 140, 66) and not self.busy:
                self._refresh()
            elif not self.card and self.error == weather.OFFLINE and inside(x, y, 305, 286, 190, 60):
                self.desk.open("wifi")
            return
        if self.city and inside(x, y, 651, 6, 140, 66):
            self.picking = False
        elif inside(x, y, 221, 6, 175, 66):
            self.region = None
        elif inside(x, y, 404, 6, 175, 66):
            self.region = ""
        else:
            for left, top, width, height, name in self._tiles():
                if not inside(x, y, left, top, width, height):
                    continue
                if self.region == "":
                    for region in REGIONS:
                        if name == region[0]:
                            if len(region[1]) == 1:
                                self._select(region[1][0][0])
                            else:
                                self.region = region
                            return
                else:
                    self._select(name)
                    return

    def draw(self, u):
        self.desk.background(u)
        if self.picking:
            self._picker(u)
            return
        control(u, 226, 10, 348, self.city + "  ·  切换城市", True)
        control(u, 658, 10, 124, "刷新中" if self.busy else "刷新")
        if self.card:
            self._report(u)
        else:
            self._status(u)

    def _picker(self, u):
        control(u, 225, 10, 168, "热门城市", self.region is None)
        control(u, 407, 10, 168, "重选省份" if self.region else "按省份选", self.region is not None)
        if self.city:
            control(u, 658, 10, 124, "取消")
        plaque(u, 26, 84, 748, 374)
        for x, y, w, h, name in self._tiles():
            selected = name == self.city and self.region != ""
            u.rect(x, y + 3, w, h, DIVIDER, 15)
            u.button(x, y, w, h, name, TEAL if selected else WHEAT,
                     WHITE if selected else INK, 21)
        if self.region != "":
            tip = (self.region[0] + "   ·   " if self.region else "")
            u.text(400, 425, tip + "点选城市后自动保存到 SD 卡", 18, TEAL, "center")

    def _status(self, u):
        plaque(u, 111, 120, 578, 265)
        _symbol(u, 400, 190, 2, 2)
        u.text(400, 255, self.error or "正在获取%s的天气…" % self.city, 22, INK, "center")
        if self.error == weather.OFFLINE:
            control(u, 305, 286, 190, "打开 Wi-Fi", True)
        elif self.error:
            u.text(400, 314, "处理后点右上角刷新", 19, TEAL, "center")
        else:
            u.text(400, 314, "Open-Meteo", 18, TEAL, "center")

    def _report(self, u):
        now = self.card
        plaque(u, 23, 84, 754, 374)
        u.rect(41, 102, 263, 291, INK, 20)
        _symbol(u, 172, 159, now["code"], 2, not now["daylight"])
        u.text(172, 235, "%d℃" % now["temperature"], 57, WHITE, "center")
        u.text(172, 291, SKY.get(now["code"], "未知"), 26, BUTTER, "center")
        u.rect(66, 317, 213, 1, (89, 107, 128))
        u.text(172, 351, "体感 %d℃    湿度 %d%%" % (now["feels"], now["humidity"]), 19, MINT, "center")

        u.text(331, 127, "三日预报", 24, INK)
        u.text(589, 127, "低温 / 高温", 18, TEAL, "center")
        u.text(712, 127, "降水概率", 18, TEAL, "center")
        for i, day in enumerate(now["days"]):
            y = 193 + i * 79
            u.rect(330, y - 40, 421, 1, DIVIDER)
            u.text(360, y - 12, ("今天", "明天", "后天")[i], 22, INK, "center")
            u.text(360, y + 15, day["date"][5:].replace("-", "/"), 17, TEAL, "center")
            _symbol(u, 423, y, day["code"], 1)
            label = SKY.get(day["code"], "未知")
            u.text(489, y, label, 18 if len(label) > 3 else 21, INK, "center")
            temps = "%d / %d℃" % (day["min"], day["max"])
            u.text(589, y, temps, 19 if len(temps) >= 10 else 21, INK, "center")
            chance = "--" if day["pop"] is None else "%d%%" % day["pop"]
            u.text(712, y, chance, 22, TEAL, "center")

        if self.error:
            status = "上次数据   " + self.error
        else:
            status = "风速 %d km/h" % now["wind"]
        u.text(46, 422, status, 18, INK)
        u.text(750, 422, now["time"][5:].replace("T", " ") + "   Open-Meteo", 18, TEAL, "right")


def _symbol(u, x, y, code, s, night=False):
    """Draw a weather symbol at either of the two LCD sizes."""
    if code <= 2:
        cx = x - 9 * s if code else x
        cy = y - 7 * s if code else y
        if night:
            u.circle(cx, cy, 16*s, BUTTER)
            u.circle(cx + 6*s, cy - 5*s, 14*s, INK)
        else:
            for dx, dy in ((0, 15), (11, 11), (15, 0), (11, -11)):
                for side in (-1, 1):
                    u.circle(cx + side*dx*s, cy + side*dy*s, 2*s, (243, 159, 45))
            u.circle(cx, cy, 11*s, (243, 159, 45))
            u.circle(cx, cy, 9*s, BUTTER)
        if code == 0:
            return

    base = y + (11 if code <= 3 else 3) * s
    for edge, color in ((2, (86, 133, 167)), (0, (218, 239, 250) if code >= 3 else WHITE)):
        u.circle(x - 10*s, base - 6*s, (6+edge)*s, color)
        u.circle(x, base - 10*s, (10+edge)*s, color)
        u.circle(x + 10*s, base - 7*s, (7+edge)*s, color)
        u.rect(x - 10*s, base - 9*s, 20*s, (9+edge)*s, color)
    if code in (45, 48):
        for j in (8, 14):
            u.rect(x - 14*s, base + j*s, 28*s, 2*s, (117, 169, 185), s)
    elif code >= 95:
        for x1, y1, x2, y2 in ((2, 3, -4, 11), (-4, 11, 4, 11), (4, 11, -2, 20)):
            u.img.draw_line(x+x1*s, base+y1*s, x+x2*s, base+y2*s,
                            color=(246, 159, 37), thickness=3*s)
    elif code >= 51:
        for j in (-10, 0, 10):
            if code in (71, 73, 75, 77, 85, 86):
                u.circle(x+j*s, base+(14 if j == 0 else 9)*s, 3*s, (110, 189, 231))
            else:
                u.img.draw_line(x+(j+2)*s, base+6*s, x+(j-2)*s, base+14*s,
                                color=WATER, thickness=3*s)
