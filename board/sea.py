"""K230 seascape. Reuse a single RGB565 panorama for all wave phases."""
from math import sin


_STARS = ((152, 32), (67, 96), (236, 60), (434, 14), (537, 52), (654, 32),
          (757, 95), (37, 151), (696, 129), (267, 29), (112, 102), (604, 13))
_CRESTS = ((33, 277), (89, 306), (112, 397), (187, 356), (256, 295), (315, 406),
           (494, 366), (285, 253), (500, 291), (631, 304), (638, 411), (765, 359),
           (690, 357), (728, 282), (709, 431), (722, 314), (683, 397), (774, 464))


def _glint(u, x, y, radius, tint):
    if radius > 1:
        u.rect(x-radius, y, 2*radius+1, 1, tint)
        u.rect(x, y-radius, 1, 2*radius+1, tint)
    u.circle(x, y, 2 if radius > 4 else 1, (255, 255, 249))


class Sea:
    def __init__(self, root, dark):
        import image
        self.dark = dark
        self.paper = image.Image(root + ("/night_sea.jpg" if dark else "/dawn_sea.jpg")).to_rgb565()
        self.strips = True
        self.glow = (191, 234, 255) if dark else (255, 240, 181)

    def _waves(self, u, t):
        # Perspective makes the closest ripples broader and faster.
        # Painting the full image first leaves the far edges filled as bands drift.
        u.img.draw_image(self.paper, 0, 0)
        if not self.strips:
            return
        try:
            for y in range(255, 480, 5):
                depth = (y-251) / 229
                phase = depth * (13 - 4*depth) - 1.42*t
                dx = round((.65 + depth*3.8) * (sin(phase) + .4*sin(2.3*phase + .7*t)))
                dy = round(depth * 2.2 * sin(phase + 1.7))
                if dx or dy:
                    sy = min(475, y + dy)
                    u.img.draw_image(self.paper, max(0, dx), y,
                                     roi=(max(0, -dx), sy, 800-abs(dx), 5))
        except TypeError:
            # Minimal preview surfaces may only support full-image copies.
            self.strips = False

    def _stars(self, u, t):
        for i, (x, y) in enumerate(_STARS):
            light = sin(t*(.95 + (i%3)*.36) + i*3.7)
            if light > .26:
                _glint(u, x, y, int(light*4), self.glow)
        flight = t % 12
        if flight < 1.2:
            x, y = int(320 - flight*251), int(13 + flight*75)
            tail = min(4, 1 + int(20 * min(flight, 1.2-flight)))
            for i, color in enumerate(((249, 255, 255), (183, 218, 255), (126, 157, 229),
                                       (86, 99, 165))):
                if i >= tail:
                    break
                u.img.draw_line(x+i*10, y-i*3, x+i*10+10, y-i*3-3, color=color, thickness=1)
            _glint(u, x, y, 2, self.glow)

    def _gulls(self, u, t):
        for i, (dx, dy, r) in enumerate(((0, 12, 11), (31, -3, 8), (50, 13, 6))):
            x = (int(42 + t*12) + dx) % 860 - 15
            y = 79 + dy + int(7*sin(.87*t + i))
            if x < r or x > 799-r:
                continue
            wing = int(r * .45 * sin(t*3.2 + i))
            for side in (-1, 1):
                bend = x + side * (r//2)
                u.img.draw_line(x, y, bend, y-3+wing//2, color=(45, 92, 145), thickness=2)
                u.img.draw_line(bend, y-3+wing//2, x + side*r, y-3+wing,
                                color=(45, 92, 145), thickness=1)

    def draw(self, u, ms):
        # A bounded clock retains sub-frame precision on MicroPython floats.
        t = (ms % 3600000) / 1000
        self._waves(u, t)
        if self.dark:
            self._stars(u, t)
        else:
            self._gulls(u, t)
        for i, (x, y) in enumerate(_CRESTS):
            phase = t * (1.8 + .23*(i%4)) + i*2.5
            pulse = sin(phase)
            if pulse > .38:
                px = x + int(6*sin(.7*t+i))
                py = y + int(2*sin(t*1.18 + i))
                radius = int(6*pulse**5)
                u.rect(px-radius-2, py, 2*radius+5, 1, self.glow)
                if radius > 1:
                    _glint(u, px, py, radius, self.glow)
