"""只用合成向量和临时目录，测试过程中不会采集或登记真人。"""

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
import ai_faces as faces

try:
    import numpy as np
except ImportError:
    np = None


class AlignmentTests(unittest.TestCase):
    def test_alignment_corrects_rotation_scale_and_translation(self):
        points = []
        for x, y in faces._TARGET:
            points.extend((420 - 2 * y, 30 + 2 * x))
        a, b, c, d, e, f = faces._alignment(points)
        for i, (target_x, target_y) in enumerate(faces._TARGET):
            x, y = points[2 * i:2 * i + 2]
            self.assertAlmostEqual(a * x + b * y + c, target_x)
            self.assertAlmostEqual(d * x + e * y + f, target_y)
        self.assertIsNone(faces._alignment([12.0] * 10))


@unittest.skipIf(np is None, "PC 模拟向量计算需要 NumPy")
class FaceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "kdesk_faces"
        ulab = types.ModuleType("ulab")
        ulab.numpy = types.SimpleNamespace(
            array=np.array, float=np.float32, frombuffer=np.frombuffer,
            linalg=np.linalg, dot=np.dot)
        self.models = Mock()
        for mock in (patch.dict(sys.modules, {"ulab": ulab, "ulab.numpy": ulab.numpy}),
                     patch.object(faces, "_DIRECTORY", str(self.directory)),
                     patch.object(faces, "_Models", return_value=self.models)):
            mock.start()
            self.addCleanup(mock.stop)
        self.engine = faces.FaceEngine()
        self.addCleanup(self.engine.close)
        self.a, self.b = np.eye(2, 512, dtype=np.float32)
        self.frame = Mock(shape=(3, 480, 800))

    def predict(self, *vectors):
        boxes = [[-5, 10, 105, 90], [635, 230, 170, 265]]
        self.models.detect.return_value = boxes[:len(vectors)], list(vectors)
        self.models.encode.side_effect = lambda _, vector: vector
        return self.engine.predict(self.frame)

    def test_only_explicit_single_enrollment_and_no_stale_candidate(self):
        self.assertEqual(self.predict(self.a), [(0, 10, 100, 90, "访客", 0.0)])
        self.assertFalse(self.directory.exists())
        self.predict(self.a, self.b)
        self.engine.register()
        self.predict(self.b)
        self.predict()
        self.engine.register()
        self.predict(np.zeros_like(self.a))
        self.engine.register()
        self.assertFalse(self.directory.exists())
        self.assertEqual(self.engine.members(), [])

    def test_match_reopen_and_delete(self):
        for vector in (self.a, self.a, self.b):
            self.predict(vector)
            self.engine.register()
        self.assertEqual(self.engine.members(), ["成员 01", "成员 02"])
        self.assertEqual(sorted(p.name for p in self.directory.iterdir()),
                         ["m01.bin", "m02.bin"])
        self.assertEqual((self.directory / "m01.bin").stat().st_size, 2048)
        self.engine.close()
        self.engine.close()
        self.models.close.assert_called_once()
        self.engine = faces.FaceEngine()
        self.addCleanup(self.engine.close)
        self.assertEqual(self.predict(self.b, self.a), [
            (0, 10, 100, 90, "成员 02", 1.0), (635, 230, 165, 250, "成员 01", 1.0)])
        self.assertEqual(self.predict(-self.a)[0][-2:], ("访客", 0.5))
        self.engine.forget("../m01.bin")
        self.assertEqual(len(self.engine.members()), 2)
        self.engine.forget("成员 01")
        self.assertFalse((self.directory / "m01.bin").exists())
        self.assertEqual(self.engine.members(), ["成员 02"])
        self.assertEqual(self.predict(self.a)[0][-2:], ("访客", 0.5))

    def test_damaged_entry_not_overwritten(self):
        self.directory.mkdir()
        (self.directory / "m01.bin").write_bytes(b"short")
        self.predict(self.a)
        self.engine.register()
        self.assertEqual(self.engine.members(), ["成员 02"])
        self.assertEqual((self.directory / "m01.bin").read_bytes(), b"short")

    def test_failure_clears_candidate(self):
        self.predict(self.a)
        self.models.detect.side_effect = RuntimeError("camera stopped")
        with self.assertRaises(RuntimeError):
            self.engine.predict(self.frame)
        self.assertEqual(self.models.release_frame.call_count, 2)
        self.engine.register()
        self.assertEqual(self.engine.members(), [])


if __name__ == "__main__":
    unittest.main()
