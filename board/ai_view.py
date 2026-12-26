"""YZ 视觉应用。共享桌面相机和显示屏，一次只运行一个功能。"""
import gc
import sys

from desk_ui import WHITE, BLACK, inside, text_width

BLUE = (0, 112, 246)
MINT = (66, 248, 192)
RED = (218, 53, 63)
PALETTE = (MINT, (255, 206, 67), (95, 212, 255), (255, 122, 139), (184, 155, 255))


def _percent(value):
    return "%d%%" % int(100 * value + 0.5)


def _skeleton(u, points):
    if len(points) != 21:
        return
    for finger, color in enumerate(PALETTE):
        x, y = points[0]
        for index in range(4):
            px, py = points[1 + 4 * finger + index]
            u.img.draw_line(x, y, px, py, color=color, thickness=3)
            u.circle(px, py, 4, color)
            x, y = px, py
    u.circle(points[0][0], points[0][1], 5, WHITE)


def _label_pos(box, width, obstacles):
    x, y, w, h = box[:4]
    left = min(x, 797-width)
    above = max(68, min(y-32, 376))
    choices = ((left, above), (x+w+4, above), (x-width-4, above),
               (left, y+h+3), (left, y+3), (left, above-34))
    best, least = choices[0], 1 << 30
    for px, py in choices:
        if px < 2 or px+width > 798 or py < 65 or py > 377:
            continue
        overlap = 0
        for ox, oy, ow, oh in obstacles:
            dx = min(px+width, ox+ow) - max(px, ox)
            dy = min(py+30, oy+oh) - max(py, oy)
            if dx > 0 and dy > 0:
                overlap += dx*dy
        if not overlap:
            return px, py
        if overlap < least:
            best, least = (px, py), overlap
    return best


def _tag(u, box, color, face, obstacles):
    x, y, w, h, name, score = box[:6]
    if face:
        if name != "访客":
            name += "  相似度 " + _percent(score)
    else:
        name += "  " + _percent(score)
    width = text_width(name, 17) + 22
    left, top = _label_pos(box, width, obstacles)
    obstacles.append((left, top, width, 30))
    u.rect(left, top, width, 30, color, 9)
    u.text(left + 9, top + 15, name, 17, BLACK)


class LiveApp:
    interval = 100
    hint = "正在准备镜头"

    def __init__(self, desk):
        self.desk = desk
        self.vision = desk.vision
        self.engine = self.frame = None
        self.results = []
        self.paused = self.loading_shown = False
        self.error = ""
        self.panel = ""
        self.fruit = False

    def _update(self):
        if self.engine is None:
            self.error = "无法加载模型，请检查存储卡中的 examples 目录"
            self.engine = self.create()
        self.error = "相机未就绪，请检查摄像头连接"
        if not self.vision.running:
            self.vision.start()
        self.frame = None
        self.frame = self.vision.frame()
        self.error = "推理失败，请检查模型和固件版本"
        from libs.Utils import hwc2chw
        rgb = self.frame.to_rgb888()
        chw = hwc2chw(rgb.to_numpy_ref())
        del rgb
        self.results = self.engine.predict(chw)
        del chw
        gc.collect()
        self.error = ""

    def _drop_model(self):
        self.frame = None
        self.results = []
        engine, self.engine = self.engine, None
        if engine is not None:
            engine.close()
        self.loading_shown = self.paused = False
        self.interval = 100

    def close(self):
        try:
            self._drop_model()
        finally:
            self.vision.stop()
            gc.collect()

    def _status(self, u):
        u.rect(0, 0, 800, 480, BLACK)
        u.text(400, 184, self.title, 32, WHITE, "center")
        u.text(400, 240, self.error or "正在准备本地模型和镜头", 21,
               (185, 205, 230), "center")
        if self.error:
            u.button(318, 305, 164, 56, "重试", BLUE, WHITE)
        else:
            for j in range(3):
                u.circle(380 + 20*j, 300, 5, PALETTE[j])

    def draw(self, u):
        if self.error or not self.loading_shown:
            self.loading_shown = True
            self._status(u)
            return
        if not self.paused and not self.panel:
            try:
                self._update()
            except Exception as error:
                getattr(sys, "print_exception", print)(error)
                self.close()
                if getattr(self.vision, "testing", False) is True:
                    raise
                self.interval = 0
                self._status(u)
                return
        u.img.draw_image(self.frame, 0, 0)
        self.overlay(u)
        if self.panel:
            self.dialog(u)
            return
        u.button(302, 10, 196, 50, self.title, BLACK, WHITE, 21)
        u.button(670, 10, 114, 50, "继续" if self.paused else "暂停",
                 BLUE if self.paused else BLACK, WHITE, 20)
        self.controls(u)

    def overlay(self, u):
        obstacles = [box[:4] for box in self.results]
        for index, box in enumerate(self.results):
            x, y, w, h = box[:4]
            u.img.draw_rectangle(x, y, w, h, color=PALETTE[index % len(PALETTE)], thickness=3)
            if len(box) == 7:
                _skeleton(u, box[6])
        for index, box in enumerate(self.results):
            _tag(u, box, PALETTE[index % len(PALETTE)], isinstance(self, FaceApp), obstacles)

    def controls(self, u):
        caption = ("已检测到 %d 个目标" % len(self.results)) if self.results else self.hint
        u.button(240, 412, 320, 52, caption, BLACK, WHITE, 19)

    def tap(self, x, y):
        if self.error:
            if inside(x, y, 318, 305, 164, 56):
                self.__init__(self.desk)
                self.interval = 100
            return
        if self.frame is None:
            return
        if self.panel:
            self.panel_tap(x, y)
        elif inside(x, y, 664, 6, 130, 62):
            self.paused = not self.paused
            self.interval = 0 if self.paused else 100
        elif 409 <= y <= 470:
            self.action(x)

    def action(self, x):
        pass


class ClassifyApp(LiveApp):
    title = "物体识别"

    def create(self):
        from ai_objects import ClassEngine
        return ClassEngine("fruit" if self.fruit else "objects")

    def overlay(self, u):
        if self.fruit:
            # 水果分类器使用画面中央的 480 x 480 区域。
            for x in (160, 639):
                for y in (4, 450):
                    u.rect(x, y, 3, 26, MINT)
        if self.results:
            h = 18 + 42 * len(self.results)
            u.rect(16, 396-h, 242, h, BLACK, 22)
            for i, (label, score) in enumerate(self.results):
                y = 426 - h + i * 42
                u.circle(38, y, 5, PALETTE[i])
                u.text(54, y, label, 20, WHITE)
                u.text(238, y, _percent(score), 20, PALETTE[i], "right")

    def controls(self, u):
        for i, caption in enumerate(("通用", "水果")):
            u.button(16 + i*111, 412, 104, 52, caption, BLUE if i == self.fruit else BLACK, WHITE, 20)
        hint = "仅限苹果、香蕉、橙子，请居中" if self.fruit else (
            "已按置信度排列" if self.results else "将物品放在镜头前")
        u.button(246, 412, 340, 52, hint, BLACK, WHITE, 19)
        u.button(612, 412, 172, 52, "物体检测", BLACK, MINT, 20)

    def action(self, x):
        if 612 <= x <= 784:
            self.desk.open("detect")
        elif 16 <= x <= 231 and self.fruit != (x >= 127):
            self.fruit = not self.fruit
            self._drop_model()


class DetectApp(LiveApp):
    title = "物体检测"
    hint = "将物品放在镜头前"

    def create(self):
        from ai_objects import ObjectEngine
        return ObjectEngine()

    def controls(self, u):
        super().controls(u)
        u.button(612, 412, 172, 52, "物体识别", BLACK, MINT, 20)

    def action(self, x):
        if 612 <= x <= 784:
            self.desk.open("classify")


class HandApp(LiveApp):
    title = "手部识别"
    hint = "请在镜头前完整露出手掌"

    def create(self):
        from ai_hands import HandEngine
        return HandEngine()

    def controls(self, u):
        hint = "  /  ".join(box[4] for box in self.results[:3]) if self.results else self.hint
        u.button(215, 412, 370, 52, hint, BLACK, WHITE, 20)


class FaceApp(LiveApp):
    title = "人脸识别"

    def create(self):
        from ai_faces import FaceEngine
        return FaceEngine()

    def controls(self, u):
        hint = "请正对镜头" if not self.results else "画面中有 %d 张人脸" % len(self.results)
        u.button(16, 412, 174, 52, "成员  %d" % len(self.engine.members()), BLACK, WHITE, 20)
        u.button(240, 412, 320, 52, hint, BLACK, WHITE, 19)
        u.button(610, 412, 174, 52, "登记人脸", BLUE, WHITE, 20)

    def action(self, x):
        if 16 <= x <= 190:
            self.page = 0
            self.panel = "members"
        elif 610 <= x <= 784:
            if len(self.results) != 1:
                self.desk.toast("请只让一人正对镜头")
            elif self.results[0][4] != "访客":
                self.desk.toast("已登记为" + self.results[0][4])
            else:
                self.panel = "enroll"
        if self.panel:
            self.interval = 0

    def dialog(self, u):
        if self.panel == "members":
            members = self.engine.members()
            u.rect(140, 55, 520, 370, BLACK, 32)
            u.text(177, 95, "本机成员", 25, WHITE)
            u.button(545, 71, 95, 48, "完成", BLUE, WHITE, 19)
            if not members:
                u.text(400, 218, "尚未登记人脸", 22, WHITE, "center")
            for i, name in enumerate(members[self.page*4:self.page*4+4]):
                u.text(182, 151 + i*54, name, 20, WHITE)
                u.button(515, 129 + i*54, 114, 44, "删除", RED, WHITE, 18)
            u.text(400, 382, "%d / %d" % (self.page + 1, max(1, (len(members)+3)//4)), 19, WHITE, "center")
            if self.page:
                u.button(170, 358, 120, 48, "上一页", BLUE, WHITE, 18)
            if (self.page+1)*4 < len(members):
                u.button(510, 358, 120, 48, "下一页", BLUE, WHITE, 18)
            return
        enroll = self.panel == "enroll"
        u.rect(114, 256, 572, 209, BLACK, 26)
        u.text(400, 296, "已获得本人同意？" if enroll else "删除" + self.selected + "？", 24, WHITE, "center")
        u.text(400, 339, "特征将明文保存在本机 SD 卡，不保存照片" if enroll else
               "删除人脸特征后，需要重新登记才能识别", 19, WHITE, "center")
        u.button(156, 382, 230, 56, "取消", (60, 64, 78), WHITE)
        u.button(414, 382, 230, 56, "确认登记" if enroll else "确认删除", BLUE if enroll else RED, WHITE)

    def panel_tap(self, x, y):
        if self.panel == "members":
            members = self.engine.members()
            if inside(x, y, 545, 71, 95, 48):
                self.panel = ""
            elif inside(x, y, 170, 358, 120, 48) and self.page:
                self.page -= 1
            elif inside(x, y, 510, 358, 120, 48) and (self.page+1)*4 < len(members):
                self.page += 1
            else:
                for i, name in enumerate(members[self.page*4:self.page*4+4]):
                    if inside(x, y, 515, 129+i*54, 114, 44):
                        self.selected = name
                        self.panel = "delete"
                        return
        elif inside(x, y, 156, 382, 230, 56):
            self.panel = "members" if self.panel == "delete" else ""
        elif inside(x, y, 414, 382, 230, 56):
            message = self.engine.register() if self.panel == "enroll" else self.engine.forget(self.selected)
            self.desk.toast(message)
            self.panel = ""
            self.paused = False
        if not self.panel:
            self.interval = 0 if self.paused else 100
