"""复制成 app_xxx.py，修改 TITLE 和 App 后重启。"""
from desk_ui import WHITE, inside

TITLE = "计数器"


class App:
    def __init__(self, desk):
        self.desk = desk
        self.count = 0

    def draw(self, u):
        u.rect(40, 88, 720, 224, u.card, 26)
        u.text(400, 190, self.count, 84, u.ink, "center")
        u.text(400, 269, "本次计数", 21, u.muted, "center")
        u.button(40, 340, 215, 86, "减一")
        u.button(274, 340, 252, 86, "加一", u.blue, WHITE)
        u.button(545, 340, 215, 86, "清零")

    def tap(self, x, y):
        if inside(x, y, 40, 340, 215, 86):
            self.count = max(0, self.count-1)
        elif inside(x, y, 274, 340, 252, 86):
            self.count += 1
        elif inside(x, y, 545, 340, 215, 86):
            self.count = 0
            self.desk.toast("已清零")
