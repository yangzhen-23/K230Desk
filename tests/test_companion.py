"""Check the boundaries between gestures, the full-screen scene and billed actions."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "board"),str(ROOT / "board/apps")]
import desktop
import ocean_chat
import whale


class CompanionTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(desktop,"ROOT",str(ROOT/"board")))
        self.enterContext(patch.object(desktop.Desk,"load_paper"))
        self.enterContext(patch.object(ocean_chat,"Sea"))
        self.d = desktop.Desk(Mock())
        self.d.step(700)
        self.d.draw()

    def tap(self,x=90,y=405):
        self.d.touch("tap",x,y)
        self.d.touch("release",0,0)

    def test_single_taps_and_drag_do_not_open_chat(self):
        with patch("deepseek._post") as post:
            self.d.touch("tap",90,406)
            self.d.touch("move",180,402)
            self.d.touch("release",0,0)
            self.assertIsNone(self.d.page.fish.pending)
            for spin in (False,True):
                self.tap()
                self.d.step(445)
                self.d.step(990)
                self.d.draw()
                self.assertEqual(self.d.name,"home")
                self.assertTrue(self.d.page.fish.top<=240)
                self.assertEqual(self.d.page.fish.spin, spin)
                self.d.step(2000)
                self.d.draw()
                self.assertGreater(self.d.page.fish.top,330)
            post.assert_not_called()

    def open_chat(self):
        self.d.index = 2
        self.tap()
        self.d.step(205)
        self.tap()
        self.d.step(1400)
        self.d.draw()
        self.assertTrue(self.d.page.fish.walking)
        self.assertEqual(self.d.name,"home")
        self.d.step(1000)
        self.assertEqual(self.d.name,"assistant")
        self.d.page.entered=self.d.uptime
        self.d.step(600)
        self.d.draw()

    def test_double_tap_walks_then_hides_desktop_and_restores_page(self):
        with patch("deepseek._post") as post:
            self.open_chat()
            self.assertIn("assistant",desktop.FULL)
            self.assertNotIn("assistant",self.d.page.history)
            theme = self.d.page.dark
            self.tap(724,41)
            self.assertNotEqual(theme,self.d.page.dark)
            self.tap(62,37)
            self.assertEqual((self.d.name,self.d.index),("home",2))
            post.assert_not_called()

    def test_recording_only_fills_question_and_double_send_is_ignored(self):
        self.open_chat()
        chat = self.d.page
        with patch("deepseek.check_ready"), patch("_thread.start_new_thread") as thread:
            with patch.object(ocean_chat,"Recorder") as recorder:
                rec = recorder.return_value
                rec.active = rec.recording = True
                rec.status = "正在录音"
                self.tap(146,422)
                self.tap(594,422)
                rec.stop.assert_called_once()
                rec.poll.return_value = "大海为什么是蓝色的？"
                self.d.draw()
                rec.active = False
            thread.assert_not_called()
            self.assertEqual(chat.question,"大海为什么是蓝色的？")
            self.tap(610,400)
            self.tap(610,400)
            thread.assert_called_once()
            target,args=thread.call_args.args
            with patch("deepseek.ask",side_effect=lambda q,h,out:out.append(("海水"*90,""))):
                target(*args)
            self.d.draw()
            self.assertEqual(len(chat.history),1)
            self.assertEqual(chat.question,"")
            self.tap(730,116)
            self.assertEqual(chat.page,1)
            self.tap(42,115)
            self.assertEqual(chat.page,0)
            self.tap(50,38)
            rec.close.assert_called_once()
            self.assertFalse(chat.history)

    def test_all_48_frames_and_clipped_rows_write_only_inside_screen(self):
        from PIL import Image
        sprites = whale.Sprites(str(ROOT/"board"))

        def load(path):
            return SimpleNamespace(to_rgb565=lambda: Image.open(path).convert("RGB"))

        def draw(sheet,x,y,roi):
            a,b,w,h = roi
            self.assertTrue(0 <= a < a+w <= sheet.width)
            self.assertTrue(0 <= b < b+h <= sheet.height)
            self.assertTrue(0 <= x < x+w <= 192)
            self.assertTrue(240 <= y < y+h <= 480)
            counts.append(w)

        screen = SimpleNamespace(img=SimpleNamespace(draw_image=draw))
        with patch.dict(sys.modules,image=SimpleNamespace(Image=load)):
            for i in range(48):
                counts = []
                sprites.draw(screen,i,96,340 if i<10 else 240)
                self.assertGreater(sum(counts),6000)
                self.assertLessEqual(len(sprites.sheets),2)
