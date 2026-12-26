"""离线物体检测、分类。输入为同一帧 RGB888 的 3×高×宽数组。"""

import gc


_KMODEL = "/sdcard/examples/kmodel/"
_COCO = (
    "人", "自行车", "汽车", "摩托车", "飞机", "公交车", "火车", "卡车", "船", "红绿灯",
    "消防栓", "停车标志", "停车计时器", "长椅", "鸟", "猫", "狗", "马", "羊", "牛",
    "大象", "熊", "斑马", "长颈鹿", "背包", "雨伞", "手提包", "领带", "行李箱", "飞盘",
    "双板滑雪板", "单板滑雪板", "球", "风筝", "棒球棒", "棒球手套", "滑板", "冲浪板", "网球拍", "瓶子",
    "高脚杯", "杯子", "叉子", "刀", "勺子", "碗", "香蕉", "苹果", "三明治", "橙子",
    "西兰花", "胡萝卜", "热狗", "披萨", "甜甜圈", "蛋糕", "椅子", "沙发", "盆栽", "床",
    "餐桌", "马桶", "电视", "笔记本电脑", "鼠标", "遥控器", "键盘", "手机", "微波炉", "烤箱",
    "烤面包机", "水槽", "冰箱", "书", "时钟", "花瓶", "剪刀", "玩具熊", "吹风机", "牙刷"
)


class _Engine:
    def __init__(self):
        self.model = None
        self.size = None
        self.closed = False

    def _ready(self, chw):
        if self.closed:
            raise RuntimeError("Engine is closed")
        if len(chw.shape) != 3 or chw.shape[0] != 3:
            raise ValueError("RGB CHW input required")
        size = [chw.shape[2], chw.shape[1]]
        if self.model is None or self.size != size:
            self._unload()
            self.size = size
            self.model = self._create(size)
            try:
                self.model.config_preprocess()
            except BaseException:
                self.close()
                raise
        return self.model

    def _release_frame(self):
        # AIBase.run 及 Ai2d 持有输入、输出引用，下一帧之前释放。
        self.model.cur_img = None
        self.model.results.clear()
        self.model.ai2d.ai2d_input_tensor = None
        gc.collect()

    def _unload(self):
        model, self.model = self.model, None
        if model is not None:
            model.deinit()
            del model
            gc.collect()

    def close(self):
        self.closed = True
        self._unload()


class ObjectEngine(_Engine):
    def _create(self, size):
        from libs.YOLO import YOLOv8
        return YOLOv8(task_type="detect", mode="image",
                      kmodel_path=_KMODEL + "yolov8n_320.kmodel",
                      labels=_COCO, rgb888p_size=size, model_input_size=[320, 320],
                      conf_thresh=0.35, nms_thresh=0.45, max_boxes_num=30)

    def predict(self, chw):
        model = self._ready(chw)
        try:
            result = model.run(chw)
            if not result:
                return []
            # 板载 libs.YOLO 在 image 模式已将检测框映射回原始像素坐标。
            boxes, indices, scores = result
            width, height = self.size
            found = []
            for box, idx, score in zip(boxes, indices, scores):
                x, y, w, h = box
                x0, y0 = max(0, int(x)), max(0, int(y))
                x1, y1 = min(width, int(x+w)), min(height, int(y+h))
                if x1 > x0 and y1 > y0 and 0 <= idx < len(_COCO):
                    confidence = max(0.0, min(1.0, float(score)))
                    found.append((x0, y0, x1-x0, y1-y0, _COCO[int(idx)], confidence))
            found.sort(key=lambda item: item[5], reverse=True)
            return found
        finally:
            self._release_frame()


class _FruitEngine(_Engine):
    labels = ("苹果", "香蕉", "橙子")

    def _create(self, size):
        from libs.YOLO import YOLOv8
        return YOLOv8(task_type="classify", mode="image",
                      kmodel_path=_KMODEL + "fruit_cls_yolov8n_224.kmodel",
                      labels=self.labels, rgb888p_size=size, model_input_size=[224, 224])

    def predict(self, chw):
        model = self._ready(chw)
        try:
            # 板载 YOLOv8.postprocess 只返回第一名。直接读取已归一化的三类输出。
            scores = model.inference(model.preprocess(chw))[0][0]
            if len(scores) != len(self.labels):
                raise ValueError("Unexpected fruit model output")
            ranked = [(self.labels[i], max(0.0, min(1.0, float(scores[i]))))
                      for i in range(len(self.labels))]
            ranked.sort(key=lambda item: item[1], reverse=True)
            return ranked
        finally:
            self._release_frame()


class ClassEngine:
    """通用模式按检测置信度列出画面中的不同物品，水果模式使用专用三分类器。"""

    def __init__(self, mode="objects"):
        if mode not in ("objects", "fruit"):
            raise ValueError("Expected objects or fruit")
        self.fruit = mode == "fruit"
        self.engine = _FruitEngine() if self.fruit else ObjectEngine()

    def predict(self, chw):
        if self.fruit:
            return self.engine.predict(chw)
        # 这里的分数属于各自的检测框，不是对互斥类别求和为 1 的概率。
        result = []
        labels = set()
        for x, y, w, h, label, score in self.engine.predict(chw):
            if label not in labels:
                labels.add(label)
                result.append((label, score))
                if len(result) == 3:
                    break
        return result

    def close(self):
        self.engine.close()
