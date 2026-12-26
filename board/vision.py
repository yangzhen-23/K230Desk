"""CanMV 摄像头。Display、MediaManager 的生命周期由桌面负责。"""

import gc
import os


class Vision:
    DIRECTORY = "/sdcard/DCIM"

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.sensor = None
        self.running = False

    def prepare(self):
        """可在 MediaManager.init() 前调用。此时只配置摄像头，不采集。"""
        if self.sensor is not None:
            return
        from media.sensor import Sensor

        # 01Studio 2.4 寸版例程使用 4:3 的输入模式。
        if self.width == 640 and self.height == 480:
            self.sensor = Sensor(width=1280, height=960)
        else:
            self.sensor = Sensor()
        try:
            self.sensor.reset()
            self.sensor.set_framesize(width=self.width, height=self.height)
            self.sensor.set_pixformat(Sensor.RGB565)
        except Exception:
            self.stop()
            raise

    def start(self):
        """在 MediaManager.init() 后调用，退出应用再进入时重新配置。"""
        if self.running:
            return
        self.prepare()
        try:
            self.sensor.run()
            self.running = True
        except Exception:
            self.stop()
            raise

    def stop(self):
        if self.sensor is None:
            return
        try:
            self.sensor.stop()
        except Exception as error:
            # 传感器初始化中途失败时，部分固件也会拒绝 stop。
            print("Camera stop:", error)
        finally:
            self.running = False
            self.sensor = None
            # 在下次打开同一 CSI 前清理旧 Sensor 和关联的帧缓冲。
            gc.collect()

    def frame(self):
        """返回 RGB565 帧，下一次取帧或停流前需要完成保存和绘制。"""
        if not self.running:
            raise RuntimeError("Camera is not running")
        return self.sensor.snapshot()

    def scan(self, img):
        codes = img.find_qrcodes()
        if not codes:
            return None
        code = codes[0]
        text = code.payload()
        if isinstance(text, bytes):
            try:
                text = text.decode("utf-8")
            except UnicodeError:
                text = str(text)
        return text, tuple(code.rect())

    def _entries(self):
        try:
            return os.listdir(self.DIRECTORY)
        except OSError as error:
            if error.args and error.args[0] == 2:  # ENOENT
                return None
            raise

    def _numbered(self, entries, include_pending=False):
        for name in entries:
            lower = name.lower()
            pending = include_pending and lower.startswith("kdt_")
            if (lower.startswith("img_") or pending) and lower.endswith(".jpg"):
                number = name[4:-4]
                if number.isdigit():
                    yield int(number), name

    def photos(self):
        """只列出编号照片，从新到旧。浏览空相册不会创建目录。"""
        items = list(self._numbered(self._entries() or []))
        items.sort(reverse=True)
        return [name for number, name in items]

    def save(self, img):
        """在绘制按钮前调用。写完 JPEG 才将它加入相册，返回文件名。"""
        entries = self._entries()
        if entries is None:
            os.mkdir(self.DIRECTORY)
            entries = []
        next_id = 1
        # 跳过上次写入中断时留下的临时文件，避免覆盖已有内容。
        for number, _ in self._numbered(entries, include_pending=True):
            next_id = max(next_id, number + 1)
        name = "IMG_%04d.jpg" % next_id
        temp = self.DIRECTORY + "/KDT_%04d.jpg" % next_id
        img.save(temp, quality=90)
        os.rename(temp, self.DIRECTORY + "/" + name)
        return name
