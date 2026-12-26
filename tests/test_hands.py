import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
from ai_hands import HandEngine, _gesture, _crop, _distinct


def pose(mask):
    points = [(0, 0)]
    for i, extended in enumerate(mask):
        axis = i + 1
        # 第一段从腕部指向指关节，末节同向或折返。
        points.extend([(axis, 5), (axis, 15), (axis, 20),
                       (axis, 30 if extended == "1" else 10)])
    return points


class HandTests(unittest.TestCase):
    def setUp(self):
        self.det = Mock()
        self.kp = Mock()
        self.frame = SimpleNamespace(shape=(3, 480, 800))
        self.hw = {
            "libs.PlatTasks": SimpleNamespace(DetectionApp=self.det),
            "libs.AIBase": SimpleNamespace(AIBase=self.kp),
            "libs.AI2D": SimpleNamespace(Ai2d=Mock()),
            "nncase_runtime": Mock(),
            "ulab": SimpleNamespace(numpy=Mock()),
            "ulab.numpy": Mock(),
        }
        self.hw["ulab"].numpy = self.hw["ulab.numpy"]
        modules = patch.dict(sys.modules, self.hw)
        modules.start()
        self.addCleanup(modules.stop)

    def test_gestures(self):
        for mask, label in (
            ("00000", "握拳"), ("11111", "张掌"), ("11000", "手枪"),
            ("11001", "我爱你"), ("01000", "数字一"), ("10001", "数字六"),
            ("01110", "数字三"), ("10000", "点赞"), ("01100", "胜利"),
            ("00001", "未识别"),
        ):
            self.assertEqual(_gesture(pose(mask)), label)
        self.assertEqual(_gesture([(0, 0)] * 21), "未识别")

    def test_nested_palm_on_frisbee_sample(self):
        full = (571, 279, 127, 143, .36)
        left = (348, 167, 82, 138, .82)
        partial = (597, 298, 84, 91, .71)
        self.assertEqual(_distinct([partial, full, left]), [left, full])
        nearby = (634, 250, 96, 140, .6)
        self.assertEqual(_distinct([nearby, full]), [nearby, full])

    def test_load_and_project_clipped_crop(self):
        hand = HandEngine()
        self.addCleanup(hand.close)
        self.assertEqual(self.det.call_args.args[3], [512, 512])
        self.assertEqual(self.det.call_args.args[5:8], ("AnchorBaseDet", .2, .5))
        self.kp.assert_called_once_with("/sdcard/examples/kmodel/handkp_det.kmodel",
                                       [256, 256], [800, 480])
        box = (300, 0, 500, 200)
        self.det.return_value.run.return_value = {
            "boxes": [box, (300, 140, 430, 161), (0, 20, 70, 150)],
            "scores": [.85, .97, .79],
        }
        output = Mock()
        output.reshape.return_value = [.5, .5, 3, -1] + [.5, .5] * 19
        self.kp.return_value.inference.return_value = [output]
        result = hand.predict(self.frame)
        self.assertEqual(len(result), 1)
        x, y, w, h, name, score, points = result[0]
        self.assertEqual((x, y, w, h, name, score), (300, 0, 200, 200, "未识别", .85))
        self.assertEqual(len(points), 21)
        self.assertEqual(_crop(x, y, w, h), (274, 0, 253, 227))
        self.assertEqual(points[:2], [(400, 113), (799, 0)])
        self.kp.return_value.ai2d.build.assert_called_once_with([1, 3, 480, 800],
                                                                [1, 3, 256, 256])
        self.assertIsNone(hand.detector.cur_img)
        self.assertIsNone(hand.keypoints.ai2d.ai2d_input_tensor)

    def test_no_hands_and_close(self):
        hand = HandEngine()
        self.det.return_value.run.return_value = {"boxes": [], "scores": []}
        self.assertEqual(hand.predict(self.frame), [])
        self.kp.return_value.inference.assert_not_called()
        with self.assertRaises(ValueError):
            hand.predict(SimpleNamespace(shape=(480, 800, 3)))
        hand.close()
        hand.close()
        self.kp.return_value.deinit.assert_called_once()
        self.det.return_value.deinit.assert_called_once()
        with self.assertRaises(RuntimeError):
            hand.predict(self.frame)

    def test_init_and_close_failure(self):
        self.kp.side_effect = OSError("model missing")
        with self.assertRaises(OSError):
            HandEngine()
        self.det.return_value.deinit.assert_called_once()
        self.kp.side_effect = None
        hand = HandEngine()
        hand.keypoints.deinit.side_effect = RuntimeError("deinit")
        with self.assertRaises(RuntimeError):
            hand.close()
        self.assertEqual(self.det.return_value.deinit.call_count, 2)


if __name__ == "__main__":
    unittest.main()
