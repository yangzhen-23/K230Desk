"""Pre-rendered 3D poses. The scanline mask leaves the live wallpaper visible."""
from math import sin, pi
from desk_ui import WHITE

WIDTH, HEIGHT = 192, 232
X, Y = 96, 340


def ease(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)


def idle(ms):
    tick = ms % 3980
    if tick < 240:
        return (8, 9, 8)[tick//80]
    return (ms//310) % 8


class Sprites:
    def __init__(self, root):
        with open(root+"/fish.rle", "rb") as source:
            self.edges = source.read()
        self.rows = []
        p = 0
        for _ in range(48):
            self.rows.append(p)
            for y in range(HEIGHT):
                p += 1 + self.edges[p]
        self.root = root
        self.sheets = {}
        self.recent = []

    def _sheet(self, number):
        import gc
        import image
        if number in self.sheets:
            self.recent.remove(number)
        else:
            # Two four-pose sheets use 696 KiB. Allow space for JPEG decoding.
            if len(self.recent) == 2:
                del self.sheets[self.recent.pop(0)]
                gc.collect()
            path = self.root+"/fish%d.jpg" % number
            self.sheets[number] = image.Image(path).to_rgb565()
        self.recent.append(number)
        return self.sheets[number]

    def draw(self, u, index, cx, top):
        sheet = self._sheet(index//4)
        sx, sy = index%2*WIDTH, index%4//2*HEIGHT
        left, p, edges = cx-WIDTH//2, self.rows[index], self.edges
        # CanMV's native blitter clips sprites to the LCD without writing
        # through an image memoryview, which varies between firmware builds.
        blit = u.img.draw_image
        for y in range(min(HEIGHT,480-top)):
            end = p+edges[p]+1
            p += 1
            while p < end:
                a,b = edges[p],edges[p+1]
                p += 2
                blit(sheet,left+a,top+y,roi=(sx+a,sy+y,b-a,1))


def sparkle(u, x, y, size):
    u.rect(x-size, y-1, 2*size+1, 3, (255,226,134), 1)
    u.rect(x-1, y-size-2, 3, 2*size+5, (255,226,134), 1)
    u.circle(x, y, 2, WHITE)


class Companion:
    def __init__(self, desk, root):
        self.desk = desk
        self.start = self.pending = None
        self.press = None
        self.walking = False
        self.spin = False
        self.top = Y
        self.interval = 100
        if not hasattr(desk,"sprites"):
            try:
                import image
                desk.sprites = Sprites(root)
            except (OSError, IndexError, ImportError) as error:
                desk.whale_error = str(error)
                desk.sprites = None

    def hit(self, x, y):
        return 8 <= x < 178 and self.top+5 <= y < 480

    def tap(self, x, y):
        if self.walking:
            return True
        if self.hit(x, y):
            self.press = (x, y, self.desk.uptime)
            return True
        return False

    def move(self, x, y):
        if self.press and (abs(x-self.press[0])>24 or abs(y-self.press[1])>24):
            self.press = None

    def release(self):
        if not self.press:
            return
        _, _, down = self.press
        self.press = None
        now = self.desk.uptime
        if now-down > 650:
            return
        if self.pending is not None and down-self.pending <= 420:
            self.pending = None
            self.start = now
            self.walking = True
            self.from_top = self.top
        else:
            self.pending = now
        self.interval = 40

    def tick(self):
        now = self.desk.uptime
        if self.pending is not None and not self.press and now-self.pending > 420:
            self.pending = None
            self.start = now
            self.spin = not getattr(self.desk,"last_spin", True)
            self.desk.last_spin = self.spin
            self.from_top = self.top
        if self.walking and now-self.start >= 2350:
            self.desk.open("assistant")

    def draw(self, u):
        desk = self.desk
        now = desk.uptime
        cx, self.top = X, Y+int(3*sin(now*.0027))
        index = idle(now)
        self.interval = 45 if self.pending is not None else 95
        if self.start is not None:
            t = now-self.start
            self.interval = 40
            rise = ease(t/440)
            self.top = int(self.from_top+(240-self.from_top)*rise)
            if self.walking:
                travel = ease((t-410)/1820)
                cx += round(304*travel)
                if t < 410:
                    index = 44 + min(3,t//103)
                elif t < 2230:
                    index = 20 + (t-410)//74 % 12
                    self.top -= round(6*abs(sin(pi*(t-410)/444)))
                else:
                    index = 44 + max(0,(2349-t)//30)
            elif t < 500:
                self.top -= round(8*sin(pi*rise))
            elif t < 1910:
                phase = (t-500)/1410
                index = 32+int(12*phase) if self.spin else 10+int(10*phase)
                self.top -= int(14*abs(sin(phase*pi*2)))
                for j in range(3):
                    a = phase*pi*2+j*2.1
                    sparkle(u, 94+int(78*sin(a)), 302+int(56*sin(a+1.57)), 4+j)
            elif t < 2510:
                self.top += int(100*ease((t-1970)/540))
            else:
                self.start = None
                self.top = Y
        if desk.sprites is not None:
            try:
                desk.sprites.draw(u, index, cx, self.top)
            except Exception as error:
                desk.whale_error = str(error)
                print("Whale:", error)
                desk.sprites = None
        if desk.sprites is None:
            u.button(15, 402, 156, 60, "大肥鱼", (45,91,180), WHITE)
        if self.pending is not None:
            sparkle(u, 164, self.top+31, 5)
