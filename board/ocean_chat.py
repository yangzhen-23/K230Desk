"""Voice-first DeepSeek conversation displayed above the desktop companion."""
from math import sin
from desk_ui import WHITE, inside, text_width
from whale import Companion
from pier import INK, TEAL, PAPER, control, plaque
from voice_input import Recorder
import deepseek
import pet_commands
import weather

_BUS = None


def wrap(text):
    lines = []
    for part in text.split("\n"):
        line, width, space = "", 0, 0
        # Balance a short final line in compact Chinese answers.
        span = text_width(part,22)+len(part)
        limit = 524
        if 524 < span < 2096 and " " not in part:
            limit = min(524, (span + 22)//((span+523)//524)+21)
        for ch in part.strip():
            advance = text_width(ch, 22)+1
            if width + advance > limit:
                cut = space if space > len(line)//2 else len(line)
                # Keep a closing mark with the preceding character, even at a page break.
                while cut > 1:
                    following = ch if cut == len(line) else line[cut]
                    if following not in "，。、！；：？）】》”’…" and line[cut-1] not in "（【《“‘":
                        break
                    cut -= 1
                lines.append(line[:cut].strip())
                line = line[cut:].lstrip()
                width = text_width(line,22)+len(line)
                space = 0
            line += ch
            width += advance
            if ch == " ":
                space = len(line)
        if line.strip():
            lines.append(line.strip())
    return lines or [""]


def _work(question, history, mailbox, weather_key=None):
    global _BUS
    try:
        if weather_key:
            weather.ask(question, weather_key, mailbox)
        else:
            deepseek.ask(question, history, mailbox)
    finally:
        _BUS = None


class Chat:
    interval = 55

    def __init__(self, desk, listen=False):
        self.desk = desk
        self.fish = Companion(desk, desk.root)
        self.history = []
        self.weather_query = False
        self.rec = Recorder()
        self.pending = self.keyboard = None
        self.question = ""
        self.auto_at = None
        self.greet()
        if listen:
            self.listen()

    def greet(self):
        if weather.installed():
            self.show("想查天气？说“武汉明天要带伞吗”\n或输入 weather wuhan。", "大肥鱼")
            return
        self.show("想聊什么？也可以说\n“打开相机”或“陪我下五子棋”。", "大肥鱼")

    def show(self, text, title):
        self.title = title
        self.lines = wrap(text)
        self.page = 0

    def close(self):
        self.auto_at = None
        self.rec.close()
        self.history = []
        self.question = ""

    def listen(self):
        self.auto_at = None
        self.rec = Recorder()
        self.rec.start("auto")
        if self.rec.active:
            self.fish.play("listen")
        else:
            self.desk.toast(self.rec.status)

    def perform(self, action):
        if action in self.desk.apps:
            self.desk.open(action)
        else:
            self.desk.home()
            self.desk.page.perform(action)

    def _send(self):
        global _BUS
        self.auto_at = None
        if not self.question.strip() or self.pending is not None:
            return
        action = pet_commands.local(self.question)
        if action:
            self.perform(action)
            return
        if _BUS is not None:
            self.desk.toast("上一条请求仍在处理")
            return
        try:
            import _thread
            key = weather.key_for(self.question)
            self.weather_query = bool(key)
            if not key:
                deepseek.check_ready()
            self.pending = []
            _BUS = self.pending
            _thread.start_new_thread(_work, (self.question, self.history[:], self.pending, key))
            self.show("正在查天气…" if key else "让我想一想…", "大肥鱼")
            self.fish.play("think")
        except Exception as error:
            self.pending = _BUS = None
            self.desk.toast(str(error) if isinstance(error, deepseek.ServiceError) else "暂时无法发送")

    def tick(self):
        now = self.desk.uptime
        self.fish.tick(True)
        if self.rec.active:
            result = self.rec.poll()
            if result:
                self.question = result
                self.show(result, "你说")
                self.auto_at = now+1800
                self.fish.play("idle")
            elif not self.rec.active:
                self.desk.toast(self.rec.status or "没听清，请再说一次")
                self.fish.play("idle")
            elif self.fish.action=="idle":
                self.fish.play("listen" if self.rec.recording else "think")
        elif self.auto_at is not None and now>=self.auto_at:
            self._send()
        elif self.pending:
            answer, error = self.pending[0]
            self.pending = None
            if error:
                self.desk.toast(error)
                self.show(self.question, "你说")
                self.fish.play("idle")
                return
            if self.weather_query:
                self.question = ""
                self.show(answer, "天气  /  Open-Meteo")
                self.fish.play(weather.motion(answer))
                return
            action = pet_commands.decode(answer, self.question)
            if action:
                self.perform(action)
                return
            self.history.append((self.question,answer))
            self.history = self.history[-2:]
            self.question = ""
            self.show(answer, "大肥鱼")
            self.fish.play("wave")
        elif self.pending is not None and self.fish.action=="idle":
            self.fish.play("think")

    def _edit(self):
        from keyboard_ui import Keyboard
        self.auto_at = None
        self.keyboard = Keyboard(self.question, 300)

    def tap(self, x, y):
        if self.keyboard:
            if inside(x,y,660,10,120,54):
                self.keyboard = None
            elif self.keyboard.tap(x,y) == "ok":
                self.question = self.keyboard.value.strip()
                self.keyboard = None
                if self.question:
                    self.show(self.question,"你说")
                else:
                    self.greet()
            return
        left = inside(x,y,108,397,213,80)
        right = inside(x,y,476,397,216,80)
        if self.rec.active:
            if left:
                self.rec.close()
                self.fish.play("idle")
            elif right and self.rec.recording:
                self.rec.stop()
            return
        if self.pending is not None:
            return
        if inside(x,y,130,15,540,164) or (len(self.lines)>4 and 73<=y<145):
            self.auto_at = None
            pages = (len(self.lines)+3)//4
            if pages>1:
                self.page = (self.page + (-1 if x<400 else 1))%pages
            elif self.question:
                self._edit()
        elif left:
            if self.auto_at is not None:
                self.auto_at = None
            else:
                self.listen()
        elif right:
            if self.question:
                self._send()
            else:
                self._edit()
        elif self.question and inside(x,y,327,398,146,76):
            self._edit()
        elif inside(x,y,300,190,200,196):
            self.fish.play("cheer")

    def _typing(self,u):
        u.button(660,10,120,54,"取消")
        u.rect(24,80,752,94,u.card,20)
        value = self.keyboard.value
        while text_width(value,22)>680:
            value = value[1:]
        u.text(50,126,value+"|",22)
        self.keyboard.draw(u)

    def _controls(self,u):
        if self.pending is not None:
            for j in range(3):
                u.circle(376+j*24,430+int(6*sin(self.desk.uptime*.009+j)),6,INK)
        elif self.rec.active:
            control(u,117,404,195,"取消")
            control(u,488,404,195,"说好了" if self.rec.recording else "转写中…",True)
        elif self.question:
            auto = self.auto_at is not None
            control(u,117,404,195,"暂停发送" if auto else "重说")
            control(u,336,404,128,"修改")
            control(u,488,404,195,"立即发送" if auto else "发送",True)
            if auto:
                width = max(0,min(155,(self.auto_at-self.desk.uptime)*155//1800))
                u.rect(508,446,width,4,TEAL,2)
        else:
            control(u,117,404,195,"说话",True,"mic")
            control(u,488,404,195,"键盘输入")

    def draw(self,u):
        ms = self.desk.uptime
        self.desk.background(u)
        u.back(True)
        if self.keyboard:
            self._typing(u)
            return
        self.fish.draw(u)
        self._controls(u)
        plaque(u,121,13,558,147,PAPER,24)
        u.circle(400,162,9,INK)
        u.circle(400,160,7,PAPER)
        if self.rec.active:
            u.text(400,55,self.rec.status,23,INK,"center")
            for j in range(25):
                level = self.rec.level if self.rec.recording else 24
                h = 5+int(.52*level*abs(sin(j*.4+ms*.008)*sin(j*.13)))
                u.rect(278+10*j,107-h//2,5,h,TEAL,2)
            return
        pages = (len(self.lines)+3)//4
        title = self.title
        if pages>1:
            title += "   %d / %d" % (self.page+1,pages)
            u.button(11,80,98,55,"上一页",INK,WHITE,18)
            u.button(691,80,98,55,"下一页",INK,WHITE,18)
        u.text(400,34,title,17,TEAL,"center")
        start = self.page*4
        lines = self.lines[start:start+4]
        for i,line in enumerate(lines):
            y = 98-13*(len(lines)-1)+i*26
            if len(lines) >= 3:
                u.text(139,y,line,22,INK)
            else:
                u.text(400,y,line,22,INK,"center")
