"""Check gesture routing and consent without any camera, model or SD card."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
import ai_view
import desktop


class AITests(unittest.TestCase):
    def setUp(self):
        with patch.object(desktop.Desk, 'load_paper'):
            self.desk = desktop.Desk(Mock())
        self.desk.vision = Mock(running=False)
        self.desk.index = 1
        self.desk.home()

    def test_pages_and_lazy_launch(self):
        for (x, y), name in zip(desktop.GRID, desktop.SECOND[:4]):
            self.desk.touch("tap", x, y)
            self.desk.touch("release", x, y)
            self.assertEqual(self.desk.name, name)
            self.desk.draw()
            self.assertIsNone(self.desk.page.engine)
            self.desk.touch("tap", 48, 35)
            self.assertEqual(self.desk.index, 1)
        self.desk.vision.start.assert_not_called()

    def test_members(self):
        p = ai_view.FaceApp(self.desk)
        p.engine = Mock()
        p.engine.members.return_value = ["成员 %02d" % n for n in range(1, 7)]
        p.engine.register.return_value = "已登记成员 07"
        p.engine.forget.return_value = "已删除成员 05"
        p.frame = Mock()
        guest = (51, 51, 70, 70, "访客", 0)
        for faces in ([], [guest, guest], [(51, 51, 70, 70, "成员 01", 0.95)]):
            p.results = faces
            p.tap(700, 430)
            self.assertFalse(p.panel)
        p.results = [guest]
        p.tap(700, 430)
        p.dialog(self.desk.ui)
        p.tap(220, 410)
        p.engine.register.assert_not_called()
        p.tap(700, 430)
        p.tap(525, 401)
        p.engine.register.assert_called_once_with()
        p.tap(110, 431)
        p.tap(550, 385)
        p.dialog(self.desk.ui)
        p.tap(550, 142)
        p.dialog(self.desk.ui)
        p.tap(220, 410)
        p.engine.forget.assert_not_called()
        p.tap(550, 142)
        p.tap(520, 411)
        p.engine.forget.assert_called_once_with("成员 05")
        self.assertFalse(p.panel)
        self.assertGreater(p.interval, 0)

    def test_pause_switch_release(self):
        p = ai_view.ClassifyApp(self.desk)
        p.loading_shown = True
        p.engine = engine = Mock()
        p.frame = Mock()
        p.results = [("苹果", 0.85)]
        p.tap(716, 30)
        p.draw(self.desk.ui)
        self.assertEqual(p.interval, 0)
        engine.predict.assert_not_called()
        p.tap(167, 444)
        self.assertTrue(p.fruit)
        self.assertIsNone(p.frame)
        self.assertFalse(p.paused)
        self.assertGreater(p.interval, 0)
        p.close()
        engine.close.assert_called_once()

    def test_person_label_avoids_frisbee(self):
        person, disc = (345, 164, 120, 259), (343, 120, 40, 22)
        px, py = ai_view._label_pos(person, 86, [person, disc])
        self.assertTrue(px >= 383 or py >= 142 or px+86 <= 343 or py+30 <= 120)
        self.assertTrue(0 <= px <= 714 and 65 <= py <= 377)

    def test_retry_and_camera_release(self):
        p = ai_view.HandApp(self.desk)
        p.draw(self.desk.ui)
        p.create = Mock(side_effect=OSError("missing kmodel"))
        with patch("builtins.print"):
            p.draw(self.desk.ui)
        self.assertTrue(p.error)
        self.assertEqual(p.interval, 0)
        p.vision.stop.assert_called()
        p.tap(400, 338)
        self.assertGreater(p.interval, 0)
        self.assertFalse(p.error)

    def test_extra_page(self):
        extra = [("app_%d" % i, "测试", "", "", "", None) for i in range(8)]
        extra.append(("app_counter", "计数器", "app_counter", "App", "计", None))
        with patch.object(desktop, "extensions", return_value=extra):
            self.desk.home()
            self.desk.draw()
            self.assertEqual(self.desk.page.count, 4)
            self.assertEqual(tuple(self.desk.page.items[6:12]), desktop.SECOND)
            self.desk.touch("tap", 660, 105)
            self.desk.touch("move", 450, 110)
            self.desk.touch("release", 0, 0)
            self.assertEqual(self.desk.index, 2)
            self.desk.draw()
