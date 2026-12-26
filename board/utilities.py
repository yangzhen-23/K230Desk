"""计算器和画板。页面主体位于桌面标题栏下方。"""

from arithmetic import Calculator

_WHITE = (255, 255, 255)
_ORANGE = (255, 149, 0)
_RED = (224, 57, 63)
_KEYS = (
    ("AC", "+/-", "%", "/"),
    ("7", "8", "9", "*"),
    ("4", "5", "6", "-"),
    ("1", "2", "3", "+"),
    ("back", "0", ".", "="),
)


def _symbol(u, x, y, key, color):
    # 随卡的精简字体没有乘、除、正负和退格符号。
    if key == "back":
        path = ((-17, 0), (-7, -11), (16, -11), (16, 11), (-7, 11), (-17, 0))
        for i in range(5):
            a, b = path[i]
            c, d = path[i + 1]
            u.img.draw_line(x + a, y + b, x + c, y + d, color=color, thickness=2)
        x += 4
    if key in ("*", "back"):
        r = 9 if key == "*" else 5
        for sign in (-1, 1):
            u.img.draw_line(x - r, y - sign * r, x + r, y + sign * r,
                            color=color, thickness=3 if key == "*" else 2)
    elif key == "=":
        for offset in (-5, 5):
            u.rect(x - 12, y + offset - 1, 25, 3, color)
    else:
        if key == "+/-":
            u.rect(x - 11, y + 10, 23, 3, color)
            y -= 5
        u.rect(x - 11, y - 1, 23, 3, color)
        if key in ("+", "+/-"):
            u.rect(x - 1, y - 10, 3, 21, color)
        elif key == "/":
            u.circle(x, y - 9, 3, color)
            u.circle(x, y + 9, 3, color)


class CalculatorApp:
    def __init__(self, desk):
        self.desk = desk
        self.calc = Calculator()
        self.left = ""

    def draw(self, u):
        if self.calc.op:
            u.text(268, 196, self.left, 25, u.muted, "right")
            _symbol(u, 294, 196, self.calc.op, _ORANGE)
        value = self.calc.display
        size = min(88, 440 // len(value)) if value[0] in "-0123456789" else 32
        u.text(310, 278, value, size, u.ink, "right")

        utility = (73, 74, 79) if u.dark else (218, 222, 230)
        for row, keys in enumerate(_KEYS):
            for col, key in enumerate(keys):
                x, y = 344 + col * 110, 82 + row * 78
                if col == 3:
                    fill, color = _ORANGE, _WHITE
                    if self.calc.op == key:
                        fill, color = u.card, _ORANGE
                else:
                    fill, color = utility if row == 0 else u.card, u.ink
                u.rect(x, y, 100, 68, fill, 24)
                if col == 3 or key in ("back", "+/-"):
                    _symbol(u, x + 50, y + 34, key, color)
                else:
                    u.text(x + 50, y + 34, key, 26 if row == 0 else 32, color, "center")

    def tap(self, x, y):
        col, dx = divmod(x - 344, 110)
        row, dy = divmod(y - 82, 78)
        if 0 <= row < 5 and 0 <= col < 4 and dx < 100 and dy < 68:
            key = _KEYS[row][col]
            self.calc.press(key)
            if col == 3 and self.calc.op:
                self.left = self.calc.display


_COLORS = (
    (32, 34, 42), (0, 122, 255), (48, 183, 91),
    (255, 149, 0), (255, 45, 85), (157, 81, 220),
)
_RADII = (2, 5, 9)


class PaintApp:
    TOP = 136
    HEIGHT = 336

    def __init__(self, desk):
        import image
        self.desk = desk
        self.canvas = image.Image(800, self.HEIGHT, image.RGB565)
        self.color = 1
        self.width = 0
        self.eraser = False
        self.last = None
        self._clear()

    def _clear(self):
        self.canvas.draw_rectangle(0, 0, 800, self.HEIGHT, color=_WHITE, fill=True)
        self.confirm = False

    def draw(self, u):
        u.img.draw_image(self.canvas, 0, self.TOP)
        for i, color in enumerate(_COLORS):
            x = 40 + i * 54
            if i == self.color and not self.eraser:
                ring = _WHITE if i == 0 and u.dark else color
                u.circle(x, 102, 23, ring)
                u.circle(x, 102, 20, u.bg)
            elif i == 0 and u.dark:
                u.circle(x, 102, 18, u.muted)
            u.circle(x, 102, 16, color)
        u.rect(348, 83, 1, 38, u.line)
        for i, radius in enumerate(_RADII):
            x = 390 + 54 * i
            if i == self.width and not self.eraser:
                u.circle(x, 102, 22, u.card)
            u.circle(x, 102, radius, u.ink)
        if self.eraser:
            u.button(548, 77, 100, 50, "橡皮", u.blue, _WHITE)
        else:
            u.button(548, 77, 100, 50, "橡皮")
        if self.confirm:
            u.button(662, 77, 120, 50, "确认清空", _RED, _WHITE, 20)
        else:
            u.button(662, 77, 120, 50, "清空", u.card, _RED)

    def _stroke(self, x, y):
        y -= self.TOP
        color = _WHITE if self.eraser else _COLORS[self.color]
        r = 16 if self.eraser else _RADII[self.width]
        if self.last is not None:
            self.canvas.draw_line(self.last[0], self.last[1], x, y,
                                  color=color, thickness=2 * r + 1)
        self.canvas.draw_circle(x, y, r, color=color, fill=True)
        self.last = (x, y)

    def tap(self, x, y):
        self.last = None
        if 77 <= y < 127 and 662 <= x < 782:
            if self.confirm:
                self._clear()
            else:
                self.confirm = True
            return
        self.confirm = False
        if self.TOP <= y < self.TOP + self.HEIGHT and 0 <= x < 800:
            self._stroke(x, y)
        elif 77 <= y < 127:
            if 13 <= x < 337:
                self.color = (x - 13) // 54
                self.eraser = False
            elif 363 <= x < 525:
                self.width = (x - 363) // 54
                self.eraser = False
            elif 548 <= x < 648:
                self.eraser = not self.eraser

    def move(self, x, y):
        if not (self.TOP <= y < self.TOP + self.HEIGHT and 0 <= x < 800):
            self.last = None
        elif self.last is not None:
            self._stroke(x, y)

    def release(self):
        self.last = None
