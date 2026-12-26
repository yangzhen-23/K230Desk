"""横屏相机、相册与离线扫码。画面来自 Vision，所有控件都画到独立画布。"""

_BLACK = (22, 22, 25)
_WHITE = (255, 255, 255)
_YELLOW = (255, 213, 36)
_MINT = (90, 247, 199)


def _corners(u, x, y, w, h, length, stroke, color):
    for left in (x, x + w - length):
        for top in (y, y + h - length):
            u.rect(left, top if top == y else top + length - stroke,
                   length, stroke, color)
            u.rect(left if left == x else left + length - stroke, top,
                   stroke, length, color)


def _camera_button(u):
    u.button(678, 10, 106, 52, "相机", _BLACK, _WHITE)


class _LiveApp:
    interval = 60

    def __init__(self, desk):
        self.desk = desk
        self.vision = desk.vision
        self.preview = None
        self.vision.start()

    def close(self):
        self.preview = None
        self.vision.stop()


class CameraApp(_LiveApp):
    def draw(self, u):
        self.preview = self.vision.frame()
        u.img.draw_image(self.preview, 0, 0)
        u.rect(354, 14, 92, 44, _BLACK, 22)
        u.text(400, 36, "照片", 20, _YELLOW, "center")

        # 横握时用右拇指切换模式、拍照和查看相册。
        u.rect(677, 75, 106, 330, _BLACK, 53)
        _corners(u, 715, 100, 30, 28, 9, 3, _WHITE)
        u.rect(712, 113, 36, 3, _WHITE)
        u.text(730, 149, "扫码", 18, _WHITE, "center")
        u.circle(730, 240, 42, _WHITE)
        u.circle(730, 240, 38, _BLACK)
        u.circle(730, 240, 33, _WHITE)
        u.rect(713, 321, 30, 24, _WHITE, 5)
        u.rect(715, 323, 26, 20, _BLACK, 4)
        u.rect(718, 326, 30, 24, _WHITE, 5)
        u.circle(726, 334, 3, _BLACK)
        u.text(730, 371, "相册", 18, _WHITE, "center")

    def tap(self, x, y):
        if not 677 <= x < 783:
            return
        if 75 <= y < 181:
            self.desk.open("scan")
        elif 190 <= y < 290 and self.preview is not None:
            try:
                self.vision.save(self.preview)
                self.desk.toast("已保存到相册")
            except OSError:
                self.desk.toast("保存失败，请检查存储卡")
        elif 299 <= y < 405:
            self.desk.open("album")


class AlbumApp:
    def __init__(self, desk):
        self.desk = desk
        self.index = 0
        self.controls = True
        self.read_error = False
        try:
            self.files = desk.vision.photos()
        except OSError:
            self.files = []
            self.read_error = True
        self.photo = None
        self.loaded = None

    def _load(self):
        if self.loaded == self.index:
            return
        import image
        self.photo = None
        path = self.desk.vision.DIRECTORY + "/" + self.files[self.index]
        try:
            self.photo = image.Image(path).to_rgb565()
        except (OSError, RuntimeError, ValueError):
            # 单张图片损坏时仍可以翻页查看其他照片。
            pass
        self.loaded = self.index

    def draw(self, u):
        if not self.files:
            u.rect(0, 0, 800, 480, u.bg)
            u.text(400, 36, "相册", 24, u.ink, "center")
            u.rect(360, 124, 72, 58, u.line, 12)
            u.rect(370, 134, 72, 58, u.blue, 12)
            u.circle(391, 154, 7, _WHITE)
            u.rect(382, 171, 48, 6, _WHITE, 3)
            title = "无法读取相册" if self.read_error else "还没有照片"
            hint = "请检查存储卡" if self.read_error else "用相机拍下的照片会显示在这里"
            u.text(400, 235, title, 28, u.ink, "center")
            u.text(400, 272, hint, 20, u.muted, "center")
            u.button(312, 304, 176, 54, "打开相机", u.blue, _WHITE)
            return

        self._load()
        u.rect(0, 0, 800, 480, (0, 0, 0))
        if self.photo is None:
            u.text(400, 240, "无法打开这张照片", 24, _WHITE, "center")
        else:
            u.img.draw_image(self.photo, 0, 0)
        if not self.controls:
            return
        _camera_button(u)
        u.rect(310, 12, 180, 48, _BLACK, 24)
        count = "%d / %d" % (self.index + 1, len(self.files))
        u.text(400, 36, count, 21, _WHITE, "center")
        u.rect(272, 409, 256, 46, _BLACK, 23)
        u.text(400, 432, self.files[self.index], 20, _WHITE, "center")
        if self.index > 0:
            u.button(16, 405, 120, 54, "上一张", _BLACK, _WHITE)
        if self.index + 1 < len(self.files):
            u.button(664, 405, 120, 54, "下一张", _BLACK, _WHITE)

    def tap(self, x, y):
        if not self.files:
            if 312 <= x < 488 and 304 <= y < 358:
                self.desk.open("camera")
        elif not self.controls:
            self.controls = True
        elif 678 <= x < 784 and 10 <= y < 62:
            self.desk.open("camera")
        elif 16 <= x < 136 and 405 <= y < 459 and self.index > 0:
            self.index -= 1
        elif 664 <= x < 784 and 405 <= y < 459 and self.index + 1 < len(self.files):
            self.index += 1
        else:
            self.controls = False

    def close(self):
        self.photo = None


def _qr_lines(text):
    # 只显示纯文本。去掉控制符，限制每行宽度，避免长链接越出卡片。
    lines = []
    line = ""
    width = 0
    for char in text:
        if char == "\n":
            if line:
                lines.append(line)
            line = ""
            width = 0
            continue
        if ord(char) < 32 or ord(char) == 127:
            char = " "
        advance = 14 if 32 <= ord(char) <= 126 and char not in "WMwm@" else 22
        if width + advance > 690:
            lines.append(line)
            line = ""
            width = 0
        line += char
        width += advance
    if line:
        lines.append(line)
    return lines or ["（空内容）"]


class ScanApp(_LiveApp):
    def __init__(self, desk):
        super().__init__(desk)
        self.lines = None
        self.skip = 0

    def draw(self, u):
        if self.lines is None:
            self.preview = self.vision.frame()
            # 降低识别频率，留出时间响应触摸和刷新取景画面。
            if self.skip == 0:
                result = self.vision.scan(self.preview)
                if result is not None:
                    text, self.bounds = result
                    self.lines = _qr_lines(text)
                    self.page = 0
                    self.pages = (len(self.lines) + 3) // 4
            self.skip = (self.skip + 1) % 3
        u.img.draw_image(self.preview, 0, 0)
        _camera_button(u)
        if self.lines is None:
            _corners(u, 249, 76, 302, 302, 34, 6, _MINT)
            u.rect(258, 399, 284, 52, _BLACK, 26)
            u.text(400, 425, "将二维码放入框内", 22, _WHITE, "center")
            return

        x, y, w, h = self.bounds
        if min(w, h) >= 16:
            _corners(u, x, y, w, h, min(24, w // 2, h // 2), 4, _MINT)
        u.rect(20, 203, 760, 259, u.card, 28)
        u.text(48, 239, "二维码内容", 23, u.ink)
        for i, line in enumerate(self.lines[self.page * 4:self.page * 4 + 4]):
            u.text(48, 281 + i * 27, line, 20, u.ink)
        if self.pages > 1:
            if self.page > 0:
                u.button(43, 391, 110, 52, "上一页", u.bg, u.blue, 19)
            count = "%d / %d" % (self.page + 1, self.pages)
            u.text(203, 417, count, 17, u.muted, "center")
            if self.page + 1 < self.pages:
                u.button(252, 391, 110, 52, "下一页", u.bg, u.blue, 19)
        u.button(611, 391, 145, 52, "继续扫描", u.blue, _WHITE)

    def tap(self, x, y):
        if 678 <= x < 784 and 10 <= y < 62:
            self.desk.open("camera")
        elif self.lines is not None and 391 <= y < 443:
            if 611 <= x < 756:
                self.lines = None
                self.skip = 1
            elif 43 <= x < 153 and self.page > 0:
                self.page -= 1
            elif 252 <= x < 362 and self.page + 1 < self.pages:
                self.page += 1
