"""A touch-driven Snake game. Each rendered step advances at most one cell."""
import random
from desk_ui import WHITE, inside

TITLE = "贪吃蛇"
COLS, ROWS, CELL = 20, 16, 24
X, Y = 26, 78
UP, RIGHT, DOWN, LEFT = (0, -1), (1, 0), (0, 1), (-1, 0)
ARROWS = ((656, 193, UP), (735, 268, RIGHT), (656, 343, DOWN), (577, 268, LEFT))
TEAL = (2, 137, 113)
MINT = (105, 255, 187)
INK = (13, 48, 54)
CORAL = (255, 89, 85)


class App:
    def __init__(self, desk):
        self.desk = desk
        self.best = getattr(desk, "snake_best", 0)
        self.reset()

    def reset(self):
        self.body = [(9, 7), (8, 7), (7, 7), (6, 7), (6, 8), (6, 9)]
        self.food = (14, 7)
        self.heading = RIGHT
        self.queue = []
        self.origin = None
        self.score = 0
        self.state = "ready"
        self.interval = 0

    def _period(self):
        return max(110, 260 - self.score//4 * 15)

    def _scatter(self):
        # Draw from the empty cells once, even on a nearly full field.
        remaining = COLS * ROWS - len(self.body)
        if not remaining:
            self.food = None
            self.state = "won"
            return
        occupied = bytearray(COLS * ROWS)
        for x, y in self.body:
            occupied[x + y*COLS] = 1
        pick = random.getrandbits(16) % remaining
        for i in range(len(occupied)):
            if not occupied[i]:
                if not pick:
                    self.food = (i % COLS, i // COLS)
                    return
                pick -= 1

    def _step(self):
        if self.queue:
            self.heading = self.queue.pop(0)
        dx, dy = self.heading
        x, y = self.body[0]
        head = (x + dx, y + dy)
        eating = head == self.food
        # The tail vacates its cell on the same tick unless the snake grows.
        if not inside(head[0], head[1], 0, 0, COLS, ROWS) or (
                head in self.body and (eating or head != self.body[-1])):
            self.state = "lost"
            return
        self.body.insert(0, head)
        if eating:
            self.score += 1
            if self.score > self.best:
                self.best = self.desk.snake_best = self.score
            self._scatter()
        else:
            self.body.pop()

    def _start(self):
        self.state = "running"
        self.interval = self._period()
        self.due = self.desk.uptime + self.interval

    def _turn(self, direction):
        if self.state not in ("ready", "running") or len(self.queue) >= 2:
            return
        dx, dy = self.queue[-1] if self.queue else self.heading
        if direction == (-dx, -dy):
            return
        if direction != (dx, dy):
            self.queue.append(direction)
        if self.state == "ready":
            self._start()

    def tap(self, x, y):
        self.origin = None
        if inside(x, y, X, Y, CELL*COLS, CELL*ROWS):
            self.origin = (x, y)
        elif inside(x, y, 532, 396, 118, 66):
            if self.state == "running":
                self.state = "paused"
                self.interval = 0
            else:
                if self.state in ("lost", "won"):
                    self.reset()
                self._start()
        elif inside(x, y, 662, 396, 118, 66):
            self.reset()
        else:
            for cx, cy, direction in ARROWS:
                if inside(x, y, cx - 39, cy - 37, 78, 74):
                    self._turn(direction)
                    break

    def move(self, x, y):
        if self.origin:
            dx, dy = x - self.origin[0], y - self.origin[1]
            if max(abs(dx), abs(dy)) >= 20:
                if abs(dx) > abs(dy):
                    self._turn(RIGHT if dx > 0 else LEFT)
                else:
                    self._turn(DOWN if dy > 0 else UP)
                self.origin = (x, y)

    def release(self):
        self.origin = None

    def _field(self, u):
        field = (15, 38, 52) if u.dark else (17, 72, 75)
        grid = (25, 53, 66) if u.dark else (25, 85, 87)
        u.rect(X - 6, Y - 6, COLS*CELL + 12, ROWS*CELL + 12, INK, 16)
        u.rect(X, Y, COLS*CELL, ROWS*CELL, field, 10)
        for i in range(1, COLS):
            u.rect(X + i*CELL, Y, 1, ROWS*CELL, grid)
        for i in range(1, ROWS):
            u.rect(X, Y + i*CELL, COLS*CELL, 1, grid)
        if self.food:
            x, y = X + self.food[0]*CELL + 12, Y + self.food[1]*CELL + 12
            u.circle(x, y + 1, 10, CORAL)
            u.circle(x - 3, y - 2, 3, (255, 186, 156))
            u.img.draw_line(x, y - 7, x + 5, y - 11, color=MINT, thickness=3)
        for i in range(len(self.body) - 1, -1, -1):
            col, row = self.body[i]
            x, y = X + col*CELL + 12, Y + row*CELL + 12
            tint = MINT if not i else (47, 220, 149) if i % 2 else (43, 202, 143)
            if i:
                a, b = self.body[i - 1]
                u.img.draw_line(x, y, x + (a - col)*CELL, y + (b - row)*CELL,
                                color=tint, thickness=14)
            u.circle(x, y, 11 if not i else 10, tint)
        dx, dy = self.heading
        for sign in (-1, 1):
            ex = x + 4*dx + sign*5*dy
            ey = y + 4*dy + sign*5*dx
            u.circle(ex, ey, 4, WHITE)
            u.circle(ex + dx, ey + dy, 2, INK)
        if self.state == "ready":
            u.rect(111, 361, 310, 54, INK, 25)
            u.text(266, 388, "滑动或点方向键开始", 21, MINT, "center")
        elif self.state != "running":
            msg = {"paused": "已暂停", "won": "全部吃完了！", "lost": "游戏结束"}
            u.rect(140, 223, 252, 94, INK, 25)
            u.text(266, 252, msg[self.state], 28, WHITE, "center")
            u.text(266, 292, "得分  %d" % self.score, 20, MINT, "center")

    def _controls(self, u):
        accent = MINT if u.dark else TEAL
        u.rect(532, 72, 248, 76, u.card, 19)
        u.rect(655, 86, 1, 48, u.line)
        for x, label, value in ((594, "得分", self.score), (718, "最佳", self.best)):
            u.text(x, 92, label, 17, u.muted, "center")
            u.text(x, 123, value, 29, accent, "center")
        for x, y, direction in ARROWS:
            dx, dy = direction
            active = self.state == "running" and direction == self.heading
            u.rect(x - 36, y - 33, 72, 66, TEAL if active else u.card, 20)
            for sign in (-1, 1):
                u.img.draw_line(x + 8*dx, y + 8*dy,
                                x - 6*dx + sign*14*dy, y - 6*dy + sign*14*dx,
                                color=WHITE if active else accent, thickness=5)
        u.text(656, 268, "%d 级" % (1 + min(10, self.score//4)), 18, u.muted, "center")
        label = {"ready": "开始", "running": "暂停", "paused": "继续",
                 "won": "再来", "lost": "再来"}[self.state]
        u.button(532, 396, 118, 66, label, TEAL, WHITE)
        u.button(662, 396, 118, 66, "重置", u.card, u.ink)

    def draw(self, u):
        if self.state == "running":
            if self.desk.clock.alert:
                self.state = "paused"
            elif self.desk.uptime >= self.due:
                self._step()
                self.due = self.desk.uptime + self._period()
            # Extra touch-triggered draws must neither accelerate nor stall play.
            self.interval = self.due - self.desk.uptime if self.state == "running" else 0
        self._field(u)
        self._controls(u)
