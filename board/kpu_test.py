"""CanMV 单次自检。使用 SD 卡例程图，不开相机，不登记人脸。"""
import sys
import time
import os
import gc
import image
from media.display import Display
from media.media import MediaManager

for folder in ("/sdcard/kdesk", "/sdcard/kdesk/apps"):
    if folder not in sys.path:
        sys.path.append(folder)

from desktop import Desk
ROOT = "/sdcard/kdesk/"


def log(*args):
    print(*args)
    with open(ROOT + "yzcheck.log", "a") as file:
        file.write(" ".join(str(value) for value in args) + "\n")


class Sample:
    testing = True
    running = False
    sample = None

    def start(self):
        self.running = True

    def stop(self):
        self.running = False
        self.sample = None

    def frame(self):
        return self.sample

    def load(self, filename, roi):
        raw = image.Image("/sdcard/examples/utils/" + filename + ".jpg").to_rgb565()
        self.sample = image.Image(800, 480, image.RGB565)
        if roi:
            self.sample.draw_image(raw, 0, 0, roi=roi, x_size=800, y_size=480)
        else:
            self.sample.draw_image(raw, 0, 0, x_size=800, y_size=480)


def check(desk, name, filename, roi=None, fruit=False):
    desk.open(name)
    app = desk.page
    app.fruit = fruit
    desk.draw()
    Display.show_image(desk.ui.img)
    desk.vision.load(filename, roi)
    for i in range(2):
        os.exitpoint()
        start = time.ticks_ms()
        desk.draw()
        if app.error:
            raise RuntimeError(app.error)
        ms = time.ticks_diff(time.ticks_ms(), start)
        data = app.results
        if name == "classify":
            summary = data
        elif name == "hands":
            summary = [(r[4], len(r[6])) for r in data]
        elif name == "face":
            summary = ("single feature", app.engine._pending is not None)
        else:
            summary = [r[4] for r in data]
        log("INFER", name, filename, i, ms, "ms", len(data), summary)
        Display.show_image(desk.ui.img)
    try:
        desk.ui.img.save(ROOT + "yzcheck_" + ("fruit" if fruit else name) + ".jpg", quality=90)
    except Exception as error:
        log("preview", error)
    desk.touch("tap", 730, 36)
    assert app.paused
    desk.draw()
    Display.show_image(desk.ui.img)
    time.sleep_ms(650)
    desk.touch("tap", 50, 35)
    assert desk.name == "home"


def samples(desk):
    camera = desk.vision
    try:
        desk.vision = Sample()
        desk.page.menu("vision")
        desk.step(350)
        desk.draw()
        Display.show_image(desk.ui.img)
        log("KPU CHECK START", desk.page.groups[1])
        cases = (("detect", "test"), ("classify", "test"),
                 ("classify", "test_apple", None, True),
                 ("face", "test", (145, 203, 150, 90)),
                 ("hands", "test", (210, 118, 160, 96)))
        for args in cases:
            try:
                check(desk, *args)
            except Exception as error:
                sys.print_exception(error)
                with open(ROOT + "yzcheck.log", "a") as file:
                    sys.print_exception(error, file)
                desk.home()
            gc.collect()
            log("heap", gc.mem_free())
        log("KPU CHECK DONE")
    finally:
        desk.home()
        desk.vision = camera


def run_check():
    desk = None
    os.exitpoint(os.EXITPOINT_ENABLE)
    try:
        Display.init(Display.ST7701, width=800, height=480, to_ide=True, quality=92)
        MediaManager.init()
        desk = Desk(image.Image(800, 480, image.RGB565))
        samples(desk)
        desk.draw()
        Display.show_image(desk.ui.img)
    finally:
        if desk:
            desk.close()
        Display.deinit()
        os.exitpoint(os.EXITPOINT_ENABLE_SLEEP)
        time.sleep_ms(100)
        MediaManager.deinit()
        gc.collect()


if __name__ == "__main__":
    run_check()
