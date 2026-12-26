"""分块读取 UTF-8 文本。书签和进度均指向原文件的字节位置。"""

import json
import os

from desk_ui import text_width

_WINDOW = 2048
_FONTS = ((20, 9, 28, "小"), (24, 8, 32, "中"), (30, 6, 42, "大"))
_COVERS = ((32, 125, 206), (209, 101, 52), (38, 148, 129), (116, 99, 186))


def _wrap(text, size):
    """返回每行在原文里的起止位置。软换行尽可能保留英文单词。"""
    i, n = 0, len(text)
    while i < n:
        start, space, width = i, i, 0
        while i < n and text[i] not in "\r\n":
            ch = text[i]
            advance = text_width(ch, size)
            if width + advance > 690:
                if ch in "，。！？、；：”）":
                    i += 1
                elif space > start and ch != " " and ord(ch) < 128:
                    i = space
                break
            i += 1
            width += advance
            if ch in " \t" or ord(ch) >= 128:
                space = i
        line = text[start:i].replace("\t", " ").rstrip()
        if i < n and text[i] in "\r\n":
            i += 2 if text[i:i + 2] == "\r\n" else 1
        yield start, i, line


def _page(path, start, zoom, backwards=False, stop=None):
    """前读或从当前位置回看一页。最多取一个窗口，再补一字节判断 UTF-8 边界。"""
    base = max(0, start - _WINDOW) if backwards else start
    length = start - base if backwards else _WINDOW
    if stop is not None:
        length = min(length, stop - base)
    with open(path, "rb") as stream:
        stream.seek(base)
        raw = stream.read(length + 1)
    end = min(length, len(raw))
    while 0 < end < len(raw) and raw[end] & 0xC0 == 0x80:
        end -= 1
    skip = 0
    if backwards:
        while skip < end and raw[skip] & 0xC0 == 0x80:
            skip += 1
    if base == 0 and raw.startswith(b"\xef\xbb\xbf"):
        skip = 3
    text = raw[skip:end].decode("utf-8")
    if not text or "\x00" in text:
        raise ValueError("Empty or invalid text")
    size, count = _FONTS[zoom][:2]
    rows = []
    for row in _wrap(text, size):
        rows.append(row)
        if len(rows) == count and not backwards:
            break
        if len(rows) > count:
            rows.pop(0)
    left, right = rows[0][0], rows[-1][1]
    first = base + skip + len(text[:left].encode()) if left else base
    last = base + skip + len(text[:right].encode())
    return first, last, [r[2] for r in rows], text[left:right]


def _title(name, width, size):
    name = name[:-4]
    if text_width(name, size) <= width:
        return name
    while name and text_width(name, size) > width - size:
        name = name[:-1]
    return name + "..."


class ReaderApp:
    DIRECTORY = "/sdcard/books"

    def __init__(self, desk):
        self.desk = desk
        self.name = None
        self.shelf = 0
        self.revision = 0
        self.records = {}
        self._refresh()

    def _state_path(self, slot):
        return self.DIRECTORY + "/.reader%d.json" % slot

    def _refresh(self):
        try:
            self.books = sorted(n for n in os.listdir(self.DIRECTORY)
                                if n.lower().endswith(".txt") and not n.startswith("."))
        except OSError:
            self.books = []
        self.shelf = min(self.shelf, max(0, (len(self.books) - 1) // 4))
        # 交替写两份记录。若掉电中断写入，仍可使用上一次的记录。
        for slot in (0, 1):
            try:
                with open(self._state_path(slot)) as f:
                    rev, data = json.load(f)
                if isinstance(data, dict) and isinstance(rev, int) and rev > self.revision:
                    self.revision, self.records = rev, data
            except (OSError, ValueError, TypeError):
                pass

    def _record(self, name):
        data = self.records.get(name)
        if isinstance(data, list) and len(data) == 5 and all(isinstance(n, int) for n in data):
            total, start, end, zoom, mark = data
            if 0 <= start < end <= total and 0 <= zoom < 3 and -1 <= mark < total:
                return data
        return None

    def _save(self):
        data = [self.total, self.start, self.end, self.zoom, self.mark]
        if self.records.get(self.name) == data:
            return
        self.records[self.name] = data
        rev = self.revision + 1
        try:
            with open(self._state_path(rev % 2), "w") as f:
                json.dump([rev, self.records], f)
            self.revision = rev
        except OSError:
            self.desk.toast("进度未写入，请检查存储卡")

    def _show(self, pos, zoom, backwards=False, stop=None):
        try:
            page = _page(self.path, pos, zoom, backwards, stop)
        except (OSError, ValueError, UnicodeError):
            self.desk.toast("无法读取，请检查 UTF-8 编码和文件内容")
            return False
        self.start, self.end, self.lines, self.text = page
        self.zoom = zoom
        self._save()
        return True

    def _open(self, name):
        self.path = self.DIRECTORY + "/" + name
        try:
            self.total = os.stat(self.path)[6]
        except OSError:
            self.desk.toast("文件已移除，请刷新书架")
            return
        if not self.total:
            self.desk.toast("这本书还没有内容")
            return
        self.name = name
        self.trail = []
        data = self._record(name)
        pos, end, zoom, self.mark = (0, None, 1, -1)
        if data and data[0] == self.total:
            pos, end, zoom, self.mark = data[1:]
        if not self._show(pos, zoom, stop=end):
            self.name = None

    def _turn(self, forward):
        if forward and self.end < self.total:
            old = self.start
            if self._show(self.end, self.zoom):
                self.trail.append(old)
                self.trail = self.trail[-24:]
        elif not forward and self.start > 0:
            if self.trail:
                if self._show(self.trail[-1], self.zoom, stop=self.start):
                    self.trail.pop()
            else:
                self._show(self.start, self.zoom, backwards=True)

    def _translate(self):
        english = "".join(ch if 32 <= ord(ch) < 127 else " " for ch in self.text)
        if any("a" <= ch.lower() <= "z" for ch in english):
            self.desk.open("translate", " ".join(english.split()))
        else:
            self.desk.toast("本页没有英文")

    def _draw_shelf(self, u):
        u.text(24, 96, "我的书架   %d 本" % len(self.books), 23)
        u.button(668, 73, 114, 46, "刷新", size=20)
        if not self.books:
            u.text(400, 210, "书架还是空的", 28, u.ink, "center")
            u.text(400, 263, "将 UTF-8 编码的 TXT 文件放入 /sdcard/books/", 21, u.muted, "center")
            u.text(400, 299, "然后轻点右上角的刷新", 20, u.muted, "center")
            return
        first = self.shelf * 4
        for i, name in enumerate(self.books[first:first + 4]):
            y = 128 + i * 70
            u.rect(18, y, 764, 62, u.card, 16)
            u.rect(36, y + 11, 32, 40, _COVERS[i], 5)
            u.rect(42, y + 12, 2, 38, u.card)
            u.rect(48, y + 20, 14, 2, u.card)
            u.text(86, y + 31, _title(name, 478, 22), 22)
            data = self._record(name)
            if data and data[4] >= 0:
                u.text(625, y + 31, "有书签", 17, u.blue, "right")
            label = "已读 %d%%" % (100 * data[2] // data[0]) if data else "未读"
            u.text(756, y + 31, label, 18, u.muted, "right")
        pages = (len(self.books) + 3) // 4
        if self.shelf:
            u.button(18, 416, 140, 52, "上一页")
        u.text(400, 442, "%d / %d" % (self.shelf + 1, pages), 21, u.muted, "center")
        if self.shelf + 1 < pages:
            u.button(642, 416, 140, 52, "下一页")

    def draw(self, u):
        if self.name is None:
            self._draw_shelf(u)
            return
        size, count, step, label = _FONTS[self.zoom]
        u.text(24, 96, _title(self.name, 385, 21), 21)
        u.button(430, 73, 106, 46, "字号 " + label, size=19)
        u.button(546, 73, 108, 46, "取消书签" if self.mark == self.start else "存书签", size=19)
        u.button(664, 73, 118, 46, "去书签", color=u.blue if self.mark >= 0 else u.muted, size=19)
        u.rect(18, 127, 764, 278, u.card, 18)
        first = 266 - (count - 1) * step // 2
        for i, line in enumerate(self.lines):
            if line:
                u.text(44, first + step * i, line, size)
        u.button(18, 416, 114, 52, "书架")
        u.button(142, 416, 140, 52, "上一页", color=u.blue if self.start else u.muted)
        u.text(400, 433, "%d%%" % (100 * self.end // self.total), 19, u.muted, "center")
        u.rect(324, 456, 152, 5, u.line, 2)
        u.rect(324, 456, max(4, 152 * self.end // self.total), 5, u.blue, 2)
        u.button(518, 416, 140, 52, "下一页", color=u.blue if self.end < self.total else u.muted)
        u.button(668, 416, 114, 52, "译本页")

    def tap(self, x, y):
        if self.name is None:
            if 73 <= y < 119 and 668 <= x < 782:
                self._refresh()
            elif 128 <= y < 408 and 18 <= x < 782:
                row, dy = divmod(y - 128, 70)
                index = self.shelf * 4 + row
                if dy < 62 and index < len(self.books):
                    self._open(self.books[index])
            elif 416 <= y < 468:
                if 18 <= x < 158 and self.shelf:
                    self.shelf -= 1
                elif 642 <= x < 782 and (self.shelf + 1) * 4 < len(self.books):
                    self.shelf += 1
        elif 73 <= y < 119:
            if 430 <= x < 536:
                if self._show(self.start, (self.zoom + 1) % 3):
                    self.trail = []
            elif 546 <= x < 654:
                self.mark = -1 if self.mark == self.start else self.start
                self._save()
            elif 664 <= x < 782 and self.mark >= 0:
                if self._show(self.mark, self.zoom):
                    self.trail = []
        elif 127 <= y < 405:
            self._turn(x >= 400)
        elif 416 <= y < 468:
            if 18 <= x < 132:
                self.name = None
            elif 142 <= x < 282:
                self._turn(False)
            elif 518 <= x < 658:
                self._turn(True)
            elif 668 <= x < 782:
                self._translate()
