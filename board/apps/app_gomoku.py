"""Free-style Gomoku. Slide to aim on the small touch panel, lift to play."""
from desk_ui import WHITE, inside

TITLE = "五子棋"
SIZE = 15
STEP = 25
X, Y = 57, 93
# A one-cell border terminates a run without wrapping to the next row.
STRIDE = SIZE + 2
AXES = (1, STRIDE, STRIDE - 1, STRIDE + 1)
RED = (236, 80, 57)
GRID = (137, 88, 47)


def _at(col, row):
    return (row + 1) * STRIDE + col + 1


def _xy(pos):
    row, col = divmod(pos, STRIDE)
    return X + (col - 1) * STEP, Y + (row - 1) * STEP


def _label(pos):
    row, col = divmod(pos, STRIDE)
    return chr(64 + col) + str(row)


def _ends(board, pos, delta, side):
    left = right = pos
    while board[left - delta] == side:
        left -= delta
    while board[right + delta] == side:
        right += delta
    return left, right


def _score(board, pos, side):
    # Ratings for a line with one or both ends open, respectively.
    score = 0
    for delta in AXES:
        left, right = _ends(board, pos, delta, side)
        length = 1 + (right - left) // delta
        if length >= 5:
            return 1000000
        openings = int(board[left - delta] == 0) + int(board[right + delta] == 0)
        if openings == 2:
            score += (0, 1, 15, 450, 14000)[length]
        elif openings:
            score += (0, 0, 4, 50, 1500)[length]
    return score


def _choose(board, moves):
    # Only neighbours can complete or block a line on this turn.
    seen = bytearray(len(board))
    best, value = None, -1
    for pos in moves:
        for delta in AXES:
            for cell in (pos - delta, pos + delta):
                if board[cell] or seen[cell]:
                    continue
                seen[cell] = 1
                attack = _score(board, cell, 2)
                defend = _score(board, cell, 1)
                score = 11 * attack + 10 * defend
                if score > value:
                    best, value = cell, score
    return best


def _stone(u, x, y, side, r=10):
    dark = side == 1
    u.circle(x, y, r, (19, 25, 37) if dark else (166, 158, 151))
    u.circle(x, y - 1, r - 1, (41, 50, 66) if dark else (244, 245, 252))
    u.circle(x - r//3, y - r//3, r//3, (75, 87, 102) if dark else WHITE)


class App:
    def __init__(self, desk):
        self.desk = desk
        self.bot = True
        self.reset()

    def reset(self):
        self.board = bytearray(STRIDE * STRIDE)
        for i in range(STRIDE):
            self.board[i] = self.board[(STRIDE-1)*STRIDE+i] = 3
            self.board[i*STRIDE] = self.board[i*STRIDE+STRIDE-1] = 3
        self.moves = []
        self.target = self.win = None
        self.interval = 0
        self.aiming = False
        self.turn = 1

    def play(self, cell):
        if self.win or self.board[cell] or len(self.moves) == SIZE * SIZE:
            return
        self.board[cell] = self.turn
        self.moves.append(cell)
        self.interval = 0
        for delta in AXES:
            a, b = _ends(self.board, cell, delta, self.turn)
            if b - a >= 4 * delta:
                self.win = (a, b)
                return
        if len(self.moves) < SIZE * SIZE:
            self.turn = 3 - self.turn
            if self.bot and self.turn == 2:
                self.reply_at = self.desk.uptime + 240
                self.interval = 240

    def undo(self):
        self.interval = 0
        self.win = None
        # On a human win, or before the machine replies, only one move is due.
        if self.moves:
            if self.bot and self.board[self.moves[-1]] == 2:
                self.board[self.moves.pop()] = 0
            self.board[self.moves.pop()] = 0
        self.turn = 1 + len(self.moves) % 2

    def tap(self, x, y):
        self.aiming = False
        self.target = None
        if inside(x, y, 450, 74, 312, 60):
            bot = x < 606
            if bot != self.bot:
                self.bot = bot
                self.reset()
        elif inside(x, y, 450, 398, 150, 64):
            self.undo()
        elif inside(x, y, 612, 398, 150, 64):
            self.reset()
        elif not self.interval and not self.win and len(self.moves) < SIZE * SIZE:
            self.aiming = True
            self.move(x, y)
            self.aiming = self.target is not None

    def move(self, x, y):
        if self.aiming:
            col = (x - X + STEP//2) // STEP
            row = (y - Y + STEP//2) // STEP
            self.target = _at(col, row) if 0 <= col < SIZE and 0 <= row < SIZE else None

    def release(self):
        if self.target is not None:
            self.play(self.target)
        self.cancel_touch()

    def cancel_touch(self):
        self.aiming = False
        self.target = None

    def _board(self, u, wood):
        u.rect(38, 78, 388, 388, (155, 95, 50), 18)
        u.rect(38, 74, 388, 388, wood, 18)
        for i in range(SIZE):
            u.rect(X + STEP*i, Y, 1, 351, GRID)
            u.rect(X, Y + STEP*i, 351, 1, GRID)
        for col, row in ((3, 3), (11, 3), (7, 7), (3, 11), (11, 11)):
            u.circle(X + STEP*col, Y + STEP*row, 4, GRID)
        for cell in self.moves:
            x, y = _xy(cell)
            _stone(u, x, y, self.board[cell])
        if self.win:
            ax, ay = _xy(self.win[0])
            bx, by = _xy(self.win[1])
            u.img.draw_line(ax, ay, bx, by, color=RED, thickness=3)
        elif self.moves:
            x, y = _xy(self.moves[-1])
            u.circle(x, y, 3, RED)
        if self.target:
            x, y = _xy(self.target)
            tint = RED if self.board[self.target] else (0, 108, 152)
            for i in (-1, 1):
                u.rect(x + i*14 - 1, y - 6, 3, 13, tint)
                u.rect(x - 6, y + i*14 - 1, 13, 3, tint)

    def _zoom(self, u, wood):
        cell = self.target or (self.moves[-1] if self.moves else _at(7, 7))
        u.rect(450, 264, 312, 118, u.card, 20)
        u.rect(462, 275, 96, 96, wood, 14)
        for offset in (-32, 0, 32):
            u.rect(463, 323 + offset, 94, 1, GRID)
            u.rect(510 + offset, 276, 1, 94, GRID)
        for row in (-1, 0, 1):
            for col in (-1, 0, 1):
                side = self.board[cell + col + row*STRIDE]
                if side in (1, 2):
                    _stone(u, 510 + col*32, 323 + row*32, side, 14)
        u.circle(510, 323, 4, RED)
        title, hint = "滑动选点", "松手落子"
        if self.target:
            title = "选点  " + _label(cell)
            hint = "已有棋子" if self.board[cell] else "移出棋盘取消"
        elif self.moves:
            title = "上手  " + _label(cell)
            hint = "红点为最新落子"
        u.text(580, 305, title, 23, u.ink)
        u.text(580, 342, hint, 18, u.muted)

    def draw(self, u):
        if self.interval and self.desk.uptime >= self.reply_at:
            self.play(_choose(self.board, self.moves))
        wood = (218, 171, 112) if u.dark else (247, 207, 145)
        self._board(u, wood)
        u.rect(450, 74, 312, 60, u.line, 20)
        for i, title in enumerate(("人机对战", "双人对战")):
            x = 454 + i*152
            selected = self.bot == (i == 0)
            if selected:
                u.rect(x, 78, 152, 52, u.card, 17)
            u.text(x + 76, 104, title, 21, u.blue if selected else u.muted, "center")
        u.rect(450, 150, 312, 98, u.card, 20)
        _stone(u, 510, 199, self.turn, 31)
        status = "黑方" if self.turn == 1 else "白方"
        if self.win:
            status += "获胜"
        elif len(self.moves) == SIZE*SIZE:
            status = "平局"
        else:
            status += "思考中" if self.interval else "落子"
        u.text(580, 182, status, 27, u.ink)
        info = "你执黑棋" if self.bot else "黑棋先行"
        u.text(580, 219, "已下 %d 手" % len(self.moves) if self.moves else info, 18, u.muted)
        self._zoom(u, wood)
        u.button(450, 398, 150, 64, "悔棋", u.card, u.blue if self.moves else u.muted)
        u.button(612, 398, 150, 64, "重新开局", u.blue, WHITE)
