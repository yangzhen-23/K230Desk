"""Touch keyboard for Wi-Fi passwords and English text, including ASCII symbols."""
from desk_ui import WHITE, inside

_ALPHA = ("1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm")
_SYMBOL = ("1234567890", "!@#$%^&*()", "-_=+[]{};:", "'\"\\|/~" + chr(96) + "<>")


class Keyboard:
    def __init__(self, value="", limit=64):
        self.value = value
        self.limit = limit
        self.caps = False
        self.symbol = False

    def keys(self):
        rows = _SYMBOL if self.symbol else _ALPHA
        for row, chars in enumerate(rows):
            margin = (800-len(chars)*78)//2
            for j, ch in enumerate(chars):
                yield (margin+78*j, 196+56*row, 72, ch.upper() if self.caps else ch)
        yield (9, 420, 105, "ABC" if self.symbol else "#+=")
        yield (120, 420, 104, "小写" if self.caps else "大写")
        yield (230, 420, 65, ",")
        yield (301, 420, 183, "空格")
        yield (490, 420, 65, ".")
        yield (561, 420, 105, "退格")
        yield (672, 420, 117, "确定")
        if not self.symbol:
            yield (10, 364, 103, "?")
            yield (681, 364, 103, "!")

    def draw(self, u):
        for x, y, w, label in self.keys():
            primary = label == "确定"
            u.button(x, y, w, 50, " " if label=="!" else label, u.blue if primary else u.card,
                     WHITE if primary else u.ink, 23 if len(label)==1 else 20)
            if label == "!":
                u.rect(x+w//2-1, y+14, 3, 14, u.ink)
                u.circle(x+w//2, y+34, 2, u.ink)

    def tap(self, x, y):
        for left, top, width, key in self.keys():
            if not inside(x, y, left, top, width, 50):
                continue
            if key == "确定":
                return "ok"
            if key in ("ABC", "#+="):
                self.symbol = not self.symbol
            elif key in ("大写", "小写"):
                self.caps = not self.caps
                self.symbol = False
            elif key == "退格":
                self.value = self.value[:-1]
            elif len(self.value) < self.limit:
                self.value += " " if key == "空格" else key
            break
