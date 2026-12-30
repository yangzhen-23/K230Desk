"""Exercise the pier, full speech lifecycle and all LCD sprite masks."""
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
from pet_frames import CLIPS, OFFSETS
from pier import TRICKS


class CompanionTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(desktop,"ROOT",str(ROOT/"board")))
        self.enterContext(patch.object(desktop.Desk,"load_paper"))
        self.d = desktop.Desk(Mock())
        self.d.step(700)
        self.d.draw()

    def tap(self,x=400,y=254):
        self.d.touch("tap",x,y)
        self.d.touch("release",0,0)

    def test_alarm_cancels_menu_selection_drag_and_game_move(self):
        def interrupt():
            self.d.clock.left = 1
            self.d.clock.counting = True
            self.d.step(10)
            self.d.touch("release",0,0)
            self.tap(400,280)
            self.assertFalse(self.d.clock.alert)

        self.tap(210,430)
        self.d.step(1100)
        self.d.touch("tap",442,145)
        interrupt()
        self.assertEqual(self.d.name,"home")
        self.assertEqual(self.d.page.drawer,"apps")
        self.tap(442,390)  # Below the three rows of everyday apps.
        self.assertIsNone(self.d.page.drawer)
        self.d.step(1100)
        self.d.touch("tap",400,250)
        self.d.touch("move",520,148)
        interrupt()
        self.assertIsNone(self.d.page.fish.press)
        self.assertEqual(self.d.page.fish.top,whale.FLOOR)
        self.d.open("app_gomoku")
        self.d.touch("tap",232,268)
        interrupt()
        self.assertFalse(self.d.page.moves)
        self.assertIsNone(self.d.page.target)
        self.tap(232,268)
        self.assertEqual(len(self.d.page.moves),1)

    def test_chinese_punctuation_stays_with_its_line(self):
        message = "每座灯塔都有自己的闪光节奏。船员对照航海图，就能认出是哪一座灯塔。你看，咱们这座每次连闪两下。"
        lines = ocean_chat.wrap(message)
        self.assertEqual("".join(lines), message)
        for line in lines:
            self.assertNotIn(line[0], "，。！？、”")
            self.assertLessEqual(ocean_chat.text_width(line,22)+len(line),524)

    def test_single_taps_and_drag_do_not_open_chat(self):
        with patch("deepseek._post") as post:
            fish = self.d.page.fish
            self.d.touch("tap",400,240)
            self.d.step(70)
            self.d.touch("move",525,120)
            self.d.touch("release",0,0)
            self.assertIsNone(fish.pending)
            self.assertEqual(fish.action,"toss")
            for t in range(40):
                self.d.step(60)
                self.assertTrue(whale.LEFT<=fish.x<=whale.RIGHT)
                self.assertTrue(0<=fish.top<=whale.FLOOR)
            self.assertEqual(fish.action,"dizzy")
            for action in ("wave","tickle","happy","spin"):
                self.tap(fish.x,260)
                self.d.step(410)
                self.d.draw()
                self.assertEqual(self.d.name,"home")
                self.assertEqual(fish.action,action)
                self.d.step(5100)
                self.assertEqual(fish.action,"idle")
            post.assert_not_called()

    def test_play_menu_long_press_pages_and_sleep(self):
        self.d.touch("tap",400,260)
        self.d.step(610)
        self.d.touch("release",0,0)
        self.assertEqual(self.d.page.drawer,"play")
        self.d.step(1100)
        self.tap(630,80)
        self.assertEqual(self.d.page.scroll,8)
        self.tap(440,145)
        self.assertEqual(self.d.page.fish.action,"bubbles")
        for name,_ in TRICKS:
            self.d.page.perform(name)
            self.d.step(205)
            self.assertIn(self.d.page.fish.action, (name,"doze"))
            self.assertTrue(0<=self.d.page.fish.frame<1280)
        self.d.page.perform("sleep")
        self.d.step(3500)
        self.d.step(100000)
        self.assertEqual(self.d.page.fish.action,"sleep")
        self.tap(self.d.page.fish.x,270)
        self.assertEqual(self.d.page.fish.action,"wake")

    def open_chat(self):
        self.tap()
        self.d.step(205)
        self.tap()
        self.assertEqual(self.d.name,"assistant")
        self.d.step(500)
        self.d.draw()
        return self.d.page

    def test_double_tap_has_no_recording_or_billing(self):
        with patch("deepseek._post") as post:
            chat = self.open_chat()
            self.assertFalse(chat.rec.active)
            self.assertFalse(chat.history)
            self.tap(62,37)
            self.assertEqual(self.d.name,"home")
            post.assert_not_called()

    def transcript(self, text):
        recorder = Mock(active=True,recording=True,status="请说话",level=23)
        def finish():
            recorder.active = recorder.recording = False
            return text
        recorder.poll.side_effect = finish
        with patch.object(ocean_chat,"Recorder",return_value=recorder):
            self.tap(400,435)
            recorder.start.assert_called_once_with("auto")
            chat = self.d.page
            self.tap(594,422)
            recorder.stop.assert_called_once()
            self.d.step(50)
            self.d.draw()
            self.assertEqual(chat.question,text)
            self.assertEqual(chat.lines,[text])
            return chat

    def test_auto_launch_local_and_model_route(self):
        with patch("deepseek._post") as post:
            self.transcript("大肥鱼，打开贪吃蛇。")
            self.d.step(1700)
            self.assertEqual(self.d.name,"assistant")
            self.d.step(101)
            self.assertEqual(self.d.name,"app_snake")
            post.assert_not_called()
            self.d.home()
            chat = self.open_chat()
            chat.question = "调出能看小说的工具"
            chat.pending = [("@pet:reader","")]
            self.d.step(1)
            self.assertEqual(self.d.name,"reader")
            self.d.home()
            self.transcript("打开 AI 视觉")
            self.d.step(1850)
            self.assertEqual(self.d.page.tab,1)
            self.assertEqual(self.d.page.drawer,"vision")

    def test_pause_edit_and_exit_cancel_auto_launch(self):
        chat = self.transcript("打开相机")
        self.tap(145,425)
        self.d.step(2000)
        self.assertIsNone(chat.auto_at)
        self.tap(400,430)
        self.assertTrue(chat.keyboard)
        self.tap(715,38)
        self.assertFalse(chat.keyboard)
        self.tap(50,38)
        self.d.step(3000)
        self.assertEqual(self.d.name,"home")
        self.assertFalse(self.d.vision.running)

    def test_one_request_and_paged_reply(self):
        with patch("deepseek.check_ready"), patch("_thread.start_new_thread") as thread:
            chat = self.transcript("大海为什么是蓝色的？")
            thread.assert_not_called()
            self.d.step(1801)
            self.tap(610,425)
            thread.assert_called_once()
            target,args=thread.call_args.args
            with patch("deepseek.ask",side_effect=lambda q,h,out:out.append(("海水"*90,""))):
                target(*args)
            self.d.step(50)
            self.d.draw()
            self.assertEqual(len(chat.history),1)
            self.assertEqual(chat.question,"")
            self.tap(730,116)
            self.assertEqual(chat.page,1)
            self.tap(42,115)
            self.assertEqual(chat.page,0)
            self.tap(50,38)
            self.assertFalse(chat.history)

    def test_all_frames_inside_lcd(self):
        from PIL import Image
        sprites = whale.Sprites(str(ROOT/"board"))
        def load(path):
            return SimpleNamespace(to_rgb565=lambda: Image.open(path).convert("RGB"))
        def draw(sheet,x,y,roi):
            a,b,w,h = roi
            self.assertTrue(0 <= a < a+w <= sheet.width)
            self.assertTrue(0 <= b < b+h <= sheet.height)
            self.assertTrue(0 <= x < x+w <= 800)
            self.assertTrue(0 <= y < y+h <= 480)
            counts.append(w)
        screen = SimpleNamespace(img=SimpleNamespace(draw_image=draw))
        self.assertEqual(sum(c[1] for c in CLIPS.values()),(len(OFFSETS)-1)*16)
        self.assertEqual(OFFSETS[-1],(ROOT/"board/pet.rle").stat().st_size)
        with patch.dict(sys.modules,image=SimpleNamespace(Image=load)):
            for i in range((len(OFFSETS)-1)*16):
                counts = []
                sprites.draw(screen,i,whale.LEFT if i%2 else whale.RIGHT,whale.FLOOR)
                self.assertGreater(sum(counts),6000)
                self.assertEqual(sprites.number,i//16)
