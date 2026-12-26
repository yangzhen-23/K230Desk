"""01Studio K230 手掌检测与 21 点手势判定。坐标相对于 800 × 480 原图。"""

import gc
import math

_DIR = "/sdcard/examples/kmodel/"
_FRAME = [800, 480]
_ANCHORS = [26, 27, 53, 52, 75, 71, 80, 99, 106, 82, 99, 134, 140, 113, 161, 172, 245, 276]

# 从拇指到小指，1 表示伸直，0 表示弯曲。按 01Studio 关键点分类例程的角度区间判定。
_GESTURES = {
    "00000": "握拳", "11111": "张掌", "11000": "手枪",
    "11001": "我爱你", "01000": "数字一", "10001": "数字六",
    "01110": "数字三", "10000": "点赞", "01100": "胜利",
}


def _gesture(points):
    state = ""
    wrist = points[0]
    for joint in (2, 6, 10, 14, 18):
        middle, end, tip = points[joint:joint + 3]
        ax, ay = middle[0] - wrist[0], middle[1] - wrist[1]
        bx, by = tip[0] - end[0], tip[1] - end[1]
        norm = math.sqrt((ax * ax + ay * ay) * (bx * bx + by * by))
        if not norm:
            return "未识别"
        cosine = (ax * bx + ay * by) / norm
        angle = math.acos(max(-1.0, min(1.0, cosine))) * 180 / math.pi
        bent = 53 if joint == 2 else 65
        state += "1" if angle < 49 else ("0" if angle > bent else "?")
    return _GESTURES.get(state, "未识别")


def _crop(x, y, width, height):
    # 以检测框中心为原点向外扩展 26%，再与画幅求交。
    radius = 0.63 * max(width, height)
    cx, cy = x + width / 2, y + height / 2
    left, top = max(0, int(cx - radius)), max(0, int(cy - radius))
    right = min(_FRAME[0] - 1, int(cx + radius))
    bottom = min(_FRAME[1] - 1, int(cy + radius))
    return left, top, right - left + 1, bottom - top + 1


def _distinct(boxes):
    # 检测器有时同时圈出手掌和整只手，普通 IoU 会漏掉这种嵌套框。
    # 优先用覆盖指尖和手腕的完整框，保留相邻但中心不同的手。
    kept = []
    boxes.sort(key=lambda b: b[2]*b[3], reverse=True)
    for box in boxes:
        x, y, w, h, score = box
        for left, top, width, height, _ in kept:
            if abs(2*x+w-2*left-width) > 0.45*width or abs(2*y+h-2*top-height) > 0.45*height:
                continue
            dx = max(0, min(x+w, left+width)-max(x, left))
            dy = max(0, min(y+h, top+height)-max(y, top))
            if dx*dy >= 0.82*w*h and w*h >= 0.25*width*height:
                break
        else:
            kept.append(box)
    kept.sort(key=lambda b: b[4], reverse=True)
    return kept


class HandEngine:
    def __init__(self):
        from libs.PlatTasks import DetectionApp
        from libs.AIBase import AIBase
        from libs.AI2D import Ai2d
        import nncase_runtime as nn
        import ulab.numpy as np

        self.detector = self.keypoints = None
        try:
            # 实板 PlatTasks 已包含居中补边、双线性缩放及 anchorbasedet_post_process。
            self.detector = DetectionApp("image", _DIR + "hand_det.kmodel", ["hand"],
                                         [512, 512], _ANCHORS, "AnchorBaseDet",
                                         0.2, 0.5, _FRAME, _FRAME)
            self.detector.config_preprocess()
            self.keypoints = AIBase(_DIR + "handkp_det.kmodel", [256, 256], _FRAME)
            ai = Ai2d()
            self.keypoints.ai2d = ai
            fmt = nn.ai2d_format.NCHW_FMT
            ai.set_ai2d_dtype(fmt, fmt, np.uint8, np.uint8)
            ai.resize(nn.interp_method.tf_bilinear, nn.interp_mode.half_pixel)
        except BaseException:
            self.close()
            raise

    def _landmarks(self, chw, crop):
        x, y, width, height = crop
        ai = self.keypoints.ai2d
        ai.crop(x, y, width, height)
        ai.build([1, 3, 480, 800], [1, 3, 256, 256])
        result = self.keypoints.inference([ai.run(chw)])[0].reshape(42)
        points = []
        for i in range(0, 42, 2):
            # 靠近屏幕边缘时裁剪框不一定是正方形，x 和 y 分别还原。
            px = int(x + float(result[i]) * width)
            py = int(y + float(result[i + 1]) * height)
            points.append((max(0, min(799, px)), max(0, min(479, py))))
        return points

    def predict(self, chw):
        if self.detector is None:
            raise RuntimeError("Hand engine is closed")
        if tuple(chw.shape) != (3, 480, 800):
            raise ValueError("Expected RGB CHW 3x480x800")
        hands = []
        try:
            result = self.detector.run(chw)
            boxes = []
            for i in range(len(result["boxes"])):
                box = result["boxes"][i]
                x, y = max(0, int(box[0])), max(0, int(box[1]))
                right, bottom = min(800, int(box[2])), min(480, int(box[3]))
                w, h = right - x, bottom - y
                # 过滤过小或侧边仅露出一部分的手掌。
                if w <= 0 or h < 48 or (w < 200 and (x < 24 or right > 776)):
                    continue
                score = max(0.0, min(1.0, float(result["scores"][i])))
                boxes.append((x, y, w, h, score))
            for x, y, w, h, score in _distinct(boxes):
                points = self._landmarks(chw, _crop(x, y, w, h))
                hands.append((x, y, w, h, _gesture(points), score, points))
            return hands
        finally:
            # AIBase.run 以及 Ai2d.run 会保留输入引用。相机下一帧到来前解除引用。
            for model in (self.detector, self.keypoints):
                model.cur_img = None
                model.ai2d.ai2d_input_tensor = None
                model.results.clear()
            gc.collect()

    def close(self):
        detector, keypoints = self.detector, self.keypoints
        self.detector = self.keypoints = None
        try:
            if keypoints is not None:
                keypoints.deinit()
        finally:
            if detector is not None:
                detector.deinit()
            gc.collect()
