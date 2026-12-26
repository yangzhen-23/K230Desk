"""Local appearance and device settings for the 800 x 480 desktop."""

import os
import time
from desk_ui import WHITE, inside
from connectivity import ifconnected


def _storage():
    try:
        fs = os.statvfs("/sdcard")
        total = fs[2] * (fs[1] or fs[0])
        free = fs[4] * (fs[1] or fs[0])
        return "%d / %d MB" % (free // 1048576, total // 1048576)
    except Exception:
        return "无法读取"


def _temperature():
    try:
        import machine
        return "%.1f C" % machine.temperature()
    except Exception:
        return "无法读取"


class SettingsApp:
    interval = 2000

    def __init__(self, desk):
        self.desk = desk
        self.storage = _storage()
        try:
            self.version = os.uname().release.split("-g")[0][:16]
        except Exception:
            self.version = "未知版本"

    def draw(self, u):
        u.rect(24, 82, 322, 372, u.card, 26)
        u.circle(185, 145, 40, (70, 113, 232))
        u.text(185, 145, "YZ", 32, WHITE, "center")
        u.text(185, 211, "K230Desk", 26, u.ink, "center")
        u.text(185, 245, "01Studio K230", 19, u.muted, "center")
        u.rect(48, 274, 274, 1, u.line)
        for i, (label, value) in enumerate((("CanMV", self.version),
                                            ("芯片温度", _temperature()),
                                            ("卡内可用", self.storage))):
            u.text(45, 311+i*53, label, 19, u.muted)
            u.text(325, 311+i*53, value, 19, u.ink, "right")

        u.rect(364, 82, 412, 148, u.card, 26)
        u.text(388, 117, "外观", 22)
        for i, label in enumerate(("晨光", "星夜")):
            active = bool(i) == u.dark
            u.button(383+i*193, 150, 181, 60, label,
                     u.blue if active else u.bg, WHITE if active else u.ink)
        current = time.localtime()
        stamp = ("%04d-%02d-%02d   %02d:%02d" % current[:5]
                 if current[0] >= 2024 else "点此校准")
        for i, (title, value) in enumerate((("Wi-Fi", "已连接" if ifconnected() else "未连接"),
                                            ("日期与时间", stamp))):
            y = 246+i*112
            u.rect(364, y, 412, 96, u.card, 26)
            u.text(388, y+31, title, 22)
            u.text(388, y+66, value, 19, u.muted)
            for d in (-8, 8):
                u.img.draw_line(735, y+48+d, 743, y+48, color=u.blue, thickness=3)

    def tap(self, x, y):
        for i in range(2):
            if inside(x, y, 383+i*193, 150, 181, 60):
                self.desk.set_theme(bool(i))
                return
            if inside(x, y, 364, 246+i*112, 412, 96):
                self.desk.open(("wifi", "date")[i])
                return


def _days(year, month):
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    return (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month-1]


class DateApp:
    def __init__(self, desk):
        self.desk = desk
        self.values = list(time.localtime()[:5])
        if not 2024 <= self.values[0] <= 2099:
            self.values[0] = 2026
            self.values[2] = min(self.values[2], _days(*self.values[:2]))

    def _change(self, index, delta):
        v = self.values
        low, high = ((2024, 2099), (1, 12), (1, _days(v[0], v[1])), (0, 23), (0, 59))[index]
        v[index] = low + (v[index]-low+delta) % (high-low+1)
        v[2] = min(v[2], _days(v[0], v[1]))

    def draw(self, u):
        u.rect(24, 84, 752, 286, u.card, 27)
        for i, label in enumerate(("年", "月", "日", "时", "分")):
            x = 108 + i*146
            u.text(x, 116, label, 20, u.muted, "center")
            u.text(x, 244, "%02d" % self.values[i], 40, u.ink, "center")
            for top in (143, 289):
                u.rect(x-58, top, 116, 58, u.bg, 18)
                u.rect(x-11, top+28, 23, 3, u.blue)
                if top == 143:
                    u.rect(x-1, top+18, 3, 23, u.blue)
        u.text(45, 420, "使用 24 小时制，保存时秒数归零", 20, u.muted)
        u.button(541, 389, 235, 64, "保存时间", u.blue, WHITE)

    def tap(self, x, y):
        if inside(x, y, 541, 389, 235, 64):
            try:
                import machine
                # CanMV RTC.init takes hour immediately after day.
                machine.RTC().init(tuple(self.values)+(0, 0, 0))
            except Exception:
                self.desk.toast("无法保存时间，请检查实时时钟")
                return
            self.desk.home()
            return
        for i in range(5):
            for top, direction in ((143, 1), (289, -1)):
                if inside(x, y, 50+i*146, top, 116, 58):
                    self._change(i, direction)
                    return
