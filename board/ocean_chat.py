"""Voice-first DeepSeek conversation displayed above the desktop companion."""
from math import sin
from desk_ui import WHITE, inside, text_width
from whale import idle, ease, sparkle
from sea import Sea
from voice_input import Recorder
import deepseek

BLUE = (17, 87, 196)
NAVY = (19, 39, 88)
ICE = (193, 237, 255)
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


def _work(question, history, mailbox):
    global _BUS
    try:
        deepseek.ask(question, history, mailbox)
    finally:
        _BUS = None


def bubble(u, ms, dark):
    surface, trim = ((19,40,86), (128,207,251)) if dark else ((250,253,255), (113,195,241))
    u.rect(105,70,590,119,trim,30)
    u.rect(105,132,590,46,trim)
    # A travelling scalloped waterline and a trail of air bubbles.
    for x in range(123, 678, 6):
        y = 184 + int(5*sin(x*.052-ms*.0027))
        u.circle(x, y, 18, trim)
    u.rect(107,72,586,117,surface,28)
    for x in range(123, 678, 6):
        y = 184 + int(5*sin(x*.052-ms*.0027))
        u.circle(x, y-1, 16, surface)
    u.rect(107,128,586,55,surface)
    u.circle(418,213,10,trim)
    u.circle(418,213,8,surface)
    u.circle(405,229,5,surface)


def microphone(u,x,y,tint):
    u.rect(x-6,y-14,12,20,tint,6)
    u.rect(x-1,y+9,3,7,tint)
    u.rect(x-6,y+15,13,2,tint)
    for side in (-1,1):
        u.rect(x+side*10-1,y-4,3,8,tint,1)
        u.img.draw_line(x+side*10,y+3,x+side*6,y+9,color=tint,thickness=3)
    u.rect(x-6,y+8,13,3,tint,1)


class Chat:
    interval = 60

    def __init__(self, desk):
        self.desk = desk
        self.dark = desk.ui.dark
        self.sea = Sea(desk.root, self.dark)
        self.history = []
        self.rec = Recorder()
        self.pending = self.keyboard = None
        self.question = ""
        self.greet()
        self.reaction = None
        self.previous = None
        self.entered = None

    def greet(self):
        self.show("你好，我是大肥鱼！\n点「说话」问我，识别后点「发送」。", "DeepSeek")

    def show(self, text, title):
        self.title = title
        self.lines = wrap(text)
        self.page = 0

    def close(self):
        self.rec.close()
        self.history = []
        self.question = ""

    def _send(self):
        global _BUS
        if _BUS is not None:
            self.desk.toast("上一条请求仍在处理")
            return
        if not self.question.strip() or self.pending is not None:
            return
        try:
            import _thread
            deepseek.check_ready()
            self.pending = []
            _BUS = self.pending
            _thread.start_new_thread(_work, (self.question,self.history[:],self.pending))
            self.show("让我想一想…","DeepSeek")
        except Exception as error:
            self.pending = _BUS = None
            self.desk.toast(str(error) if isinstance(error, deepseek.ServiceError) else "暂时无法发送")

    def _poll(self):
        if self.rec.active:
            result = self.rec.poll()
            if result:
                self.question = result
                self.show(result, "你说")
            elif not self.rec.active:
                self.desk.toast(self.rec.status or "没听清，请再说一次")
        if self.pending:
            answer, error = self.pending[0]
            self.pending = None
            if error:
                self.desk.toast(error)
                self.show(self.question,"你说")
            else:
                self.history.append((self.question,answer))
                self.history = self.history[-2:]
                self.question = ""
                self.show(answer,"大肥鱼")
                self.reaction = self.desk.uptime

    def _edit(self):
        from keyboard_ui import Keyboard
        self.keyboard = Keyboard(self.question, 300)

    def tap(self, x, y):
        if self.entered is None or self.desk.uptime-self.entered < 450:
            return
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
        left = inside(x,y,46,373,220,80)
        right = inside(x,y,534,373,220,80)
        if self.rec.active:
            if left:
                self.rec.close()
            elif right and self.rec.recording:
                self.rec.stop()
            return
        if self.pending is not None:
            return
        if inside(x,y,652,6,140,60):
            self.dark = not self.dark
            self.sea = Sea(self.desk.root,self.dark)
        elif inside(x,y,102,66,596,157) or (len(self.lines)>4 and 93<=y<149):
            pages = (len(self.lines)+3)//4
            if pages>1:
                self.page = (self.page + (-1 if x<400 else 1))%pages
            elif self.question:
                self._edit()
        elif left:
            self.rec = Recorder()
            self.rec.start("auto")
            if not self.rec.active:
                self.desk.toast(self.rec.status)
        elif right:
            if self.question:
                self._send()
            else:
                self._edit()
        elif self.question and inside(x,y,544,304,200,62):
            self._edit()
        elif inside(x,y,312,238,176,232):
            self.reaction = self.desk.uptime

    def _typing(self,u):
        u.button(660,10,120,54,"取消")
        u.rect(24,80,752,94,u.card,20)
        value = self.keyboard.value
        while text_width(value,22)>680:
            value = value[1:]
        u.text(50,126,value+"|",22)
        self.keyboard.draw(u)

    def _fish(self,u,ms):
        t = ms-self.reaction if self.reaction is not None else 2000
        pose = idle(ms)
        y = 238+int(4*sin(ms*.003))
        if t<1350:
            pose = 10 + t//135
            sparkle(u,475,290,6)
            sparkle(u,332,254,4)
        if self.desk.sprites is not None:
            self.desk.sprites.draw(u,pose,400,y)

    def _controls(self,u,ms):
        if self.pending is not None:
            for j in range(3):
                u.circle(610+j*22,410+int(6*sin(ms*.009+j)),5,WHITE)
        elif self.rec.active:
            u.button(48,378,216,70,"取消",NAVY,WHITE)
            u.button(536,378,216,70,"结束录音" if self.rec.recording else "识别中…",
                     (190,53,83) if self.rec.recording else NAVY,WHITE)
        else:
            u.rect(48,378,216,70,BLUE,34)
            microphone(u,115,412,WHITE)
            u.text(144,413,"说话",25,WHITE)
            if self.question:
                u.button(554,310,180,52,"编辑问题",NAVY,WHITE,20)
                u.button(536,378,216,70,"发送",BLUE,WHITE,25)
            else:
                u.button(536,378,216,70,"键盘输入",NAVY,WHITE)

    def draw(self,u):
        ms = self.desk.uptime
        if self.entered is None:
            import image
            self.previous = image.Image(800,480,image.RGB565)
            self.previous.draw_image(u.img,0,0)
            self.entered = ms
        if ms-self.entered < 450:
            u.img.draw_image(self.previous,0,0)
            u.img.draw_image(self.sea.paper,0,0,alpha=int(255*ease((ms-self.entered)/450)))
            self._fish(u,ms)
            return
        self.previous = None
        self._poll()
        self.sea.draw(u,ms)
        if self.keyboard:
            self._typing(u)
            return
        self._fish(u,ms)
        self._controls(u,ms)
        u.button(660,10,124,52,"切换晨光" if self.dark else "切换星夜",NAVY,WHITE,19)
        title = "语音识别" if self.rec.active else self.title
        if title != "DeepSeek":
            title = "DeepSeek  ·  "+title
        u.rect(272,10,256,46,NAVY,22)
        u.text(400,33,title,20,WHITE,"center")
        bubble(u,ms,self.dark)
        text = WHITE if self.dark else NAVY
        if self.rec.active:
            u.text(400,116,self.rec.status,23,text,"center")
            for j in range(27):
                h = 5+int(24*abs(sin(j*.4+ms*.008)*sin(j*.12)))
                u.rect(292+8*j,158-h//2,4,h,ICE if self.dark else BLUE,2)
        else:
            start = self.page*4
            lines = self.lines[start:start+4]
            for i,line in enumerate(lines):
                if len(lines) >= 3:
                    u.text(139,133-13*(len(lines)-1)+i*26,line,22,text)
                else:
                    u.text(400,133-13*(len(lines)-1)+i*26,line,22,text,"center")
            if len(self.lines)>4:
                u.button(699,93,92,56,"下一页",NAVY,WHITE,18)
                u.button(9,93,92,56,"上一页",NAVY,WHITE,18)
                u.button(699,158,92,38,"%d / %d" % (self.page+1,(len(self.lines)+3)//4),
                         NAVY,WHITE,16)
