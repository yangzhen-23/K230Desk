"""YZ launcher. The event loop owns the screen, timing and media resources."""
import gc
import os
import sys
import time

from desk_ui import UI, WHITE, BLACK, inside
from clocks import Clocks
from whale import Companion
from vision import Vision
import connectivity as online
from layout import DOCK, DOCK_X, GRID, FIRST

ROOT = "/sdcard/kdesk"
SECOND = ("classify", "detect", "face", "hands", "wifi", "app_counter")
GAMES = ("app_gomoku", "app_snake")
FULL = ("camera", "scan", "album", "ocr", "assistant") + SECOND[:4]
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


def weekday(year, month, day):
    # RTC and mktime use different weekday numbering on CanMV v1.8.
    offsets = (0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4)
    if month < 3:
        year -= 1
    return "日一二三四五六"[(year+year//4-year//100+year//400+offsets[month-1]+day) % 7]


class Home:
    interval = 1500

    def __init__(self, desk):
        self.desk = desk
        for entry in extensions():
            desk.apps[entry[0]] = entry
        self.items = [item[0] for item in APPS if item[0] not in DOCK]
        if "app_counter" in desk.apps:
            self.items.append("app_counter")
        self.items.extend(key for key in GAMES if key in desk.apps)
        self.items.extend(sorted(key for key in desk.apps
                                 if key.startswith("app_") and key not in GAMES and key != "app_counter"))
        self.count = (len(self.items)+5)//6
        desk.index = min(desk.index, self.count-1)
        self.origin = None
        self.fish = Companion(desk, ROOT)

    def dots(self):
        n = min(self.count, 9)
        start = max(0, min(self.count-n, self.desk.index-n//2))
        return [(start+i, 568+(2*i-n+1)*15) for i in range(n)]

    def draw(self, u):
        d = self.desk
        if d.paper is not None:
            u.img.draw_image(d.paper, 0, 0)
        else:
            u.rect(0, 0, 800, 480, (33, 63, 112))
            u.text(30, 43, "YZ", 26, WHITE)
            for x, name in zip(DOCK_X, DOCK):
                u.button(x-48, 348, 96, 95, d.apps[name][1], size=19)
        if d.index == 0 and d.grid is not None and tuple(self.items[:6]) == FIRST:
            u.img.draw_image(d.grid, 376, 78)
        elif (d.index == 1 and d.ai_grid is not None and tuple(self.items[6:12]) == SECOND
              and d.apps["app_counter"][1] == "计数器"):
            u.img.draw_image(d.ai_grid, 376, 78)
        elif d.index == 2 and d.games_grid is not None and tuple(self.items[12:]) == GAMES:
            u.img.draw_image(d.games_grid, 376, 78)
        else:
            for i, name in enumerate(self.items[d.index*6:d.index*6+6]):
                entry = d.apps[name]
                x, y = GRID[i]
                u.rect(x-29, y-27, 58, 58, (37, 43, 76), 16)
                u.rect(x-29, y-29, 58, 58, entry[5], 16)
                if name == "wifi":
                    for k in range(4):
                        h = 9+6*k
                        u.rect(x-16+k*9, y+14-h, 6, h, WHITE, 2)
                elif name == "app_counter":
                    u.text(x, y, "+1", 26, WHITE, "center")
                else:
                    u.text(x, y, entry[4], 25, WHITE, "center")
                u.text(x, y+44, entry[1], 17, WHITE, "center")
        if self.count > 1:
            for page, x in self.dots():
                active = page == d.index
                u.circle(x, 295, 5 if active else 4, WHITE if active else (147, 161, 196))
        year, month, day, hour, minute = time.localtime()[:5]
        if year < 2024:
            elapsed = d.uptime // 60000
            now = "%02d:%02d" % (elapsed//60, elapsed%60)
            date = "运行时长   点此校时"
        else:
            now = "%02d:%02d" % (hour, minute)
            date = "%d月%d日   星期%s" % (month, day, weekday(year, month, day))
        u.text(33, 135, now, 100, WHITE)
        u.text(43, 208, date, 25, WHITE)
        indicator = (79, 251, 172) if online.ifconnected() else (194, 207, 234)
        if online.busy():
            indicator = (255, 202, 100)
        u.circle(697, 38, 5, indicator)
        u.text(712, 38, "Wi-Fi", 21, WHITE)
        if d.clock.counting:
            from clocks import as_time
            u.button(40, 255, 210, 52, "倒计时  "+as_time(d.clock.left+999), BLACK, WHITE, 20)

        self.fish.draw(u)
        self.interval = self.fish.interval

    def tap(self, x, y):
        if self.fish.tap(x,y):
            return
        if y < 66:
            if x >= 651:
                self.desk.open("wifi")
            elif x < 105:
                self.desk.open("settings")
        elif x < 340 and y < 238:
            self.desk.open("date")
        elif 335 <= y < 465 and 192 <= x < 608:
            self.desk.open(DOCK[(x-192)//104])
        elif self.desk.clock.counting and inside(x, y, 40, 255, 210, 52):
            self.desk.clock.tab = 1
            self.desk.open("clock")
        elif 366 <= x <= 770 and 68 <= y <= 315:
            # Do not launch an app on finger-down: this may be a swipe.
            self.origin = self.last = (x, y)

    def move(self, x, y):
        self.fish.move(x,y)
        if self.origin:
            self.last = x, y

    def release(self):
        self.fish.release()
        if not self.origin:
            return
        x, y = self.origin
        self.origin = None
        dx, dy = self.last[0]-x, self.last[1]-y
        if abs(dx) >= 44 and abs(dx) > abs(dy):
            goal = self.desk.index + (1 if dx < 0 else -1)
            self.desk.index = max(0, min(goal, self.count-1))
        elif max(abs(dx), abs(dy)) <= 15:
            if y >= 279:
                for page, cx in self.dots():
                    if abs(x-cx) < 15:
                        self.desk.index = page
                        return
            else:
                for i, (cx, cy) in enumerate(GRID):
                    if abs(x-cx) <= 57 and cy-39 <= y <= cy+56:
                        pos = self.desk.index*6+i
                        if pos < len(self.items):
                            self.desk.open(self.items[pos])
                        return


class Desk:
    def __init__(self, screen):
        self.ui = UI(screen)
        self.vision = Vision(800, 480)
        self.apps = {a[0]: a for a in APPS + (DATE, ASSISTANT)}
        self.root = ROOT
        self.clock = Clocks()
        self.uptime = 0
        self.draft = ""
        self.message = ""
        self.msg_time = 0
        self.name = "home"
        self.index = 0
        self.grid = self.ai_grid = self.games_grid = None
        self.page = Home(self)
        self.dirty = True
        self.since_draw = 0
        self.paper = None
        try:
            with open(ROOT+"/theme.txt", "r") as f:
                self.ui.theme(f.read(8).strip() == "night")
        except OSError:
            pass
        self.load_paper()

    def load_paper(self):
        import image
        self.grid = self.ai_grid = self.games_grid = None
        self.paper = None
        gc.collect()
        try:
            path = ROOT + ("/night" if self.ui.dark else "/dawn")
            self.paper = image.Image(path+".jpg").to_rgb565()
            self.grid = image.Image(path+"_grid.jpg").to_rgb565()
            self.ai_grid = image.Image(path+"_ai.jpg").to_rgb565()
            self.games_grid = image.Image(path+"_games.jpg").to_rgb565()
        except Exception as error:
            report(error)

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
                self.dirty = True
            return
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
            self.dirty = True
        if self.msg_time:
            self.msg_time = max(self.msg_time-delta, 0)
            if not self.msg_time:
                self.message = ""
                self.dirty = True
        if self.name == "home" and not self.clock.alert:
            self.page.fish.tick()
        interval = getattr(self.page, "interval", 0)
        if interval and self.since_draw >= interval and not self.clock.alert:
            self.dirty = True

    def draw(self):
        u = self.ui
        full = self.name in FULL
        if not full and self.name != "home":
            u.header(self.apps[self.name][1])
        self.page.draw(u)
        if self.name != "home":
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
            os.remove(ROOT + "/oceancheck.start")
        except OSError:
            pass
        else:
            try:
                import ocean_test
                ocean_test.run(desk)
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
