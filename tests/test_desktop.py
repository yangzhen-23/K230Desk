import sys
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'board'), str(ROOT / 'board' / 'apps')]

import desktop
import keyboard_ui
import translate
from clocks import Clocks, MINUTE
from preferences import _days
from ocr_reader import _reading_order


class DesktopTests(unittest.TestCase):
    def test_ui_routes_and_extension(self):
        display = Mock()
        with patch.object(desktop.Desk, 'load_paper'), patch.object(desktop, 'ROOT', str(ROOT / 'board')):
            d = desktop.Desk(display)
            d.draw()
            self.assertEqual(d.name,'home')
            self.assertEqual(tuple(d.page.items[:6]),desktop.FIRST)
            self.assertFalse(set(d.page.items).intersection(desktop.DOCK))
            self.assertEqual(d.page.count,3)
            d.touch('tap',702,123)
            d.touch('move',418,125)
            d.touch('release',0,0)
            d.draw()
            self.assertEqual(d.index,1)
            self.assertEqual(d.name,'home')
            self.assertIn('app_counter',d.apps)
            self.assertEqual(tuple(d.page.items[6:12]), desktop.SECOND)
            self.assertEqual(tuple(d.page.items[12:]), desktop.GAMES)
            d.touch('tap',698,220)
            d.touch('release',0,0)
            d.touch('tap',400,381)
            d.draw()
            self.assertEqual(d.page.count,1)
            d.touch('tap',54,32)
            self.assertEqual(d.index,1)
            d.touch('tap',414,115)
            d.touch('move',661,115)
            d.touch('release',0,0)
            self.assertEqual(d.index,0)
            d.touch('tap',568,220)
            d.touch('release',0,0)
            for x,y in ((394,194),(724,350),(504,194),(724,428)):
                d.touch('tap',x,y)
            self.assertEqual(d.page.calc.display,'15')
            d.draw()
            d.home()
            d.open('translate','can you see me?')
            d.draw()
            self.assertIsNone(d.page.pending)
            self.assertEqual(d.draft,'can you see me?')
            d.home()
            d.open('clock')
            d.touch("tap",490,106)
            d.touch("tap",520,409)
            d.home()
            d.step(5*MINUTE)
            self.assertTrue(d.clock.alert)
            d.touch("tap",600,414)
            self.assertEqual(d.name,'home')
            d.touch("tap",400,282)
            self.assertFalse(d.clock.alert)

    def test_dock_and_page_limits(self):
        with patch.object(desktop.Desk, "load_paper"), patch.object(desktop, "ROOT", str(ROOT/"board")):
            d = desktop.Desk(Mock())
            d.open = Mock()
            for x, name in zip((244,348,452,556),("camera","reader","clock","settings")):
                d.touch("tap",x,390)
                d.open.assert_called_with(name)
            d.open.reset_mock()
            for x,target in ((538,0),(568,1),(598,2)):
                d.touch("tap",x,295)
                d.touch("release",0,0)
                self.assertEqual(d.index,target)
            for dx,dy in ((-120,6),(0,65),(22,24)):
                d.touch("tap",568,116)
                d.touch("move",568+dx,116+dy)
                d.touch("release",0,0)
                self.assertEqual(d.index,2)
            d.open.assert_not_called()
            for x,game in zip((438,568),desktop.GAMES):
                d.touch("tap",x,116)
                d.touch("release",0,0)
                d.open.assert_called_with(game)

    def test_stopwatch(self):
        c=Clocks()
        c.toggle()
        c.step(1111)
        c.toggle()
        c.step(1500)
        self.assertEqual(c.elapsed,1111)
        c.reset()
        self.assertEqual(c.elapsed,0)

    def test_touch_stream(self):
        device = Mock()
        device.EVENT_UP, device.EVENT_DOWN = 1, 2
        def point(event, x):
            return [SimpleNamespace(event=event,x=x,y=116)]
        device.return_value.read.side_effect = [
            point(2,694),point(3,608),point(3,494),point(1,490),
            point(2,567),(),()]
        with patch.dict(sys.modules, machine=SimpleNamespace(TOUCH=device)), \
             patch.object(desktop, "time", SimpleNamespace(ticks_diff=lambda a,b:a-b)), \
             patch.object(desktop.Desk, "load_paper"), patch.object(desktop, "ROOT",str(ROOT/"board")):
            desk = desktop.Desk(Mock())
            desk.open = Mock()
            source = desktop.TouchInput(0)
            for tick in (1,25,55,72,211,240):
                source.poll(desk,tick)
            self.assertEqual(desk.index,1)
            desk.open.assert_not_called()
            source.poll(desk,331)
            desk.open.assert_called_once_with("detect")

    def test_date(self):
        self.assertEqual(desktop.weekday(2026,12,26),"六")
        self.assertEqual(desktop.weekday(2024,1,1),"一")
        self.assertEqual(_days(2024,2),29)
        self.assertEqual(_days(2025,2),28)

    def test_ocr(self):
        self.assertEqual(_reading_order([(60,80,20,"你好"),(14,60,20,"world"),(15,2,21,"Hello")]),
                         "Hello world\n你好")

    def test_keyboard(self):
        k=keyboard_ui.Keyboard()
        for ch in ("大写","Y","Z","#+=","@","退格","-","1","确定"):
            x,y,w,value=next(key for key in k.keys() if key[-1]==ch)
            result=k.tap(x+w//2,y+20)
        self.assertEqual(k.value,"YZ-1")
        self.assertEqual(result,"ok")

    def test_line_limits(self):
        for src in [" ".join(["Hello world!"]*144),"i"*1200,"中"*1100,"/ a+b!?"]:
            lines = translate._lines(src)
            self.assertEqual("".join(lines),src)
            for i in range(0,len(lines),4):
                self.assertLessEqual(len("".join(lines[i:i+4]).encode()),480)

    def test_translation_response(self):
        self.assertEqual(translate._quote("a+b 20%"),'a%2Bb%2020%25')
        requests=Mock()
        r=requests.get.return_value
        r.status_code=200
        r.json.return_value={"responseStatus":200,"responseData":{"translatedText":"早上好。"}}
        with patch.dict(sys.modules,requests=requests):
            self.assertEqual(translate.translate('Good morning.'),('早上好。',''))
            r.close.assert_called_once()
            r.json.return_value={"responseStatus":429}
            self.assertIn("额度",translate.translate("hello")[1])
            r.status_code=429
            self.assertIn("额度",translate.translate("hello")[1])
            self.assertEqual(r.close.call_count,3)

    def test_lan_translation(self):
        for addr in ("127.0.0.1", "8.8.8.8", "10.999.1.1", "192.168.01.3", "localhost", "172.32.0.1"):
            self.assertFalse(translate._private_ip(addr))
        for addr in ("172.16.0.1", "192.168.0.2", "10.3.3.1"):
            self.assertTrue(translate._private_ip(addr))
        requests = Mock()
        response = requests.post.return_value
        response.status_code = 200
        response.json.return_value = {"translatedText":"摄像头准备好了"}
        desk = Mock(translator_host="",draft="")
        page = translate.TranslatorApp(desk, "The camera is ready.")
        page.tap(180,36)
        page.keyboard.value = "192.168.1.3"
        page.tap(736,442)
        self.assertEqual(page.host, "192.168.1.3")
        self.assertEqual(desk.draft, "The camera is ready.")
        with patch.dict(sys.modules,requests=requests):
            self.assertEqual(translate.translate(desk.draft,page.host), ("摄像头准备好了",""))
            requests.get.assert_not_called()
            self.assertEqual(requests.post.call_args.args[0], "http://192.168.1.3:5000/translate")
        page.tap(197,36)
        page.tap(710,100)
        self.assertEqual(desk.translator_host, "")


if __name__ == '__main__':
    unittest.main()
