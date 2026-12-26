"""拍照识别中英文，复用板载 CanMV 的两个 OCR 模型和字典。"""

import gc


_DET = "/sdcard/examples/kmodel/ocr_det_int16.kmodel"
_REC = "/sdcard/examples/kmodel/ocr_rec_int16.kmodel"
_DICT = "/sdcard/examples/utils/dict.txt"
_WHITE = (255, 255, 255)
_BLACK = (22, 22, 25)


def _alphabet():
    # 原字典倒数第二行为空格，最后一项是 CTC 留白。不能 strip 整个文件。
    with open(_DICT, "rb") as file:
        words = file.read().decode("utf-8").replace("\r", "").split("\n")
    if len(words) != 6549:
        raise ValueError("OCR dictionary does not match the recognition model")
    if not words[-2]:
        words[-2] = " "
    return words


def _reading_order(parts):
    # 检测器返回的顺序与阅读顺序无关。先按行归组，再从左到右连接各片段。
    parts.sort()
    lines = []
    row = []
    for cy, x, h, text in parts:
        if row and cy - baseline > min(h, row_height) * 0.55:
            row.sort()
            lines.append(" ".join(item[1] for item in row))
            row = []
        if not row:
            baseline, row_height = cy, h
        row.append((x, text))
    if row:
        row.sort()
        lines.append(" ".join(item[1] for item in row))
    return "\n".join(lines)


def recognize(frame):
    """对未叠加控件的 RGB565 帧做一次识别。只返回文本，不保存照片。"""
    from libs.PlatTasks import OCRDetectionApp, OCRRecognitionApp
    from libs.Utils import hwc2chw

    detector = reader = None
    try:
        # to_numpy_ref 借用图像内存，转换到独立的 CHW 数组前须保留 RGB888 图像。
        rgb = frame.to_rgb888()
        chw = hwc2chw(rgb.to_numpy_ref())
        del rgb
        size = [chw.shape[2], chw.shape[1]]
        detector = OCRDetectionApp("image", _DET, [640, 640], 0.25, 0.3, size, size)
        detector.config_preprocess()
        result = detector.run(chw)
        if not result["boxes"]:
            return ""

        reader = OCRRecognitionApp("image", _REC, [512, 32], _alphabet(), size, size)
        parts = []
        for box, crop in zip(result["boxes"], result["crop_images"]):
            patch = hwc2chw(crop[0])
            reader.config_preprocess(input_image_size=[patch.shape[2], patch.shape[1]])
            text = reader.run(patch)["text"].strip()
            if text:
                top = min(box[1], box[3], box[5], box[7])
                bottom = max(box[1], box[3], box[5], box[7])
                left = min(box[0], box[2], box[4], box[6])
                parts.append(((top + bottom) / 2, left, bottom - top, text))
        return _reading_order(parts)
    finally:
        # 无文字、模型加载失败或用户停止运行时也要释放已创建的推理对象。
        try:
            if reader is not None:
                reader.deinit()
        finally:
            if detector is not None:
                detector.deinit()
            gc.collect()


def _wrap(text):
    from desk_ui import text_width

    lines = []
    for paragraph in text.split("\n"):
        line = ""
        width = 0
        for char in paragraph:
            advance = text_width(char, 22)
            if width + advance > 675:
                lines.append(line)
                line = ""
                width = 0
            line += char
            width += advance
        if line:
            lines.append(line)
    return lines


class OCRApp:
    interval = 60

    def __init__(self, desk):
        self.desk = desk
        self.vision = desk.vision
        self._retake()

    def _retake(self):
        self.phase = "preview"
        self.preview = None
        self.text = ""
        self.error = ""
        self.page = 0
        self.vision.start()

    def close(self):
        self.preview = None
        self.vision.stop()
        gc.collect()

    def _read(self):
        try:
            self.text = recognize(self.preview)
        except (OSError, ImportError) as exc:
            self.error = "请检查存储卡中的 OCR 模型、字典和库"
            print("OCR files:", exc)
        except Exception as exc:
            self.error = "请重新拍摄，或检查模型与固件版本"
            print("OCR:", exc)
        finally:
            self.close()
        self.lines = _wrap(self.text)
        self.pages = (len(self.lines) + 7) // 8
        self.phase = "result"

    def draw(self, u):
        if self.phase == "preview":
            self.preview = self.vision.frame()
            u.img.draw_image(self.preview, 0, 0)
            u.rect(240, 12, 320, 48, _BLACK, 24)
            u.text(400, 36, "对准清晰、水平的中英文", 20, _WHITE, "center")
            u.button(307, 398, 186, 62, "识别文字", _WHITE, _BLACK, 24)
            return
        if self.phase == "pending":
            # 先显示冻结画面和反馈，下一帧再执行推理。
            u.img.draw_image(self.preview, 0, 0)
            u.button(307, 398, 186, 62, "正在识别…", _BLACK, _WHITE, 23)
            self.phase = "reading"
            return
        if self.phase == "reading":
            self._read()

        u.rect(0, 0, 800, 480, u.bg)
        u.text(400, 36, "识别结果", 25, u.ink, "center")
        u.rect(24, 78, 752, 298, u.card, 26)
        if not self.lines:
            title = "识别失败" if self.error else "没有识别到文字"
            hint = self.error or "让文字靠近镜头，避开反光后再试"
            u.text(400, 202, title, 27, u.ink, "center")
            u.text(400, 249, hint, 20, u.muted, "center")
        else:
            start = self.page * 8
            for i, line in enumerate(self.lines[start:start + 8]):
                u.text(50, 108 + i * 34, line, 22, u.ink)
            u.button(620, 400, 156, 58, "中英互译", u.blue, _WHITE)
        if self.pages > 1:
            if self.page > 0:
                u.button(36, 400, 126, 58, "上一页")
            count = "%d / %d" % (self.page + 1, self.pages)
            u.text(201, 429, count, 18, u.muted, "center")
            if self.page + 1 < self.pages:
                u.button(241, 400, 126, 58, "下一页")
        u.button(470, 400, 136, 58, "重拍")

    def tap(self, x, y):
        if self.phase == "preview" and self.preview is not None:
            if 307 <= x < 493 and 398 <= y < 460:
                self.phase = "pending"
        elif self.phase == "result" and 400 <= y < 458:
            if 36 <= x < 162 and self.page > 0:
                self.page -= 1
            elif 241 <= x < 367 and self.page + 1 < self.pages:
                self.page += 1
            elif 470 <= x < 606:
                self._retake()
            elif 620 <= x < 776 and self.text:
                self.desk.open("translate", self.text)
