"""Upgrade the YZ desktop over Windows MTP, a card reader or the CanMV IDE."""
import argparse
import ast
from getpass import getpass
import os
from pathlib import Path
import sys
import time
import zipfile

from canmv_link import Link

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / ".local" / "deepseek.dpapi"
PACKAGE = ROOT / "YZ_K230_Ocean_SD.zip"
KEY = "kdesk/deepseek.key"


def save_key():
    import win32crypt
    key = getpass("DeepSeek API Key: ").strip().encode("ascii")
    if not key.startswith(b"sk-") or not 12 <= len(key) < 256 or not all(
            chr(c).isalnum() or c in b"-_" for c in key):
        raise ValueError("密钥格式错误")
    protected = win32crypt.CryptProtectData(key, "YZ K230", None, None, None, 1)
    PRIVATE.parent.mkdir(exist_ok=True)
    temp = PRIVATE.with_suffix(".tmp")
    temp.write_bytes(protected)
    temp.replace(PRIVATE)
    print("已用当前 Windows 用户的 DPAPI 保护密钥。")


def credentials():
    if PRIVATE.is_file():
        import win32crypt
        return win32crypt.CryptUnprotectData(PRIVATE.read_bytes(), None, None, None, 1)[1]
    return None


class Card:
    def __init__(self, directory):
        self.root = Path(directory).resolve()
        if not (self.root/"kdesk"/"desktop.py").is_file() or self.root == ROOT:
            raise RuntimeError("请指定原 YZ 系统的 SD 卡根目录。")

    def read(self, name):
        return (self.root/name).read_bytes()

    def write(self, name, data):
        target = self.root/name
        temp = target.with_name(target.name+".installing")
        temp.write_bytes(data)
        if temp.read_bytes() != data:
            raise OSError("校验失败 "+name)
        os.replace(temp,target)


class Device:
    def __init__(self, board):
        self.board = board
        self.files = set()
        for directory in ("","kdesk/","kdesk/apps/"):
            for entry in board.listdir("/sdcard/"+directory.rstrip("/")):
                self.files.add(directory+entry["name"])

    def read(self, name):
        if name not in self.files:
            raise FileNotFoundError(name)
        return self.board.read("/sdcard/"+name)

    def write(self, name, data):
        self.board.write("/sdcard/"+name,data)
        self.files.add(name)
        if self.read(name) != data:
            raise OSError("板端校验失败 "+name)


def install(target):
    # Existing books, network profiles, theme and camera data are outside this list.
    if not PACKAGE.is_file():
        raise RuntimeError("请先下载 YZ_K230_Ocean_SD.zip 到项目根目录，或运行 python tools/pack.py。")
    with zipfile.ZipFile(PACKAGE) as release:
        if release.testzip() or "main.py" not in release.namelist():
            raise RuntimeError("压缩包损坏")
        # VS Code can strip comments and blank lines from main.py on transfer.
        entry = target.read("main.py")
        if ast.dump(ast.parse(entry)) != ast.dump(ast.parse(release.read("main.py"))):
            raise RuntimeError("卡上的启动文件与安装包不同，请备份后手动安装。")
        changes = {}
        for name in release.namelist():
            directory, _, filename = name.rpartition("/")
            if directory not in ("kdesk", "kdesk/apps"):
                continue
            if (filename != "PET-CREDITS.txt" and not filename.endswith((".py", ".jpg", ".rle", ".der"))) or any(
                    char in filename for char in ("\\", ":", "..")):
                continue
            new = release.read(name)
            try:
                old = target.read(name)
            except FileNotFoundError:
                old = None
            if old == new:
                continue
            # Preserve any device-only revisions before overwriting them.
            if old is not None:
                import hashlib
                saved = ROOT/"tools"/"device_backup"/hashlib.sha256(old).hexdigest()[:16]/name
                saved.parent.mkdir(parents=True,exist_ok=True)
                if not saved.exists():
                    saved.write_bytes(old)
                if saved.read_bytes()!=old:
                    raise OSError("备份校验失败 "+name)
            changes[name] = new
        key = credentials()
        if key:
            try:
                present = target.read(KEY)
            except FileNotFoundError:
                present = None
            if not present:
                changes[KEY] = key
            elif present.strip()!=key:
                print("设备已有独立密钥，继续使用原有配置。")
        else:
            print("未找到本机密钥，请确认卡上已有 kdesk/deepseek.key。")
        for name in sorted(changes,key=lambda n:(n=="kdesk/desktop.py",n=="kdesk/translate.py",n)):
            print("写入并校验",name,flush=True)
            target.write(name,changes[name])
        print("校验完成，更新 %d 个文件。"%len(changes))


def via_usb():
    with Link() as board:
        ports = [p["port"] for p in board.detect()
                 if p.get("vid")=="1209" and p.get("pid")=="abd1"]
        if len(ports)!=1:
            raise RuntimeError("请连接一块 CanMV K230 并退出占用串口的程序。")
        print("正在连接",ports[0],flush=True)
        info = board.connect(ports[0])
        if info.get("boardType")!="K230" or "01Studio" not in info.get("boardName",""):
            raise RuntimeError("未检测到 01Studio K230。")
        time.sleep(1)
        if board.running():
            board.stop()
        install(Device(board))
        board.execute("/sdcard/main.py")
        for _ in range(24):
            time.sleep(.5)
            if "YZ ready" in board.output() and board.running():
                print("桌面已启动。")
                return
        raise RuntimeError("请断电重启并检查桌面。")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--key",action="store_true",help="仅保存在当前 Windows 用户下")
    mode.add_argument("--card",type=Path,help="指定已挂载的 YZ 系统卡根目录")
    mode.add_argument("--serial",action="store_true",help="通过 CanMV 串口安装")
    mode.add_argument("--check",action="store_true",help="只读取大肥鱼自检日志和截图")
    args = parser.parse_args()
    try:
        if args.key:
            save_key()
        elif args.card:
            install(Card(args.card))
        elif args.serial:
            via_usb()
        else:
            from canmv_mtp import CanMV, collect
            device = CanMV()
            if args.check:
                collect(device)
            else:
                print("已连接 CanMV，正在核对卡上文件。",flush=True)
                install(device)
                print("写入结束。请断电 5 秒再接通，加载桌面。")
    except (OSError, RuntimeError, ValueError, SyntaxError, zipfile.BadZipFile) as exc:
        print("读取未完成。" if args.check else "安装未完成。",exc)
        if args.serial:
            print("请关闭占用端口的 IDE，断电 5 秒再上电，等桌面出现后重新运行。")
        sys.exit(1)
