import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "board"))
from reader import ReaderApp, _page, _WINDOW
from desk_ui import UI


class ReaderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.books = Path(folder.name)
        directory = patch.object(ReaderApp, "DIRECTORY", folder.name)
        directory.start()
        self.addCleanup(directory.stop)
        self.desk = Mock()

    def reader(self):
        app = ReaderApp(self.desk)
        app.tap(300, 160)
        return app

    def write(self, text, name="小船.txt"):
        path = self.books / name
        path.write_bytes(text.encode("utf-8"))
        return path

    def test_empty_shelf_refresh_paging_and_read_error(self):
        app = ReaderApp(self.desk)
        app.draw(UI(Mock()))
        self.write("ignored", "novel.pdf")
        for i in range(5):
            self.write("好", "%d.TXT" % i)
        app.tap(720, 96)
        self.assertEqual(len(app.books), 5)
        app.tap(720, 442)
        app.tap(300, 160)
        self.assertEqual(app.name, "4.TXT")
        app.tap(75, 442)
        app.tap(75, 442)
        self.assertEqual(app.shelf, 0)
        (self.books / "0.TXT").write_bytes(b"\xff\xfe")
        app.tap(300, 160)
        self.assertIsNone(app.name)
        self.desk.toast.assert_called()

    def test_utf8_boundaries_and_bounded_reads(self):
        text = ("山湖来信。\r\nA quiet morning. 小船" * 1000)
        path = self.write("\ufeff" + text)
        start = 0
        parts = []
        total = path.stat().st_size
        real_open = open

        def bounded_open(*args):
            file = real_open(*args)
            real_read = file.read

            def bounded_read(count):
                self.assertLessEqual(count, _WINDOW + 1)
                return real_read(count)

            file.read = bounded_read
            return file

        with patch("builtins.open", bounded_open):
            while start < total:
                first, end, lines, raw = _page(str(path), start, 1)
                self.assertEqual(first, start)
                self.assertLessEqual(len(lines), 8)
                self.assertGreater(end, start)
                parts.append(raw)
                start = end
        self.assertEqual("".join(parts), text)

    def test_resume_bookmark_and_resize(self):
        self.write("沿着湖走，天就亮了。\nWalk by the lake.\n" * 100)
        app = self.reader()
        app.tap(590, 442)
        second = app.start
        app.tap(600, 96)
        app.tap(590, 442)
        third = app.start
        app.tap(210, 442)
        self.assertEqual(app.start, second)
        app.tap(590, 442)
        app.tap(483, 96)
        self.assertEqual(app.start, third)
        self.assertEqual(app.zoom, 2)
        app = self.reader()
        self.assertEqual((app.start, app.mark, app.zoom), (third, second, 2))
        app.tap(718, 96)
        self.assertEqual(app.start, second)
        app.tap(600, 96)
        self.assertEqual(self.reader().mark, -1)
        app.draw(UI(Mock(), True))

    def test_previous_without_history(self):
        path = self.write("清风吹过山间，一片湖水。English text. " * 800)
        app = self.reader()
        for _ in range(12):
            app.tap(590, 442)
        app = self.reader()
        start, raw = app.start, app.text
        self.assertGreater(start, _WINDOW)
        app.tap(210, 442)
        self.assertEqual(app.end, start)
        self.assertEqual(app.text, path.read_bytes()[app.start:start].decode())
        app.tap(590, 442)
        self.assertEqual((app.start, app.text), (start, raw))

    def test_recover_previous_save_and_reset_on_file_change(self):
        self.write("山" * 3000)
        app = self.reader()
        app.tap(590, 442)
        app.tap(600, 96)
        Path(app._state_path(app.revision % 2)).write_text("[")
        restored = self.reader()
        self.assertEqual(restored.start, app.start)
        self.assertEqual(restored.mark, -1)
        self.write("短篇")
        self.assertEqual(self.reader().text, "短篇")

    def test_example_and_translation(self):
        sample = ROOT / "books" / "山湖来信.txt"
        self.write(sample.read_text(encoding="utf-8"))
        app = self.reader()
        app.tap(725, 442)
        which, text = self.desk.open.call_args.args
        self.assertEqual(which, "translate")
        self.assertIn("A Letter from the Lake", text)
        self.assertTrue(text.isascii())
        count = 1
        while app.end < app.total and count < 6:
            app.tap(590, 442)
            count += 1
        self.assertIn(count, range(2, 6))
        self.assertEqual(app.end, app.total)


if __name__ == "__main__":
    unittest.main()
