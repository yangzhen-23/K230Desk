"""PC-side CanMV VS Code bridge for one board and one caller.

Use with Link() as board, then board.connect("COM8"). Connecting can cause
a soft reboot. Closing the host bridge does not send a stopScript request.
"""
import base64
import hashlib
import json
from pathlib import Path
import queue
import struct
import subprocess
import threading
import time


HEADER = struct.Struct("<2sBI")


def _backend():
    extensions = Path.home() / ".vscode" / "extensions"
    found = extensions.glob("kendryte747.canmv-vscode-*/bin/win32-x64/canmv-backend.exe")
    path = max(found, key=lambda p: p.stat().st_mtime, default=None)
    if path is None:
        raise FileNotFoundError("Install CanMV for VS Code first")
    return path


class Link:
    def __init__(self, backend=None, trace_connect=False):
        self._id = 0
        self._responses = queue.Queue()
        self._ready = threading.Event()
        self._finished = threading.Event()
        self._log = []
        self.frame = None
        self._proc = subprocess.Popen([backend or _backend()], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE if trace_connect else subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.disconnected = False
        self._reader = threading.Thread(target=self._receive, daemon=True)
        self._reader.start()
        if trace_connect:
            threading.Thread(target=self._connect_log, daemon=True).start()

    def _connect_log(self):
        for line in self._proc.stderr:
            if not self._ready.is_set() and line.startswith(b"[canmv-backend]"):
                print(line.decode("utf-8","replace").rstrip()[:240],flush=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        # Only close our own backend, as for VS Code session.disconnect().
        proc = self._proc
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)
        self._reader.join(timeout=2)
        proc.stdout.close()
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass

    def _receive(self):
        pipe = self._proc.stdout
        try:
            while True:
                header = pipe.read(HEADER.size)
                if len(header) != HEADER.size:
                    return
                magic, kind, size = HEADER.unpack(header)
                if magic != b"CM" or size > 50 * 1024 * 1024:
                    return
                body = pipe.read(size)
                if len(body) != size:
                    return
                if kind == 4:
                    end = body.rfind(b"\xff\xd9")
                    if end > 4 and body[4:6] == b"\xff\xd8":
                        self.frame = body[4:end + 2]
                    continue
                msg = json.loads(body)
                if kind == 2:
                    self._responses.put(msg)
                    continue
                event, params = msg.get("event"), msg.get("params", {})
                if event == "boardReady":
                    self._ready.set()
                elif event == "boardDisconnected":
                    self.disconnected = True
                elif event == "scriptOutput":
                    self._log.append(params.get("text", ""))
                elif event == "scriptState" and params.get("state") == "finished":
                    self._finished.set()
        except (OSError, ValueError):
            pass
        finally:
            self._responses.put(None)

    def call(self, method, timeout=20, **params):
        self._id += 1
        payload = json.dumps({"id": self._id, "method": method, "params": params},
                             ensure_ascii=False).encode("utf-8")
        pipe = self._proc.stdin
        pipe.write(HEADER.pack(b"CM", 1, len(payload)) + payload)
        pipe.flush()
        deadline = time.monotonic() + timeout
        while True:
            try:
                msg = self._responses.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                raise TimeoutError(method) from None
            if msg is None:
                raise ConnectionError("CanMV backend disconnected")
            if msg.get("id") == self._id:
                break
        # Avoid printing backend diagnostics which may echo request contents.
        if "error" in msg:
            if method in ("connectBoard","scriptRunning"):
                print(method,msg["error"].get("message","")[:180],flush=True)
            raise OSError(method, msg["error"].get("code"))
        result = msg["result"]
        if isinstance(result, dict) and result.get("success") is False:
            raise OSError(method + " rejected")
        return result

    def detect(self):
        return self.call("detectBoards")["boards"]

    def connect(self, port, baud=12000000):
        self._ready.clear()
        info = self.call("connectBoard", port=port, baudRate=baud)
        if info.get("protocolVersion", 0) and not self._ready.wait(15):
            raise TimeoutError("boardReady")
        info.pop("repl", None)
        return info

    def listdir(self, path):
        offset, entries = 0, []
        while True:
            page = self.call("io.listDir", timeout=30, path=path, offset=offset)
            entries.extend(page["entries"])
            if "nextOffset" not in page:
                return entries
            if page["nextOffset"] <= offset:
                raise OSError("Invalid directory continuation")
            offset = page["nextOffset"]

    def read(self, path):
        stat = self.call("io.queryFileStat", path=path)
        if not stat["exists"]:
            raise FileNotFoundError(path)
        if stat["type"] == "directory":
            raise IsADirectoryError(path)
        data = bytearray()
        while len(data) < stat["size"]:
            size = min(32768, stat["size"] - len(data))
            part = self.call("io.readFile", path=path, offset=len(data), size=size)
            chunk = (base64.b64decode(part["dataBase64"], validate=True)
                     if "dataBase64" in part else bytes(part["data"]))
            if not 0 < len(chunk) <= size:
                raise OSError("Incomplete CanMV read")
            data.extend(chunk)
        return bytes(data)

    def write(self, path, data):
        """Overwrite a remote file. The backend checks SHA-256 on finish."""
        digest = base64.b64encode(hashlib.sha256(data).digest()).decode("ascii")
        self.call("io.beginWriteFile", path=path, size=len(data), sha256Base64=digest)
        try:
            for pos in range(0, len(data), 8192):
                encoded = base64.b64encode(data[pos:pos + 8192]).decode("ascii")
                self.call("io.writeFileChunk", dataBase64=encoded)
            self.call("io.finishWriteFile", timeout=360)
        except BaseException:
            try:
                self.call("io.abortWriteFile", timeout=5)
            except OSError:
                pass
            raise

    def running(self):
        return self.call("scriptRunning")["running"]

    def _launch(self, method, **params):
        self._log.clear()
        self._finished.clear()
        self.frame = None
        result = self.call(method, **params)
        if result.get("status") not in ("ok", "started"):
            raise RuntimeError(method + " rejected")
        if result.get("output"):
            self._log.insert(0, result["output"])

    def start(self, script):
        self._launch("runScript", script=script)

    def execute(self, path):
        self._launch("io.fileExec", path=path)

    def output(self):
        return "".join(self._log)

    def run(self, script, timeout=30):
        self.start(script)
        deadline = time.monotonic() + timeout
        while not self._finished.wait(0.25):
            if time.monotonic() >= deadline:
                raise TimeoutError("Script still running")
            if not self.running():
                break
        return self.output()

    def stop(self):
        self.call("stopScript")
        deadline = time.monotonic() + 10
        while self.running():
            if time.monotonic() > deadline:
                raise TimeoutError("Waiting for CanMV idle")
            time.sleep(0.1)
