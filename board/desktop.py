"""YZ launcher. The event loop owns the screen, timing and media resources."""
import gc
import os
import sys
import time

from desk_ui import UI, WHITE, BLACK, inside
from clocks import Clocks
from pier import Home, weekday
from sea import Sea
from vision import Vision
import connectivity as online

ROOT = "/sdcard/kdesk"
FULL = ("camera", "scan", "album", "ocr", "assistant", "weather") + ("classify", "detect", "face", "hands")
# Identifier, title, module, class, short icon label, icon tint
BLUE = (0, 113, 240)
TEAL = (0, 151, 145)
ORANGE = (237, 123, 27)
APPS = (
    ("camera", "相机", "lens", "CameraApp", "拍", (57, 65, 83)),
    ("album", "相册", "lens", "AlbumApp", "图", (224, 71, 120)),
    ("scan", "扫码", "lens", "ScanApp", "扫", TEAL),
    ("ocr", "文字识别", "ocr_reader", "OCRApp", "Aa", BLUE),
    ("reader", "图书", "reader", "ReaderApp", "书", ORANGE),
    ("translate", "中英互译", "translate", "TranslatorApp", "译", (97, 80, 224)),
    ("clock", "时钟", "clocks", "ClockApp", "秒", (32, 39, 61)),
    ("calc", "计算器", "utilities", "CalculatorApp", "+", ORANGE),
    ("paint", "画板", "utilities", "PaintApp", "绘", (212, 80, 68)),
    ("weather", "天气", "weather_app", "WeatherApp", "晴", TEAL),
    ("classify", "物体识别", "ai_view", "ClassifyApp", "物", (109, 75, 225)),
    ("detect", "物体检测", "ai_view", "DetectApp", "框", TEAL),
    ("face", "人脸识别", "ai_view", "FaceApp", "脸", BLUE),
    ("hands", "手部识别", "ai_view", "HandApp", "手", (238, 85, 96)),
    ("wifi", "Wi-Fi", "connectivity", "WiFiApp", "W", BLUE),
    ("settings", "设置", "preferences", "SettingsApp", "设", (88, 101, 126)),
)
DATE = ("date", "日期与时间", "preferences", "DateApp", "", BLUE)
ASSISTANT = ("assistant", "大肥鱼", "ocean_chat", "Chat", "", BLUE)


def report(error):
    printer = getattr(sys, "print_exception", None)
    if printer:
        printer(error)
    else:
        print(type(error), error)


def extensions():
    # Only files named app_*.py are considered extensions.
    result = []
    try:
        names = os.listdir(ROOT + "/apps")
    except OSError:
        return result
    for name in sorted(names):
        if not name.endswith(".py") or name.startswith("_"):
            continue
        module = name[:-3]
        if not module.startswith("app_"):
            continue
        try:
            ext = __import__(module)
            if not callable(ext.App):
                raise TypeError("Missing App class")
            title = str(ext.TITLE)[:7]
            result.append((module, title, module, "App", title[:1], TEAL))
        except Exception as error:
            print("Skipping extension", name)
            report(error)
    return result


class Desk:
    def __init__(self, screen):
        self.ui = UI(screen)
        self.vision = Vision(800, 480)
        self.apps = {a[0]: a for a in APPS + (DATE, ASSISTANT)}
        self.root = ROOT
        self.clock = Clocks()
        self.wait_for_tap = False
        self.uptime = 0
        self.draft = ""
        self.message = ""
        self.msg_time = 0
        self.name = "home"
        for entry in extensions():
            self.apps[entry[0]] = entry
        self.sea = None
        self.page = Home(self)
        self.dirty = True
        self.since_draw = 0
        try:
            with open(ROOT+"/theme.txt", "r") as f:
                self.ui.theme(f.read(8).strip() == "night")
        except OSError:
            pass
        self.load_paper()

    def load_paper(self):
        self.sea = None
        gc.collect()
        try:
            self.sea = Sea(self.root, self.ui.dark)
        except Exception as error:
            report(error)

    def background(self, u):
        if self.sea:
            self.sea.draw(u, self.uptime)
        else:
            u.rect(0,0,800,480,(41,98,139))
            u.rect(0,345,800,135,(211,157,98))

    def set_theme(self, dark):
        self.ui.theme(dark)
        self.load_paper()
        try:
            with open(ROOT+"/theme.txt", "w") as file:
                file.write("night" if dark else "dawn")
        except OSError:
            self.toast("存储卡不可写，仅本次生效")

    def toast(self, text):
        self.message = text
        self.msg_time = 1700
        self.dirty = True

    def close(self):
        old, self.page = self.page, None
        if hasattr(old, "close"):
            try:
                old.close()
            except Exception as error:
                report(error)
        self.vision.stop()
        self.message = ""
        self.msg_time = 0
        del old
        gc.collect()

    def home(self):
        self.close()
        self.name = "home"
        self.page = Home(self)
        self.dirty = True

    def open(self, name, *args):
        self.close()
        if self.sprites is not None and name!="assistant":
            self.sprites.clear()
            gc.collect()
        self.name = name
        print("YZ >", name)
        info = self.apps[name]
        cls = getattr(__import__(info[2]), info[3])
        self.page = cls(self, *args)
        self.dirty = True

    def touch(self, action, x, y):
        if self.clock.alert:
            if action == "tap" and inside(x, y, 300, 252, 200, 62):
                self.clock.alert = False
                self.wait_for_tap = True
                self.dirty = True
            return
        if self.wait_for_tap:
            if action != "tap":
                return
            self.wait_for_tap = False
        if action == "tap":
            if self.name != "home" and inside(x, y, 10, 4, 114, 64):
                self.home()
            else:
                self.page.tap(x, y)
        elif action == "move" and hasattr(self.page, "move"):
            self.page.move(x, y)
            if self.name == "home":
                return
        elif action == "release" and hasattr(self.page, "release"):
            self.page.release()
        else:
            return
        self.dirty = True

    def step(self, delta):
        self.uptime += delta
        self.since_draw += delta
        was_alert = self.clock.alert
        self.clock.step(delta)
        if was_alert != self.clock.alert:
            if self.clock.alert and hasattr(self.page, "cancel_touch"):
                self.page.cancel_touch()
            self.dirty = True
        if self.msg_time:
            self.msg_time = max(self.msg_time-delta, 0)
            if not self.msg_time:
                self.message = ""
                self.dirty = True
        if self.name in ("home","assistant","weather") and not self.clock.alert:
            self.page.tick()
        interval = getattr(self.page, "interval", 0)
        if interval and self.since_draw >= interval and not self.clock.alert:
            self.dirty = True

    def draw(self):
        u = self.ui
        full = self.name in FULL
        if not full and self.name != "home":
            u.header(self.apps[self.name][1])
        self.page.draw(u)
        if self.name not in ("home", "assistant"):
            u.back(full)
        if self.clock.alert:
            u.rect(183, 148, 434, 190, u.line, 29)
            u.rect(185, 150, 430, 186, u.card, 28)
            u.text(400, 202, "倒计时结束", 30, u.ink, "center")
            u.button(300, 252, 200, 62, "知道了", u.blue, WHITE)
        elif self.message:
            u.rect(114, 352, 572, 61, BLACK, 30)
            u.text(400, 382, self.message[:23], 21, WHITE, "center")
        self.dirty = False
        self.since_draw = 0


class TouchInput:
    def __init__(self, dev):
        from machine import TOUCH
        self.tp = TOUCH(dev, range_x=800, range_y=480)
        self.up = getattr(TOUCH, "EVENT_UP", 1)
        self.down = getattr(TOUCH, "EVENT_DOWN", 2)
        self.held = False
        self.last = 0

    def poll(self, desk, now):
        pts = self.tp.read(1)
        if pts and pts[0].event != self.up:
            p = pts[0]
            action = "tap" if not self.held else "move"
            self.held = True
            self.last = now
            desk.touch(action, p.x, p.y)
        elif self.held and (pts or time.ticks_diff(now, self.last) > 100):
            self.held = False
            if pts and desk.name in ("home", "app_gomoku", "app_snake") and (pts[0].x or pts[0].y):
                desk.touch("move", pts[0].x, pts[0].y)
            desk.touch("release", 0, 0)


def run():
    import image
    from machine import TOUCH
    from media.display import Display
    from media.media import MediaManager
    import voice_input
    desk = None
    inputs = []
    os.exitpoint(os.EXITPOINT_ENABLE)
    try:
        Display.init(Display.ST7701, width=800, height=480, to_ide=True, quality=92)
        voice_input.initialize()
        MediaManager.init()
        screen = image.Image(800, 480, image.RGB565)
        desk = Desk(screen)
        diagnostic = None
        try:
            with open(ROOT + "/oceancheck.start", "rb") as marker:
                display_only = marker.read(32).strip() == b"K230Desk 2D pet check"
            os.remove(ROOT + "/oceancheck.start")
        except OSError:
            pass
        else:
            try:
                import ocean_test
                ocean_test.run(desk, display_only)
            except Exception as error:
                report(error)
                desk.home()
        # Consume the one-shot test request before loading any model.
        try:
            os.stat(ROOT + "/yzcheck.start")
            os.remove(ROOT + "/yzcheck.start")
        except OSError:
            pass
        else:
            try:
                import kpu_test
                diagnostic = kpu_test
                diagnostic.samples(desk)
            except Exception as error:
                report(error)
                desk.home()
        for dev in (0, getattr(TOUCH, "DEV_IDE", None)):
            if dev is not None:
                try:
                    inputs.append(TouchInput(dev))
                except Exception as error:
                    print("Touch", dev, error)
        print("YZ ready, inputs:", len(inputs))
        last = time.ticks_ms()
        shown = last
        was_busy = False
        checks_left = 3
        while True:
            os.exitpoint()
            now = time.ticks_ms()
            delta = max(0, time.ticks_diff(now, last))
            if desk.uptime > 600 and desk.name != "wifi":
                online.maintain(desk.uptime)
            if was_busy and not online.busy():
                print("YZ network", online._status)
                if diagnostic:
                    try:
                        diagnostic.log("Network", online._status, time.localtime()[:5])
                    except Exception as error:
                        report(error)
                    checks_left -= 1
                    if online._synced or checks_left <= 0:
                        diagnostic = None
                if desk.name == "home":
                    desk.dirty = True
            was_busy = online.busy()
            last = now
            try:
                desk.step(delta)
                for source in inputs:
                    source.poll(desk, now)
                if desk.dirty:
                    desk.draw()
            except Exception as error:
                report(error)
                failed = desk.name
                desk.home()
                desk.toast("相机不可用，请检查排线" if failed in ("camera", "scan", "ocr")
                           else "应用运行异常，详情见 CanMV 终端")
                desk.draw()
            # Refresh idle frames for VS Code clients that connect after startup.
            if desk.since_draw == 0 or time.ticks_diff(now, shown) >= 900:
                Display.show_image(screen)
                shown = now
            time.sleep_ms(12)
    except KeyboardInterrupt:
        print("YZ stopped")
    finally:
        if desk:
            desk.close()
        for source in inputs:
            try:
                source.tp.deinit()
            except Exception:
                pass
        voice_input.terminate()
        Display.deinit()
        os.exitpoint(os.EXITPOINT_ENABLE_SLEEP)
        time.sleep_ms(100)
        MediaManager.deinit()
        gc.collect()
