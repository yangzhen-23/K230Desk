"""The timer and stopwatch keep running even when their view is closed."""

from desk_ui import WHITE

GREEN = (21, 167, 100)
ORANGE = (242, 122, 39)
MINUTE = 60000


def as_time(ms, fraction=False):
    seconds = ms // 1000
    result = "%02d:%02d" % (seconds // 60, seconds % 60)
    if fraction:
        result += ".%d" % (ms % 1000 // 100)
    return result


class Clocks:
    def __init__(self):
        self.elapsed = 0
        self.timing = False
        self.preset = 5 * MINUTE
        self.left = self.preset
        self.counting = False
        self.alert = False
        self.tab = 0

    def step(self, delta):
        if self.timing:
            self.elapsed = min(self.elapsed+delta, 6000*MINUTE-1)
            if self.elapsed == 6000*MINUTE-1:
                self.timing = False
        if self.counting:
            self.left = max(0, self.left-delta)
            if not self.left:
                self.counting = False
                self.alert = True

    def adjust(self, delta):
        if not self.counting:
            self.preset = min(99*MINUTE, max(1000, self.left+delta))
            self.left = self.preset

    def toggle(self):
        if self.tab:
            if not self.left:
                self.left = self.preset
            self.counting = not self.counting
        else:
            self.timing = not self.timing

    def reset(self):
        if self.tab:
            self.left = self.preset
            self.counting = False
        else:
            self.elapsed = 0
            self.timing = False


class ClockApp:
    interval = 100

    def __init__(self, desk):
        self.clock = desk.clock

    def draw(self, u):
        c = self.clock
        u.rect(214, 80, 372, 56, u.line, 22)
        for i, title in enumerate(("秒表", "倒计时")):
            x = 218+i*182
            if c.tab == i:
                u.rect(x, 84, 182, 48, u.card, 18)
            u.text(x+91, 108, title, 22, u.ink if c.tab == i else u.muted, "center")
        running = c.counting if c.tab else c.timing
        value = as_time(c.left+999) if c.tab else as_time(c.elapsed, True)
        u.text(400, 210, value, 90, u.ink, "center")
        if c.tab:
            u.rect(130, 271, 540, 7, u.line, 3)
            u.rect(130, 271, 540*c.left//c.preset, 7, ORANGE, 3)
            for i, label in enumerate(("-1 分", "-10 秒", "+10 秒", "+1 分")):
                u.button(132+i*136, 302, 128, 52, label, u.card,
                         u.muted if running else u.blue, 21)
        else:
            u.text(400, 304, "计时中" if running else ("已暂停" if c.elapsed else "分  /  秒  /  十分之一秒"),
                   21, u.muted, "center")
        u.button(132, 382, 256, 68, "复位", u.card, u.ink, 25)
        u.button(412, 382, 256, 68, "暂停" if running else "开始",
                 ORANGE if running else GREEN, WHITE, 25)

    def tap(self, x, y):
        c = self.clock
        if 80 <= y < 136 and 214 <= x < 586:
            c.tab = int(x >= 400)
        elif c.tab and 302 <= y < 354 and 132 <= x < 668:
            c.adjust((-MINUTE, -10000, 10000, MINUTE)[(x-132)//136])
        elif 382 <= y < 450:
            if 132 <= x < 388:
                c.reset()
            elif 412 <= x < 668:
                c.toggle()
