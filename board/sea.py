"""K230 seascape. Reuse a single RGB565 panorama for all wave phases."""
from math import sin


_STARS = ((152, 32), (67, 96), (236, 60), (434, 14), (537, 52), (654, 32),
          (757, 95), (37, 151), (696, 129), (267, 29), (112, 102), (604, 13))
_CRESTS = ((35,273), (89,302), (159,320), (189,276), (256,295), (315,306),
           (494,316), (285,253), (500,291), (631,304), (638,261), (765,265),
           (590,287), (628,282), (509,331), (622,314), (183,298), (574,264))


def _glint(u, x, y, radius, tint):
    if radius > 1:
        u.rect(x-radius, y, 2*radius+1, 1, tint)
        u.rect(x, y-radius, 1, 2*radius+1, tint)
    u.circle(x, y, 2 if radius > 4 else 1, (255, 255, 249))


class Sea:
    def __init__(self, root, dark):
        import image
        self.dark = dark
        path = root + ("/night_pier.jpg" if dark else "/dawn_pier.jpg")
        self.paper = image.Image(path).to_rgb565()
        self.strips = True
        self.glow = (191, 234, 255) if dark else (255, 240, 181)

    def _waves(self, u, t):
        # Perspective makes the closest ripples broader and faster.
        # Painting the full image first leaves the far edges filled as bands drift.
        u.img.draw_image(self.paper, 0, 0)
        if not self.strips:
            return
        try:
            for y in range(252, 344, 4):
                depth = (y-251) / 94
                phase = depth * (13 - 4*depth) - 1.42*t
                dx = round((.65 + depth*3.8) * (sin(phase) + .4*sin(2.3*phase + .7*t)))
                dy = round(depth * 2.2 * sin(phase + 1.7))
                if dx or dy:
                    sy = y + dy
                    # Both themes share the pier edge and the foreground props.
                    left = 112 if y >= 304 else 0
                    right = 650 if y >= 272 else 800
                    u.img.draw_image(self.paper, left+max(0, dx), y,
                                     roi=(left+max(0, -dx), sy, right-left-abs(dx), 4))
        except TypeError:
            # Minimal preview surfaces may only support full-image copies.
            self.strips = False

    def _stars(self, u, t):
        for i, (x, y) in enumerate(_STARS):
            light = sin(t*(.95 + (i%3)*.36) + i*3.7)
            if light > .26:
                _glint(u, x, y, int(light*4), self.glow)
        # The lighthouse blinks twice, followed by a pause.
        if t % 5 < .23 or .54 < t % 5 < .78:
            _glint(u, 190, 179, 6, (255, 220, 137))
        for i in range(9):
            k = t*1.3+i*4.6
            x = (87 if i%2 else 709)+int(52*sin(k*.51))
            y = 333+int(43*sin(k*.84))
            if sin(k) > .04:
                u.circle(x, y, 2 if sin(k)>.8 else 1, (255,235,141))
        flight = (t+3) % 12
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
