"""800 x 480 drawing primitives shared by built-in apps and extensions."""

WHITE = (255, 255, 255)
BLACK = (19, 22, 31)


def text_width(value, size):
    # Approximate advances for the built-in Source Han Sans font.
    units = 0
    for ch in value:
        if ord(ch) >= 128:
            units += 100
        elif ch in " .,:;il!|'":
            units += 28
        elif ch in "WMmw":
            units += 84
        elif "A" <= ch <= "Z":
            units += 64
        else:
            units += 55
    return (units * size + 50) // 100


def inside(x, y, left, top, width, height):
    return left <= x < left + width and top <= y < top + height


class UI:
    def __init__(self, screen, dark=False):
        self.img = screen
        self.theme(dark)

    def theme(self, dark):
        self.dark = dark
        self.bg = (16, 17, 22) if dark else (241, 243, 249)
        self.card = (36, 37, 45) if dark else WHITE
        self.ink = (247, 248, 254) if dark else (23, 29, 43)
        self.muted = (166, 173, 190) if dark else (92, 102, 122)
        self.blue = (80, 161, 255) if dark else (0, 105, 230)
        self.line = (64, 67, 78) if dark else (218, 222, 231)

    def circle(self, x, y, r, color):
        self.img.draw_circle(int(x), int(y), int(r), color=color, fill=True)

    def rect(self, x, y, w, h, color, r=0):
        if w <= 0 or h <= 0:
            return
        r = min(r, (w - 1) // 2, (h - 1) // 2)
        if r > 0:
            for cx in (x+r, x+w-1-r):
                for cy in (y+r, y+h-1-r):
                    self.circle(cx, cy, r, color)
            self.img.draw_rectangle(x, y+r, w, h-2*r, color=color, fill=True)
        self.img.draw_rectangle(x+r, y, w-2*r, h, color=color, fill=True)

    def text(self, x, y, text, size=22, color=None, align="left"):
        value = str(text)
        if align != "left":
            width = text_width(value, size)
            x -= width // 2 if align == "center" else width
        self.img.draw_string_advanced(int(x), int(y-size*0.56), size, value,
                                      color=color or self.ink)

    def button(self, x, y, w, h, text, fill=None, color=None, size=22):
        self.rect(x, y, w, h, fill or self.card, min(19, h//2))
        self.text(x+w//2, y+h//2, text, size, color or self.blue, "center")

    def back(self, full=False):
        color = WHITE if full else self.blue
        self.rect(16, 10, 102, 52, BLACK if full else self.card, 25)
        for dy in (-9, 9):
            self.img.draw_line(34, 36, 43, 36+dy, color=color, thickness=3)
        self.text(55, 36, "桌面", 21, color)

    def header(self, title):
        self.rect(0, 0, 800, 480, self.bg)
        self.text(400, 36, title, 25, self.ink, "center")
