"""Windows portable-device access for a K230 running the YZ desktop."""
from pathlib import Path
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def entries(folder):
    # The shell can hide extensions in Name and omit FileName on storage roots.
    return {(item.ExtendedProperty("System.FileName") or item.Name):item
            for item in folder.Items()}


class CanMV:
    def __init__(self):
        import win32com.client
        self.shell = win32com.client.Dispatch("Shell.Application")
        devices = [x for x in self.shell.NameSpace(17).Items()
                   if x.Name == "CanMV" and "vid_1209&pid_abd1" in x.Path.lower()]
        if len(devices) != 1:
            raise RuntimeError("请用 USB 数据线连接一块 K230，等待「此电脑」中出现 CanMV。")
        try:
            card = entries(devices[0].GetFolder)["sdcard"].GetFolder
            desk = entries(card)["kdesk"].GetFolder
            apps = entries(desk)["apps"].GetFolder
        except KeyError as exc:
            raise RuntimeError("找不到已安装的 YZ 桌面目录。") from exc
        self.folders = {"":card,"kdesk":desk,"kdesk/apps":apps}

    def read(self,name):
        directory, _, filename = name.rpartition("/")
        item = entries(self.folders[directory]).get(filename)
        if item is None:
            raise FileNotFoundError(name)
        length = item.ExtendedProperty("System.Size")
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)/filename
            self.shell.NameSpace(folder).CopyHere(item, 4 | 16 | 512 | 1024)
            for _ in range(150):
                if dest.is_file() and dest.stat().st_size == length:
                    try:
                        return dest.read_bytes()
                    except PermissionError:
                        pass
                time.sleep(.08)
        raise OSError("读取失败 "+name)

    def write(self,name,data):
        directory, _, filename = name.rpartition("/")
        if directory not in ("kdesk", "kdesk/apps") or Path(filename).name != filename:
            raise ValueError("无效的目标文件")
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)/filename
            source.write_bytes(data)
            result = subprocess.run(
                ["powershell.exe","-NoProfile","-NonInteractive","-File",
                 str(ROOT/"tools"/"copy_canmv.ps1"),str(source),directory],
                creationflags=subprocess.CREATE_NO_WINDOW)
            if result.returncode:
                raise OSError("文件传输失败 "+name)
        if self.read(name) != data:
            raise OSError("回读不一致 "+name)


def collect(target):
    output = ROOT/"preview"/"ocean_device"
    output.mkdir(parents=True,exist_ok=True)
    names = entries(target.folders["kdesk"])
    if "oceancheck.start" in names:
        raise RuntimeError("自检等待启动。请重新上电，等桌面稳定后再读取。")
    if "oceancheck.log" not in names:
        raise RuntimeError("卡上还没有大肥鱼自检记录。")
    data = target.read("kdesk/oceancheck.log")
    (output/"oceancheck.log").write_bytes(data)
    print(data.decode("utf-8","replace"))
    # The card may still contain screenshots from a previous full check.
    captured = {line.split()[0] for line in data.decode("utf-8","replace").splitlines()
                if " sprites " in line}
    for scene in ("home","wave","walk","sea","other","games","gomoku","snake","en","record","zh"):
        if scene not in captured:
            continue
        filename = "oceancheck_"+scene+".jpg"
        if filename in names:
            (output/filename).write_bytes(target.read("kdesk/"+filename))
    print("自检文件已保存到",output)
