"""在电脑上用模拟相机和临时目录测试，不访问串口或实际相册。"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
from vision import Vision


class VisionTests(unittest.TestCase):
    def test_reopen(self):
        for width in (800, 640):
            sensor = Mock()
            sensor.RGB565 = 565
            first, second = Mock(), Mock()
            sensor.side_effect = [first, second]
            with patch.dict(sys.modules, {"media.sensor": Mock(Sensor=sensor)}):
                vision = Vision(width, 480)
                vision.prepare()
                sensor.assert_called_once_with(**({"width": 1280, "height": 960}
                                                  if width == 640 else {}))
                self.assertEqual(first.method_calls, [
                    call.reset(), call.set_framesize(width=width, height=480),
                    call.set_pixformat(565)])
                vision.start()
                vision.start()
                first.run.assert_called_once()
                self.assertIs(vision.frame(), first.snapshot.return_value)
                vision.stop()
                vision.stop()
                first.stop.assert_called_once()
                with self.assertRaises(RuntimeError):
                    vision.frame()
                vision.start()
                self.assertIs(vision.frame(), second.snapshot.return_value)
                vision.stop()

    def test_start_failure_releases_device(self):
        sensor = Mock()
        sensor.return_value.run.side_effect = RuntimeError("no camera")
        with patch.dict(sys.modules, {"media.sensor": Mock(Sensor=sensor)}):
            vision = Vision(800, 480)
            with self.assertRaisesRegex(RuntimeError, "no camera"):
                vision.start()
            sensor.return_value.stop.assert_called_once()
            self.assertIsNone(vision.sensor)
            self.assertFalse(vision.running)

    def test_scan(self):
        vision = Vision(800, 480)
        frame = Mock()
        frame.find_qrcodes.return_value = []
        self.assertIsNone(vision.scan(frame))
        code = Mock()
        code.payload.return_value = "离线".encode("utf-8")
        code.rect.return_value = [20, 50, 100, 100]
        frame.find_qrcodes.return_value = [code, Mock()]
        self.assertEqual(vision.scan(frame), ("离线", (20, 50, 100, 100)))

    def test_gallery(self):
        vision = Vision(800, 480)
        frame = Mock()
        frame.save.side_effect = lambda path, quality: Path(path).write_bytes(b"jpeg")
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "DCIM"
            vision.DIRECTORY = str(directory)
            self.assertEqual(vision.photos(), [])
            self.assertFalse(directory.exists())
            self.assertEqual(vision.save(frame), "IMG_0001.jpg")
            (directory / "img_9999.JPG").write_bytes(b"old")
            (directory / "KDT_10000.jpg").write_bytes(b"partial")
            (directory / "IMG_x.jpg").touch()
            self.assertEqual(vision.save(frame), "IMG_10001.jpg")
            self.assertEqual(vision.photos(), [
                "IMG_10001.jpg", "img_9999.JPG", "IMG_0001.jpg"])
            self.assertEqual((directory / "img_9999.JPG").read_bytes(), b"old")
            self.assertEqual((directory / "KDT_10000.jpg").read_bytes(), b"partial")
            self.assertEqual((directory / "IMG_10001.jpg").read_bytes(), b"jpeg")


if __name__ == "__main__":
    unittest.main()
