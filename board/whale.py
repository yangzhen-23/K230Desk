"""Timed playback of the 2D dsh-pet animation atlas. See PET-CREDITS.txt."""
from desk_ui import WHITE
from pet_frames import CLIPS, OFFSETS

WIDTH, HEIGHT = 240, 256
FLOOR = 143
LEFT, RIGHT = WIDTH//2, 800-WIDTH//2


def ease(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)


class Sprites:
    # Only one decoded sheet and its small mask reside in memory at a time.
    def __init__(self, root):
        self.root = root
        self.clear()

    def clear(self):
        self.sheet = self.edges = self.number = None

    def _load(self, number):
        import gc
        import image
        self.clear()
        gc.collect()
        with open(self.root + "/pet.rle", "rb") as stream:
            stream.seek(OFFSETS[number])
            edges = stream.read(OFFSETS[number+1]-OFFSETS[number])
        p = 0
        self.rows = []
        for _ in range(16):
            self.rows.append(p)
            for y in range(HEIGHT):
                p += 1 + edges[p]
        if p != len(edges):
            raise ValueError("Bad pet mask")
        path = self.root + "/pet%03d.jpg" % number
        self.sheet = image.Image(path).to_rgb565()
        self.edges = edges
        self.number = number

    def draw(self, u, index, cx, top):
        number, tile = divmod(index,16)
        if self.number != number:
            self._load(number)
        sx, sy = tile%4*WIDTH, tile//4*HEIGHT
        left, p, edges = cx-WIDTH//2, self.rows[tile], self.edges
        sheet = self.sheet
        blit = u.img.draw_image
        for y in range(min(HEIGHT,480-top)):
            end = p+edges[p]+1
            p += 1
            while p < end:
                a,b = edges[p],edges[p+1]
                p += 2
                blit(sheet,left+a,top+y,roi=(sx+a,sy+y,b-a,1))


_PLAY = ("wave", "tickle", "happy", "spin", "tail", "bubbles")
_WANDER = ("walk", "look", "think", "wave", "read_pose", "walk", "nap", "spin",
           "snack", "bubbles", "stretch", "dance", "yawn", "tail", "cube", "pet_gomoku")


def heart(u, x, y, r):
    rose = (246, 91, 104)
    for side in (-1, 1):
        u.circle(x+side*r, y, r, rose)
    for i in range(2*r):
        u.rect(x-2*r+i, y+i, 4*r-2*i, 1, rose)
    u.circle(x-r, y-1, 1, WHITE)


def shadow(u, x, y, radius):
    ink = (38, 38, 68) if u.dark else (161, 99, 67)
    for dy, k in ((0, 10), (2, 9), (4, 7), (6, 4)):
        w = radius*k//10
        u.rect(x-w, y-dy, w*2, 2+2*dy, ink)


class Companion:
    def __init__(self, desk, root):
        self.desk = desk
        self.x, self.top = 400, FLOOR
        self.press = self.pending = None
        self.dragging = False
        self.frame = 0
        self.action = "idle"
        self.start = desk.uptime
        self.next_idle = self.start + 6700
        self.last_idle = None
        self.squash = 0
        if getattr(desk, "sprites", None) is None:
            try:
                import image
                desk.sprites = Sprites(root)
            except (OSError, IndexError, ImportError) as error:
                desk.whale_error = str(error)
                desk.sprites = None

    def play(self, action, target=None):
        now = self.desk.uptime
        self.napping = action == "nap"
        self.action = "doze" if action in ("sleep","nap") else action
        self.start = now
        self.pending = self.press = None
        self.dragging = False
        self.top = FLOOR
        self.squash = 0
        if action == "walk":
            self.origin = self.x
            if target is None:
                target = 614 if self.x < 400 else 186
            self.target = target
            self.travel = max(350, abs(self.origin-target)*4)
            self.direction = "left" if self.target < self.origin else "right"
        elif action == "idle":
            import random
            self.next_idle = now + 3800 + random.getrandbits(12)
        self.frame = CLIPS[self.direction if action=="walk" else self.action][0]
        self.desk.dirty = True

    def tap(self, x, y):
        if abs(x-self.x) > 88 or not self.top+22 <= y <= self.top+249:
            return False
        now = self.desk.uptime
        if self.action in ("sleep", "doze"):
            self.play("wake")
            return True
        self.press = (x, y, now, self.x, self.top)
        self.last_move = now
        self.vx = self.vy = 0
        return True

    def move(self, x, y):
        if self.press is None:
            return
        px, py, _, cx, top = self.press
        if not self.dragging and max(abs(px-x), abs(py-y)) < 11:
            return
        if not self.dragging:
            self.start = self.desk.uptime
        self.dragging = True
        self.pending = None
        now = self.desk.uptime
        nx = max(LEFT, min(RIGHT, cx+x-px))
        ny = max(4, min(FLOOR, top+y-py))
        if (nx, ny) != (self.x, self.top):
            dt = max(16, now-self.last_move)
            self.vx = max(-1.45, min(1.45, (nx-self.x)/dt))
            self.vy = max(-1.1, min(.7, (ny-self.top)/dt))
            self.last_move = now
            self.x, self.top = nx, ny

    def release(self):
        if self.press is None:
            return
        now = self.desk.uptime
        down = self.press[2]
        self.press = None
        if self.dragging:
            self.dragging = False
            if now-self.last_move > 150:
                self.vx = self.vy = 0
            self.action = "toss"
            self.fx, self.fy = self.x, self.top
            self.last_tick = self.start = now
        elif now-down >= 580:
            self.desk.page.menu("play")
        elif self.pending is not None and down-self.pending <= 370:
            self.pending = None
            self.desk.open("assistant")
        else:
            self.pending = now

    def _bounce(self, now):
        # Integrate in short steps to keep a slow frame from skipping a wall.
        remaining = min(250, now-self.last_tick)
        self.last_tick = now
        while remaining > 0:
            dt = min(16, remaining)
            remaining -= dt
            self.vy += .0036*dt
            self.fx += self.vx*dt
            self.fy += self.vy*dt
            if self.fx < LEFT or self.fx > RIGHT:
                self.fx = max(LEFT, min(RIGHT, self.fx))
                self.vx *= -.67
            if self.fy < 4:
                self.fy = 4
                self.vy = abs(self.vy)*.65
            if self.fy >= FLOOR:
                self.fy = FLOOR
                if self.vy > .24:
                    self.vy *= -.48
                    self.squash = now+120
                else:
                    self.vy = 0
                self.vx *= .87
        self.x, self.top = int(self.fx), int(self.fy)
        self._frame("drag",now-self.start)
        if now-self.start > 2400 or (self.fy == FLOOR and abs(self.vx) < .045 and not self.vy):
            self.play("dizzy")

    def _frame(self, clip, elapsed):
        first, count, delay = CLIPS[clip]
        self.frame = first + elapsed//delay % count

    def tick(self, quiet=False):
        import random
        now = self.desk.uptime
        if self.press is not None:
            if self.dragging:
                self._frame("drag",now-self.start)
            elif now-self.press[2] >= 580:
                self.desk.page.menu("play")
            return
        if self.pending is not None:
            if now-self.pending < 370:
                self.top = FLOOR+4
                return
            n = getattr(self.desk, "pet_taps", 0)
            self.desk.pet_taps = n+1
            self.play(_PLAY[n % len(_PLAY)])
        t = now-self.start
        a = self.action
        if a == "walk":
            self.x = self.origin + round((self.target-self.origin)*ease(t/self.travel))
            self._frame(self.direction, t)
            if t >= self.travel:
                self.play("idle")
            return
        if a == "toss":
            self._bounce(now)
            return
        self._frame(a,t)
        if a == "idle":
            if not quiet and now >= self.next_idle:
                i = random.getrandbits(8) % len(_WANDER)
                if _WANDER[i] == self.last_idle:
                    i = (i+1) % len(_WANDER)
                self.last_idle = _WANDER[i]
                self.play(self.last_idle)
        elif a == "sleep":
            if self.napping and t>=7000:
                self.play("wake")
        elif t >= CLIPS[a][1]*CLIPS[a][2]:
            if a == "doze":
                self.action = "sleep"
                self.start = now
                self._frame("sleep",0)
            else:
                self.play("idle")

    def draw(self, u):
        now = self.desk.uptime
        x, top = self.x, self.top
        shadow(u, x, FLOOR+244, max(22, 57-(FLOOR-top)//5))
        if self.action=="bubbles" and not self.dragging:
            x = max(LEFT, x-35)
            top += 10
        if self.desk.sprites is not None:
            try:
                self.desk.sprites.draw(u, self.frame, x, top + (6 if self.squash > now else 0))
            except Exception as error:
                self.desk.whale_error = str(error)
                print("Pet atlas:",error)
                self.desk.sprites = None
        if self.desk.sprites is None:
            u.button(x-78, top+90, 156, 60, "大肥鱼", (45,91,180), WHITE)
        if self.pending is not None:
            for i in range(3):
                phase = (now//12+i*28) % 84
                heart(u, x+(-1 if i==1 else 1)*(58+phase//3), top+71-phase, 4+i)
