"""PC tests for model output decoding. KPU and camera are not required."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
from ai_objects import ClassEngine, ObjectEngine, _COCO


class ObjectTests(unittest.TestCase):
    def setUp(self):
        self.frame = SimpleNamespace(shape=(3, 480, 800))
        self.yolo = Mock()
        self.model = self.yolo.return_value
        modules = patch.dict(sys.modules, {"libs.YOLO": SimpleNamespace(YOLOv8=self.yolo)})
        modules.start()
        self.addCleanup(modules.stop)

    def test_detect_clip_order_and_label(self):
        engine = ObjectEngine()
        self.addCleanup(engine.close)
        self.assertEqual(len(_COCO), 80)
        self.model.run.return_value = (
            [(-8, 12, 55, 90), (756, 400, 55, 127), (800, 400, 11, 25)],
            [67, 41, 0], [.52, .92, .98])
        self.assertEqual(engine.predict(self.frame), [
            (756, 400, 44, 80, "杯子", .92), (0, 12, 47, 90, "手机", .52)])
        self.assertEqual(self.yolo.call_args.kwargs["model_input_size"], [320, 320])
        self.assertEqual(self.yolo.call_args.kwargs["rgb888p_size"], [800, 480])
        self.assertEqual(self.yolo.call_args.kwargs["task_type"], "detect")
        self.assertEqual(self.yolo.call_args.kwargs["mode"], "image")
        self.assertIsNone(self.model.cur_img)
        self.assertIsNone(self.model.ai2d.ai2d_input_tensor)
        self.model.results.clear.assert_called_once()

    def test_invalid_frame_empty_result_and_close(self):
        engine = ObjectEngine()
        with self.assertRaises(ValueError):
            engine.predict(SimpleNamespace(shape=(480, 800, 3)))
        self.yolo.assert_not_called()
        for empty in (None, [], [[], [], []]):
            self.model.run.return_value = empty
            self.assertEqual(engine.predict(self.frame), [])
        self.yolo.assert_called_once()
        engine.close()
        engine.close()
        self.model.deinit.assert_called_once()
        with self.assertRaises(RuntimeError):
            engine.predict(self.frame)

    def test_cleanup_on_error(self):
        engine = ObjectEngine()
        self.model.config_preprocess.side_effect = ValueError()
        with self.assertRaises(ValueError):
            engine.predict(self.frame)
        self.model.deinit.assert_called_once()
        engine = ObjectEngine()
        self.addCleanup(engine.close)
        self.model.config_preprocess.side_effect = None
        self.model.run.side_effect = RuntimeError()
        with self.assertRaises(RuntimeError):
            engine.predict(self.frame)
        self.model.results.clear.assert_called_once()

    def test_distinct_objects(self):
        engine = ClassEngine()
        self.addCleanup(engine.close)
        self.model.run.return_value = (
            [(10, 20, 50, 60)] * 5, [67, 0, 67, 41, 56], [.52, .7, .98, .69, .41])
        self.assertEqual(engine.predict(self.frame), [("手机", .98), ("人", .7), ("杯子", .69)])
        self.model.run.return_value = None
        self.assertEqual(engine.predict(self.frame), [])

    def test_fruit_scores(self):
        engine = ClassEngine("fruit")
        self.addCleanup(engine.close)
        self.model.inference.return_value = [[[.9, .02, .08]]]
        self.assertEqual(engine.predict(self.frame), [("苹果", .9), ("橙子", .08), ("香蕉", .02)])
        self.assertEqual(self.yolo.call_args.kwargs["task_type"], "classify")
        self.assertEqual(self.yolo.call_args.kwargs["model_input_size"], [224, 224])
        self.assertTrue(self.yolo.call_args.kwargs["kmodel_path"].endswith("fruit_cls_yolov8n_224.kmodel"))
        self.model.preprocess.assert_called_once_with(self.frame)
        self.model.inference.return_value = [[[.8, .2]]]
        with self.assertRaises(ValueError):
            engine.predict(self.frame)


if __name__ == "__main__":
    unittest.main()
