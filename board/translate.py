"""中英互译。录音只填入草稿，用户确认后才发送可见段落进行翻译。"""
from desk_ui import WHITE, inside, text_width
from keyboard_ui import Keyboard
from connectivity import ifconnected

_BUSY = False
_LAN_HINT = "局域网仅支持英译中，请点左上角「局域网」切换到 MyMemory"
_LANGUAGES = (("en", "英译中", "英文"), ("zh", "中译英", "中文"))


def _chinese(text):
    return any("\u3400" <= ch <= "\u9fff" for ch in text)


def _english(text):
    return any("a" <= ch <= "z" for ch in text.lower())


def _private_ip(value):
    parts = value.split(".")
    if len(parts) != 4 or not all(p.isdigit() and len(p) <= 3 for p in parts):
        return False
    a, b, c, d = [int(p) for p in parts]
    return (max(a, b, c, d) < 256 and value == "%d.%d.%d.%d" % (a, b, c, d)
            and (a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)))


def _quote(text):
    result = []
    for n in text.encode("utf-8"):
        if 48 <= n <= 57 or 65 <= n <= 90 or 97 <= n <= 122 or n in (45, 46, 95, 126):
            result.append(chr(n))
        else:
            result.append("%%%02X" % n)
    return "".join(result)


def translate(text, host="", lang="en"):
    if lang not in ("zh", "en") or not text or len(text.encode("utf-8")) > 480:
        raise ValueError("invalid segment")
    if host and lang == "zh":
        return "", _LAN_HINT
    import requests
    if host:
        if not _private_ip(host):
            raise ValueError("Expected a private IPv4 address")
        url = "http://%s:5000/translate" % host
        reply = requests.post(url, json={"q":text, "source":"en",
                              "target":"zh", "format":"text"}, timeout=10)
    else:
        pair = "zh-CN%7Cen" if lang == "zh" else "en%7Czh-CN"
        url = "https://api.mymemory.translated.net/get?langpair=" + pair + "&q=" + _quote(text)
        reply = requests.get(url, timeout=10)
    try:
        code = getattr(reply, "status_code", 200)
        if code == 429:
            return "", "服务额度已用完，请稍后再试"
        if code != 200:
            return "", "服务暂不可用，HTTP %s" % code
        data = reply.json()
        if host:
            value = data.get("translatedText")
        else:
            status = str(data.get("responseStatus", ""))
            value = (data.get("responseData") or {}).get("translatedText")
            if (data.get("quotaFinished") or status == "429" or
                    (value or "").startswith("MYMEMORY WARNING")):
                return "", "服务额度已用完，请稍后再试"
            if status != "200":
                return "", "服务未能翻译，请检查原文"
        if not value or not isinstance(value, str):
            return "", "未得到译文，请换一句再试"
        for src, dst in (("&#39;", "'"), ("&quot;", '"'), ("&amp;", "&"),
                         ("&lt;", "<"), ("&gt;", ">")):
            value = value.replace(src, dst)
        return value.strip(), ""
    finally:
        reply.close()


def _request(text, host, lang, out):
    global _BUSY
    try:
        answer = translate(text, host, lang)
    except Exception:
        answer = ("", "请求失败，请检查网络或稍后重试")
    finally:
        _BUSY = False
    out.append(answer)


def _lines(text, limit=652):
    """Split at word boundaries and preserve every character in the request."""
    text = " ".join(text.split())
    lines = []
    while text:
        width = last = 0
        for i, ch in enumerate(text):
            width += text_width(ch, 22)+1
            if width > limit:
                cut = last or i
                lines.append(text[:cut])
                text = text[cut:]
                break
            if ch == " ":
                last = i+1
        else:
            lines.append(text)
            break
    return lines


class TranslatorApp:
    def __init__(self, desk, text=None):
        self.desk = desk
        self.keyboard = None
        self.choosing = False
        self.host = getattr(desk, "translator_host", "")
        self.pending = None
        self.interval = 0
        self.rec = None
        if text is not None:
            # 图书提取英文。纯中文 OCR 直接进入中译英，混排可手动切换。
            self.lang = "zh" if _chinese(text) and not _english(text) else "en"
        else:
            self.lang = "zh" if getattr(desk, "translator_lang", "") == "zh" else "en"
        desk.translator_lang = self.lang
        self._set(desk.draft if text is None else text)

    def _set(self, value):
        self.desk.draft = " ".join(value.split())
        self.source = _lines(self.desk.draft)
        self.section = 0
        self._reset()

    def _reset(self):
        self.error = ""
        self.result = []
        self.page = 0

    def _send(self):
        global _BUSY
        text = "".join(self.source[self.section:self.section+4]).strip()
        if self.host and self.lang == "zh":
            self.error = _LAN_HINT
            return
        if not (_chinese(text) if self.lang == "zh" else _english(text)):
            self.desk.toast("请先输入中文" if self.lang == "zh" else "请先输入英文")
            return
        if not ifconnected():
            self.error = "尚未联网，连接 Wi-Fi 后重开翻译即可继续"
            return
        if _BUSY:
            self.desk.toast("上一条请求仍在处理中")
            return
        self._reset()
        self.pending = []
        self.interval = 150
        _BUSY = True
        try:
            import _thread
            _thread.start_new_thread(_request, (text, self.host, self.lang, self.pending))
        except Exception:
            _BUSY = False
            self.pending = None
            self.interval = 0
            self.error = "暂时无法发送，请稍后重试"

    def close(self):
        if self.rec is not None:
            rec, self.rec = self.rec, None
            self.interval = 0
            rec.close()

    def _voice(self, action):
        # 按需加载，未配置麦克风也可以继续使用键盘、OCR 和图书。
        try:
            value = None
            if action == "start":
                from voice_input import Recorder
                self.rec = Recorder()
                self.rec.start(self.lang)
                self.interval = 20
            elif action == "stop":
                self.rec.stop()
            else:
                value = self.rec.poll()
            if value and value.strip():
                self._set(value)
                self.close()
            elif not self.rec.active:
                self.error = self.rec.status or "没有识别到文字，请重试"
                self.close()
        except Exception:
            self.close()
            self.error = "语音输入不可用，请检查麦克风和语音配置"

    def _edit(self, u):
        value = self.keyboard.value
        u.button(22, 76, 108, 49, "取消")
        if self.choosing:
            u.button(603, 76, 175, 49, "用 MyMemory", size=19)
            u.text(365, 99, "输入同网电脑的 IPv4 地址，点确定", 20, u.muted, "center")
        else:
            u.button(662, 76, 116, 49, "清空")
            title = "可退格或补充英文" if self.lang == "zh" else "编辑英文"
            u.text(400, 99, "%s     %d 字符" % (title, len(value)), 20, u.muted, "center")
        u.rect(22, 133, 756, 53, u.card, 15)
        tail = value[-70:]
        while text_width(tail, 22) > 674:
            tail = tail[1:]
        u.text(43, 159, ("..." if len(value)>len(tail) else "")+tail+"|", 22)
        self.keyboard.draw(u)

    def draw(self, u):
        if self.keyboard:
            self._edit(u)
            return
        if self.rec is not None:
            self._voice("poll")
        if self.pending:
            result, self.error = self.pending[0]
            self.result = _lines(result)
            self.pending = None
            self.interval = 0
        u.button(140, 10, 140, 52, "局域网" if self.host else "MyMemory", size=19)
        for i, (lang, name, _) in enumerate(_LANGUAGES):
            selected = self.lang == lang
            u.button(476+i*96, 10, 92, 52, name, u.blue if selected else u.card,
                     WHITE if selected else u.blue, 19)
        u.button(676, 10, 106, 52, "Wi-Fi")
        i = 1 if self.lang == "zh" else 0
        source, target = _LANGUAGES[i][2], _LANGUAGES[1-i][2]
        accent = (47, 208, 188) if u.dark else (0, 127, 121)
        u.rect(20, 76, 760, 140, u.card, 22)
        if self.rec is not None:
            u.text(44, 98, source + "语音输入", 18, accent)
            u.text(44, 151, self.rec.status, 22)
            if self.rec.recording:
                u.text(44, 191, "说完点「结束录音」", 18, u.muted)
            for j in range(9):
                h = 12 + 8 * abs((self.desk.uptime//100 + j*3) % 12 - 6)
                u.rect(638+13*j, 147-h//2, 7, h, accent, 3)
        else:
            u.text(44, 98, source + "    点按修改", 18, u.blue)
            if not self.source:
                hint = ("点「说中文」录音，或从文字识别导入中文" if self.lang == "zh"
                        else "轻点输入英文，或从图书和文字识别导入")
                u.text(44, 153, hint, 22, u.muted)
            for i, line in enumerate(self.source[self.section:self.section+4]):
                u.text(44, 123+24*i, line, 22)
            if len(self.source)>4:
                u.text(744, 98, "%d / %d" % (self.section//4+1, (len(self.source)+3)//4),
                       18, u.muted, "right")
        u.rect(20, 224, 760, 140, u.card, 22)
        u.text(44, 246, target, 18, u.blue)
        if self.error:
            for i, line in enumerate(_lines(self.error)[:3]):
                u.text(44, 287+26*i, line, 20, (222, 91, 54))
        elif self.pending is not None:
            u.text(44, 295, "正在翻译...", 22, u.muted)
        elif self.host and self.lang == "zh":
            u.text(44, 295, _LAN_HINT, 20, u.muted)
        elif not self.result:
            u.text(44, 295, "点按联网翻译，将当前段落发送给 "+(self.host or "MyMemory"), 20, u.muted)
            hint = "局域网使用明文 HTTP，请仅在可信网络使用" if self.host else "请勿输入隐私信息，点上方 MyMemory 可切换到电脑"
            u.text(44, 328, hint, 18, u.muted)
        else:
            for i, line in enumerate(self.result[self.page:self.page+4]):
                u.text(44, 271+i*24, line, 22)
            if len(self.result)>4:
                u.text(748, 246, "点此翻页   %d / %d" % (self.page//4+1, (len(self.result)+3)//4),
                       17, u.blue, "right")
        u.text(400, 382, "DeepSeek 语音识别按时长计费，每次最长 10 秒。识别后替换原文。", 17,
               u.muted, "center")
        if self.rec is not None:
            u.button(20, 400, 218, 64, "取消", u.card, u.blue)
            recording = self.rec.recording
            u.button(248, 400, 532, 64, "结束录音" if recording else "识别中...",
                     (207, 65, 61) if recording else u.muted, WHITE)
            return
        for i, title in enumerate(("上一段", "下一段", "清空")):
            active = (self.section>0, self.section+4<len(self.source), bool(self.source))[i]
            u.button(20+i*108, 400, 98, 64, title, u.card, u.blue if active else u.muted, 20)
        u.button(344, 400, 200, 64, "说" + source, u.card, accent)
        for i, h in enumerate((10, 22, 32, 20, 12)):
            u.rect(364+6*i, 432-h//2, 4, h, accent, 2)
        u.button(554, 400, 226, 64, "翻译中..." if self.pending is not None else "联网翻译",
                 u.blue, WHITE, 24)

    def tap(self, x, y):
        if self.pending is not None:
            return
        if self.rec is not None:
            if inside(x, y, 20, 400, 218, 64):
                self.close()
            elif self.rec.recording and inside(x, y, 248, 400, 532, 64):
                self._voice("stop")
            return
        if self.keyboard:
            if inside(x, y, 22, 76, 108, 49):
                self.keyboard = None
                self.choosing = False
            elif self.choosing and inside(x, y, 603, 76, 175, 49):
                self.desk.translator_host = self.host = ""
                self.keyboard = None
                self.choosing = False
                self._reset()
            elif inside(x, y, 662, 76, 116, 49):
                self.keyboard.value = ""
            elif self.keyboard.tap(x, y) == "ok":
                if self.choosing:
                    if not _private_ip(self.keyboard.value):
                        self.desk.toast("请填写有效的局域网地址")
                        return
                    self.desk.translator_host = self.host = self.keyboard.value
                    self.choosing = False
                    self._reset()
                else:
                    self._set(self.keyboard.value)
                self.keyboard = None
            return
        for i, (lang, _, _) in enumerate(_LANGUAGES):
            if inside(x, y, 476+i*96, 10, 92, 52):
                if self.lang != lang:
                    self.desk.translator_lang = self.lang = lang
                    self._reset()
                return
        if inside(x, y, 676, 10, 106, 52):
            self.desk.open("wifi")
        elif inside(x, y, 140, 10, 140, 52):
            self.choosing = True
            self.keyboard = Keyboard(self.host, 15)
        elif inside(x, y, 20, 76, 760, 140):
            self.keyboard = Keyboard(self.desk.draft, 4096)
        elif inside(x, y, 20, 224, 760, 140) and len(self.result)>4:
            self.page = self.page+4 if self.page+4<len(self.result) else 0
        elif 400 <= y < 464:
            if 20 <= x < 118 and self.section:
                self.section -= 4
                self._reset()
            elif 128 <= x < 226 and self.section+4 < len(self.source):
                self.section += 4
                self._reset()
            elif 236 <= x < 334:
                self._set("")
            elif 344 <= x < 544:
                self._reset()
                self._voice("start")
            elif 554 <= x < 780:
                self._send()
