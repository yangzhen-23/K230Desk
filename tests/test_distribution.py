"""Exercise packaging and updates without a real SD card or local credentials."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tools"))
import install_ocean
import pack


class DistributionTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.root = Path(temp) / "project"
        self.card = Path(temp) / "sdcard"
        self.archive = self.root / "YZ_K230_Ocean_SD.zip"
        for module in (pack, install_ocean):
            self.enterContext(patch.object(module, "ROOT", self.root))
            self.enterContext(patch.object(module, "PACKAGE", self.archive))
        self.enterContext(patch.object(install_ocean, "PRIVATE", self.root / ".local/key.dpapi"))
        self.enterContext(redirect_stdout(StringIO()))
        (self.root / "books").mkdir(parents=True)
        shutil.copytree(PROJECT / "board", self.root / "board",
                        ignore=shutil.ignore_patterns("*.key*", "*.json*", "theme.txt", "__pycache__"))
        for name in ("main.py", "books/山湖来信.txt"):
            shutil.copyfile(PROJECT / name, self.root / name)

    def test_package_skips_private_files_and_preserves_previous_build_on_failure(self):
        for name in ("board/deepseek.key", "board/networks.json", "board/oceancheck_home.jpg",
                     "board/weather.key", "board/weather_city0.json", "board/weather_city1.json",
                     "board/theme.txt", "books/notes.txt"):
            (self.root / name).write_bytes(b"private test data")
        pack.pack()
        previous = self.archive.read_bytes()
        with ZipFile(self.archive) as archive:
            self.assertIn("kdesk/apps/app_snake.py", archive.namelist())
            self.assertIn("kdesk/weather_app.py", archive.namelist())
            self.assertIn("kdesk/weather_cities.py", archive.namelist())
            self.assertIn("kdesk/dify.der", archive.namelist())
            self.assertIn("books/山湖来信.txt", archive.namelist())
            for name in archive.namelist():
                self.assertNotEqual(archive.read(name), b"private test data", name)
        (self.root / "board/pet079.jpg").unlink()
        with self.assertRaises(FileNotFoundError):
            pack.pack()
        self.assertEqual(self.archive.read_bytes(), previous)

    def test_upgrade_without_old_zip_can_be_repeated(self):
        pack.pack()
        (self.card / "kdesk/apps").mkdir(parents=True)
        shutil.copyfile(self.root / "main.py", self.card / "main.py")
        desktop = self.card / "kdesk/desktop.py"
        desktop.write_bytes(b"# previous revision")
        key = self.card / "kdesk/deepseek.key"
        key.write_bytes(b"device key")
        target = install_ocean.Card(self.card)
        with patch.object(install_ocean, "credentials", return_value=b"host key"):
            install_ocean.install(target)
            with patch.object(target, "write") as write:
                install_ocean.install(target)
                write.assert_not_called()
        self.assertEqual(key.read_bytes(), b"device key")
        self.assertEqual(desktop.read_bytes(), (self.root / "board/desktop.py").read_bytes())
        backups = list((self.root / "tools/device_backup").rglob("desktop.py"))
        self.assertEqual([file.read_bytes() for file in backups], [b"# previous revision"])

    def test_stop_before_writing_when_entry_point_is_different(self):
        pack.pack()
        (self.card / "kdesk").mkdir(parents=True)
        (self.card / "kdesk/desktop.py").touch()
        (self.card / "main.py").write_bytes(b"print('other app')")
        target = install_ocean.Card(self.card)
        with patch.object(target, "write") as write:
            with self.assertRaises(RuntimeError):
                install_ocean.install(target)
            write.assert_not_called()
