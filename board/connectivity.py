"""01Studio K230 station, device-local saved networks and RTC synchronization."""

import time
import json
import os
from desk_ui import WHITE, inside, text_width

_sta = None
PROFILES = "/sdcard/kdesk/networks.json"
_working = False
_paused = False
_next = 0
_synced = False
_status = ""


def saved():
    for path in (PROFILES, PROFILES+".old"):
        try:
            with open(path) as stream:
                items = json.load(stream)
            return [(a,b) for a,b in items if isinstance(a,str) and a and isinstance(b,str) and b]
        except (OSError, ValueError, TypeError):
            pass
    return []


def remember(ssid, key):
    # Keep secrets out of the application code, packages and terminal.
    items = [(a,b) for a,b in saved() if a != ssid]
    if key:
        items.insert(0, (ssid,key))
    tmp, old = PROFILES+".new", PROFILES+".old"
    with open(tmp, "w") as stream:
        json.dump(items, stream)
    try:
        os.stat(PROFILES)
    except OSError:
        pass
    else:
        try:
            os.remove(old)
        except OSError:
            pass
        os.rename(PROFILES, old)
    os.rename(tmp, PROFILES)
    try:
        os.remove(old)
    except OSError:
        pass


def busy():
    return _working


def _synchronize():
    import machine
    rtc = machine.RTC()
    if hasattr(rtc, "timezone") and rtc.timezone() != 8:
        rtc.timezone(8)
    sync = getattr(rtc, "ntp_sync", None) or time.ntp_sync
    return bool(sync()) and time.localtime()[0] >= 2024


def _automatic():
    global _working, _synced, _status
    try:
        if not ifconnected():
            _synced = False
            profiles = saved()
            if not profiles:
                _status = ""
                return
            sta = _station()
            sta.active(True)
            secured = [name for name, opened, rssi in _scan(sta) if not opened]
            for name, key in profiles:
                if name not in secured:
                    continue
                _status = "正在连接已保存的网络"
                try:
                    if sta.connect(name, key) is False:
                        continue
                    for _ in range(60):
                        if ifconnected():
                            break
                        time.sleep_ms(200)
                    if ifconnected():
                        break
                    sta.disconnect()
                except Exception:
                    continue
        if not ifconnected():
            _status = "未连接，稍后重试"
            return
        _status = "正在同步时间"
        _synced = _synchronize()
        _status = "北京时间已同步" if _synced else "校时失败，稍后重试"
    except Exception:
        _status = "校时失败，稍后重试" if ifconnected() else "未连接，稍后重试"
    finally:
        _working = False


def maintain(uptime):
    global _working, _next, _status
    if _working or _paused or uptime < _next:
        return
    if _synced and ifconnected():
        _next = uptime+10000
        return
    _next = uptime+60000
    _working = True
    _status = "正在检查网络"
    try:
        import _thread
        _thread.start_new_thread(_automatic, ())
    except Exception:
        _working = False
        _status = "自动联网不可用"


def _manual(connected):
    global _paused, _next, _synced, _status
    _paused = not connected
    _next = 0
    _synced = False
    _status = ""
    if connected:
        maintain(0)


def _station():
    global _sta
    if _sta is None:
        import network
        _sta = network.WLAN(getattr(network, "STA_IF", 0))
    return _sta


def ip_address():
    """A link without a DHCP address cannot yet issue translation requests."""
    try:
        sta = _station()
        if sta.isconnected():
            ip = sta.ifconfig()[0]
            if ip and ip != "0.0.0.0":
                return ip
    except Exception:
        pass
    return ""


def ifconnected():
    return bool(ip_address())


def _ssid(value):
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    if not isinstance(value, str) or any(ord(c) < 32 for c in value):
        return ""
    return value


def _scan(sta):
    # CanMV returns AP objects. Also accept standard MicroPython scan tuples.
    strongest = {}
    for ap in sta.scan():
        try:
            if hasattr(ap, "ssid"):
                name, signal, mode = ap.ssid, ap.rssi, ap.security
            else:
                name, signal, mode = ap[0], ap[3], ap[4]
            name = _ssid(name)
            if name:
                key = (name, int(mode) == 0)
                strongest[key] = max(int(signal), strongest.get(key, -999))
        except (ValueError, TypeError, IndexError, AttributeError):
            continue
    rows = [(name, opened, signal) for (name, opened), signal in strongest.items()]
    rows.sort(key=lambda row: row[2], reverse=True)
    return rows


def _clip(name, width):
    if text_width(name, 22) <= width:
        return name
    while name and text_width(name, 22) > width - 24:
        name = name[:-1]
    return name + "..."


class WiFiApp:
    interval = 500

    def __init__(self, desk):
        self.desk = desk
        self.rows = []
        self.page = 0
        self.keyboard = None
        self.selected = None
        self.name = ""
        self.message = ""
        self.job = ""
        self.sta = None
        self.pending = None
        self.known = dict(saved())
        self.wait_auto = busy()
        if not self.wait_auto:
            self._init()

    def _init(self):
        try:
            self.sta = _station()
            if not self.sta.isconnected():
                self.sta.active(True)
            self._queue("scan")
        except Exception:
            self.sta = None
            self.message = "未检测到无线网卡，请检查模块和固件"

    def _queue(self, job):
        # Paint the pending state before handing control to a synchronous
        # driver. DHCP and disconnect waits are polled on subsequent frames.
        self.job = job
        self.painted = False
        self.message = ""

    def _work(self):
        job = self.job
        if not job:
            return
        if not self.painted:
            self.painted = True
            return
        try:
            if job == "scan":
                self.rows = _scan(self.sta)
                self.page = 0
                self.job = ""
            elif job == "join":
                self.name, opened, _ = self.selected
                self.pending = None if opened else self.keyboard.value
                try:
                    result = (self.sta.connect(self.name) if opened else
                              self.sta.connect(self.name, self.keyboard.value))
                finally:
                    self._clear()
                if result is False:
                    raise OSError()
                self.job = "dhcp"
                self.start = time.ticks_ms()
            elif job == "leave":
                if self.sta.disconnect() is False:
                    raise OSError()
                self.job = "leaving"
                self.start = time.ticks_ms()
            elif job == "dhcp":
                if ifconnected():
                    self.job = ""
                    message = "无线网络已连接"
                    if self.pending:
                        try:
                            if self.known.get(self.name) != self.pending:
                                remember(self.name, self.pending)
                            self.known[self.name] = self.pending
                        except OSError:
                            message = "已连接，密码未保存"
                    self.pending = None
                    self.desk.toast(message)
                    _manual(True)
                elif time.ticks_diff(time.ticks_ms(), self.start) > 18000:
                    self.pending = None
                    self.job = ""
                    self.message = "连接超时，请检查密码和信号"
                    self.sta.disconnect()
            elif job == "leaving":
                if not self.sta.isconnected():
                    self.name = ""
                    self.job = ""
                    _manual(False)
                elif time.ticks_diff(time.ticks_ms(), self.start) > 5000:
                    raise OSError()
        except Exception:
            self.pending = None
            self.job = ""
            if job == "scan":
                self.message = "扫描失败，请检查无线网卡后重试"
            elif job in ("join", "dhcp"):
                self.message = "连接失败，请检查密码和信号"
            else:
                self.message = "断开失败，请重试"

    def _clear(self):
        if self.keyboard is not None:
            self.keyboard.value = ""
        self.keyboard = None
        self.selected = None

    def close(self):
        self._clear()
        self.pending = None
        self.known = {}
        self.job = ""

    def _dialog(self, u):
        name, opened, _ = self.selected
        u.button(24, 76, 110, 50, "取消")
        u.text(400, 101, _clip(name, 450), 22, u.ink, "center")
        u.button(645, 76, 131, 50, "连接", u.blue, WHITE)
        if opened:
            u.text(400, 248, "这是一个开放网络", 28, u.ink, "center")
            u.text(400, 298, "请确认来源可信后再连接", 21, u.muted, "center")
        else:
            u.rect(24, 134, 752, 51, u.card, 17)
            n = len(self.keyboard.value)
            if n:
                u.text(45, 159, "密码", 20, u.muted)
                for i in range(min(46, n)):
                    u.circle(116+12*i, 159, 3, u.ink)
                u.text(754, 159, str(n), 19, u.muted, "right")
            else:
                u.text(45, 159, "请输入无线网络密码", 20, u.muted)
            self.keyboard.draw(u)
            if name in self.known:
                u.button(500, 136, 156, 46, "忘记密码", u.bg, (218, 70, 63), 19)

    def draw(self, u):
        if self.wait_auto and not busy():
            self.wait_auto = False
            self._init()
        if self.wait_auto:
            u.text(400, 230, _status, 24, u.ink, "center")
            return
        self._work()
        if self.selected is not None and not self.job:
            self._dialog(u)
            return
        ip = ip_address() if self.sta else ""
        name = self.name
        if ip:
            try:
                name = _ssid(self.sta.status("ap").ssid) or name
            except Exception:
                pass
        title = _clip(name, 400) if ip and name else ("已连接" if ip else "未连接")
        desc = (ip+"  "+_status) if ip else "请选择 2.4 GHz 无线网络"
        if self.job == "scan":
            desc = "正在查找附近的网络..."
        elif self.job in ("join", "dhcp"):
            title = _clip(self.selected[0] if self.selected else self.name, 400)
            desc = "正在连接并获取 IP 地址..."
        elif self.job:
            desc = "正在断开连接..."
        u.rect(24, 78, 752, 88, u.card, 24)
        lamp = (38, 181, 103) if ip else u.muted
        u.circle(53, 122, 8, (247, 157, 32) if self.job else lamp)
        u.text(78, 105, title, 22)
        u.text(78, 139, self.message or desc, 18, u.muted)
        if self.job == "dhcp":
            u.button(638, 95, 118, 54, "取消", u.bg)
        elif not self.job:
            if ip:
                u.button(508, 95, 118, 54, "断开", u.bg, (222, 70, 64))
            u.button(638, 95, 118, 54, "扫描" if self.sta else "重试", u.blue, WHITE)
        u.text(38, 198, "附近的网络", 20, u.muted)
        if not self.rows and not self.job and not self.message:
            u.text(400, 318, "未发现网络，请打开热点后重新扫描", 22, u.muted, "center")
        if self.page:
            u.button(518, 176, 122, 45, "上一页", size=19)
        if (self.page+1)*4 < len(self.rows):
            u.button(654, 176, 122, 45, "下一页", size=19)
        for i, (ssid, opened, rssi) in enumerate(self.rows[self.page*4:self.page*4+4]):
            y = 230 + 60*i
            u.rect(24, y, 752, 54, u.card, 17)
            u.text(46, y+27, _clip(ssid, 456), 22)
            label = "开放" if opened else ("已保存" if ssid in self.known else "加密")
            u.text(548, y+27, label, 18, u.muted)
            u.text(644, y+27, "%d dBm" % rssi, 18, u.muted)
            for j, limit in enumerate((-99, -77, -66, -55)):
                h = 7+5*j
                u.rect(724+8*j, y+38-h, 5, h, u.blue if rssi >= limit else u.line, 2)

    def tap(self, x, y):
        if self.wait_auto or busy():
            return
        if self.job:
            if self.job == "dhcp" and inside(x, y, 638, 95, 118, 54):
                self._queue("leave")
            return
        if self.selected is not None:
            name = self.selected[0]
            if self.keyboard and name in self.known and inside(x,y,500,136,156,46):
                try:
                    remember(name, None)
                    del self.known[name]
                    self.keyboard.value = ""
                    self.desk.toast("已忘记密码")
                except OSError:
                    self.desk.toast("存储卡不可写")
                return
            if inside(x, y, 24, 76, 110, 50):
                self._clear()
                return
            submit = inside(x, y, 645, 76, 131, 50)
            if self.keyboard is not None and y >= 194:
                submit = self.keyboard.tap(x, y) == "ok"
            if submit:
                if self.keyboard is not None and not self.keyboard.value:
                    self.desk.toast("请输入密码")
                else:
                    self._queue("join")
            return
        if inside(x, y, 638, 95, 118, 54):
            if self.sta:
                self._queue("scan")
            else:
                self._init()
        elif inside(x, y, 508, 95, 118, 54) and self.sta and ifconnected():
            self._queue("leave")
        elif self.page and inside(x, y, 518, 176, 122, 45):
            self.page -= 1
        elif (self.page+1)*4 < len(self.rows) and inside(x, y, 654, 176, 122, 45):
            self.page += 1
        elif inside(x, y, 24, 230, 752, 234):
            index = self.page * 4 + (y-230)//60
            if index >= len(self.rows) or (y-230) % 60 >= 54:
                return
            if ifconnected():
                self.desk.toast("切换网络前请先断开当前连接")
                return
            self.selected = self.rows[index]
            if not self.selected[1]:
                from keyboard_ui import Keyboard
                self.keyboard = Keyboard()
                self.keyboard.value = self.known.get(self.selected[0], "")
