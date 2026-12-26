"""K230 本地人脸检测、特征比对和手动登记。只在用户登记时写入特征。"""

import gc
import os


_DETECTOR = "/sdcard/examples/kmodel/face_detection_320.kmodel"
_ENCODER = "/sdcard/examples/kmodel/face_recognition_mobile.kmodel"
_PRIORS = "/sdcard/examples/utils/prior_data_320.bin"
_DIRECTORY = "/sdcard/kdesk_faces"
_SIZE = [800, 480]
_INPUT = [1, 3, 480, 800]
_DIM = 512
_THRESHOLD = 0.75
_GUEST = "访客"
_LIMIT = 100

# 112 × 112 模型的左眼、右眼、鼻尖和两侧嘴角位置。
_TARGET = ((38.2946, 51.6963), (73.5318, 51.5014), (56.0252, 71.7366),
           (41.5493, 92.3655), (70.7299, 92.2041))


def _alignment(points):
    """求五点到标准脸的最小二乘相似变换，保持方向，避免镜像。"""
    cx = sum(points[i] for i in range(0, 10, 2)) / 5
    cy = sum(points[i] for i in range(1, 10, 2)) / 5
    tx = sum(p[0] for p in _TARGET) / 5
    ty = sum(p[1] for p in _TARGET) / 5
    scale = dot = cross = 0.0
    for i, (u, v) in enumerate(_TARGET):
        x, y = points[i * 2] - cx, points[i * 2 + 1] - cy
        scale += x * x + y * y
        dot += x * (u - tx) + y * (v - ty)
        cross += x * (v - ty) - y * (u - tx)
    if not scale > 1e-6:
        return None
    a, b = dot / scale, cross / scale
    if not a * a + b * b > 1e-8:
        return None
    return [a, -b, tx - a * cx + b * cy, b, a, ty - b * cx - a * cy]


class _Models:
    """复用现有摄像头帧，不初始化任何显示、摄像头或媒体资源。"""

    def __init__(self, np):
        import aidemo
        import nncase_runtime as nn
        from libs.AIBase import AIBase
        from libs.AI2D import Ai2d
        from libs.Utils import letterbox_pad_param

        self.postprocess = aidemo.face_det_post_process
        self.interpolation = nn.interp_method.cv2_bilinear
        self.priors = np.fromfile(_PRIORS, dtype=np.float).reshape((4200, 4))
        self.detector = self.encoder = None
        try:
            self.detector = AIBase(_DETECTOR, [320, 320], _SIZE)
            self.encoder = AIBase(_ENCODER, [112, 112], _SIZE)
            for model in (self.detector, self.encoder):
                model.ai2d = Ai2d()
                fmt = nn.ai2d_format.NCHW_FMT
                model.ai2d.set_ai2d_dtype(fmt, fmt, np.uint8, np.uint8)
            top, bottom, left, right, _ = letterbox_pad_param(_SIZE, [320, 320])
            det = self.detector.ai2d
            det.pad([0, 0, 0, 0, top, bottom, left, right], 0, [104, 117, 123])
            det.resize(nn.interp_method.tf_bilinear, nn.interp_mode.half_pixel)
            det.build(_INPUT, [1, 3, 320, 320])
        except BaseException:
            self.close()
            raise

    def detect(self, chw):
        outputs = self.detector.inference(self.detector.preprocess(chw))
        result = self.postprocess(0.5, 0.2, 320, self.priors, _SIZE, outputs)
        return (result[0], result[1]) if len(result) else ([], [])

    def encode(self, chw, points):
        matrix = _alignment(points)
        if matrix is None:
            return None
        self.encoder.ai2d.affine(self.interpolation, 0, 0, 127, 1, matrix)
        self.encoder.ai2d.build(_INPUT, [1, 3, 112, 112])
        return self.encoder.inference(self.encoder.preprocess(chw))[0][0]

    def release_frame(self):
        # AIBase.inference 和 Ai2d.run 会在模型上留下本帧的引用。
        for model in (self.detector, self.encoder):
            model.results.clear()
            model.ai2d.ai2d_input_tensor = None
        gc.collect()

    def close(self):
        detector, encoder = self.detector, self.encoder
        self.detector = self.encoder = self.priors = None
        try:
            if encoder is not None:
                encoder.deinit()
        finally:
            if detector is not None:
                detector.deinit()


def _filename(number):
    return "m%02d.bin" % number


def _label(number):
    return "成员 %02d" % number


class FaceEngine:
    """相似度按官方例程换算为 (1 + 余弦值) / 2，不代表身份概率。"""

    def __init__(self):
        import ulab.numpy as np

        self.np = np
        self._bytes = _DIM * len(np.array([0.0], dtype=np.float).tobytes())
        self._pending = None
        self._members = {}
        self._load()
        self._models = _Models(np)

    def _normalized(self, vector):
        if vector is None or len(vector) != _DIM:
            return None
        norm = self.np.linalg.norm(vector)
        if not 1e-12 < norm < 1e15:
            return None
        return vector / norm

    def _load(self):
        try:
            names = os.listdir(_DIRECTORY)
        except OSError as error:
            if error.args and error.args[0] == 2:
                return
            raise
        for index in range(1, _LIMIT + 1):
            name = _filename(index)
            if name not in names:
                continue
            with open(_DIRECTORY + "/" + name, "rb") as file:
                data = file.read(self._bytes + 1)
            if len(data) == self._bytes:
                vector = self._normalized(self.np.frombuffer(data, dtype=self.np.float))
                if vector is not None:
                    self._members[index] = vector

    def _match(self, vector):
        label, score = _GUEST, 0.0
        for number, known in self._members.items():
            value = float(self.np.dot(vector, known)) * 0.5 + 0.5
            if value > score:
                label, score = _label(number), min(1.0, value)
        return (label if score >= _THRESHOLD else _GUEST), score

    def predict(self, chw):
        # 任意新帧（包括空帧、多人帧和失败帧）都让上帧的登记资格失效。
        self._pending = None
        if self._models is None:
            raise RuntimeError("Face engine is closed")
        if tuple(chw.shape) != (3, 480, 800):
            raise ValueError("Expected RGB CHW 3x480x800")
        try:
            return self._identify(chw)
        finally:
            self._models.release_frame()

    def _identify(self, chw):
        boxes, landmarks = self._models.detect(chw)
        faces = []
        single = len(boxes) == len(landmarks) == 1
        for i, box in enumerate(boxes):
            x, y, w, h = [int(round(value)) for value in box[:4]]
            right, bottom = min(x + w, _SIZE[0]), min(y + h, _SIZE[1])
            x, y = max(0, x), max(0, y)
            if right <= x or bottom <= y:
                continue
            label, score = _GUEST, 0.0
            if i < len(landmarks) and (single or self._members):
                feature = self._models.encode(chw, landmarks[i])
                vector = self._normalized(feature)
                if vector is not None:
                    label, score = self._match(vector)
                    if single:
                        # 保留独立的特征副本。下一次推理可能重用 KPU 输出缓冲。
                        self._pending = (label, feature.tobytes(), vector)
            faces.append((x, y, right - x, bottom - y, label, score))
        return faces

    def members(self):
        return [_label(number) for number in sorted(self._members)]

    def register(self):
        if self._pending is None:
            return "请让一人正对镜头"
        label, data, vector = self._pending
        self._pending = None
        if label != _GUEST:
            return "已登记为" + label
        if len(data) != self._bytes:
            return "特征格式不匹配"
        try:
            try:
                names = [name.lower() for name in os.listdir(_DIRECTORY)]
            except OSError as error:
                if not error.args or error.args[0] != 2:
                    raise
                os.mkdir(_DIRECTORY)
                names = []
            for number in range(1, _LIMIT + 1):
                name = _filename(number)
                if number not in self._members and name not in names:
                    break
            else:
                return "成员已满，请先删除"
            path = _DIRECTORY + "/" + name
            with open(path, "wb") as file:
                written = file.write(data)
            if written != len(data) or os.stat(path)[6] != len(data):
                os.remove(path)
                return "写入失败，请检查存储卡"
        except OSError:
            return "登记失败，请检查存储卡"
        self._members[number] = vector
        return "已登记" + _label(number)

    def forget(self, label):
        self._pending = None
        for number in self._members:
            if _label(number) == label:
                break
        else:
            return "未找到该成员"
        try:
            os.remove(_DIRECTORY + "/" + _filename(number))
        except OSError as error:
            if not error.args or error.args[0] != 2:
                return "删除失败，请检查存储卡"
        del self._members[number]
        return "已删除" + label

    def close(self):
        self._pending = None
        self._members.clear()
        models, self._models = self._models, None
        if models is not None:
            models.close()
            gc.collect()
