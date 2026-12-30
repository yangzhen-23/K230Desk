"""Touch controls, speech balloons and the pocket-sized field guide on the pier."""
import time
from math import cos, sin
from desk_ui import WHITE, inside, text_width
from whale import Companion, ease, heart, LEFT, RIGHT
import connectivity as online

INK = (37, 55, 78)
TEAL = (35, 109, 121)
PAPER = (255, 249, 227)
BUTTER = (255, 208, 97)
EDGE = (192, 150, 96)
CORAL = (210, 79, 55)
MINT = (166, 231, 202)
TABS = ("日常", "AI 视觉", "游戏", "工具")
GROUPS = (("camera", "album", "reader", "paint", "weather"),
          ("detect", "classify", "face", "hands", "ocr", "scan"),
          ("app_gomoku", "app_snake"),
          ("clock", "translate", "calc", "app_counter", "wifi", "settings"))
TRICKS = (("wave", "挥挥手"), ("spin", "转个圈"), ("cheer", "跳一跳"),
          ("tickle", "挠痒痒"), ("walk", "去散步"), ("read_pose", "读会儿书"),
          ("think", "想一想"), ("sleep", "睡一觉"),
          ("bubbles", "吐泡泡"), ("snack", "吃零食"), ("cube", "拧魔方"),
          ("dance", "跳支舞"), ("stretch", "伸懒腰"), ("yawn", "打哈欠"),
          ("tail", "拍尾巴"), ("pet_gomoku", "摆棋盘"))
CHATTER = ("海风把我的刘海吹歪了。", "你听，海浪又来了。", "想不想下盘五子棋？",
           "你看那艘小红船！", "今天也留点时间发呆吧。", "喊我一声？点下面的话筒。")


def weekday(year, month, day):
    offsets = (0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4)
    if month < 3:
        year -= 1
    return "日一二三四五六"[(year+year//4-year//100+year//400+offsets[month-1]+day) % 7]


def plaque(u, x, y, w, h, fill=PAPER, radius=24):
    u.rect(x, y+3, w, h, INK, radius)
    u.rect(x, y, w, h, INK, radius)
    u.rect(x+2, y+2, w-4, h-4, EDGE if fill==PAPER else (189,119,52), radius-2)
    u.rect(x+2, y+2, w-4, h-7, fill, radius-2)


def mic(u, x, y):
    u.rect(x-6,y-15,13,21,INK,6)
    for side in (-1,1):
        u.rect(x+side*11-1,y-5,3,11,INK,1)
        u.img.draw_line(x+side*10,y+5,x+side*5,y+10,color=INK,thickness=3)
    u.rect(x-5,y+9,11,3,INK)
    u.rect(x-1,y+9,3,7,INK)
    u.rect(x-6,y+15,13,2,INK)


def control(u, x, y, w, label, primary=False, icon=None):
    plaque(u,x,y,w,56,BUTTER if primary else PAPER,26)
    cx = x+w//2
    if icon:
        cx += 18
        ix = cx-text_width(label,22)//2-22
        if icon == "mic":
            mic(u,ix,y+26)
        elif icon == "heart":
            heart(u,ix,y+22,7)
        elif icon == "bag":
            u.rect(ix-7,y+12,14,11,INK,4)
            u.rect(ix-4,y+15,8,7,PAPER,2)
            u.rect(ix-15,y+18,30,21,INK,5)
            u.rect(ix-13,y+20,26,17,(191,112,66),3)
            u.rect(ix-13,y+20,26,8,BUTTER,3)
            u.rect(ix-3,y+25,6,7,INK,2)
    u.text(cx,y+26,label,22,INK,"center")


def balloon(u, cx, bottom, message):
    width = max(130, text_width(message,21)+46)
    left = max(10,min(790-width,cx-width//2))
    plaque(u,left,bottom-59,width,51,PAPER,22)
    u.circle(cx,bottom-4,7,INK)
    u.circle(cx,bottom-5,5,PAPER)
    u.text(left+width//2,bottom-35,message,21,INK,"center")


def sky_controls(u):
    u.rect(644,16,136,53,INK,26)
    u.rect(710,25,2,35,(86,108,130))
    if u.dark:
        u.circle(745,42,9,BUTTER)
        for i in range(8):
            a = i*.7854
            u.img.draw_line(745+int(13*cos(a)),42+int(13*sin(a)),
                            745+int(17*cos(a)),42+int(17*sin(a)),color=BUTTER,thickness=2)
    else:
        u.circle(744,42,15,PAPER)
        u.circle(751,36,13,INK)
    connected = online.ifconnected()
    color = MINT if connected else BUTTER if online.busy() else WHITE
    for i in range(4):
        h = 7+6*i
        u.rect(662+i*9,55-h,6,h,color if connected or online.busy() else (133,153,167),2)
    if not connected and not online.busy():
        u.img.draw_line(660,30,696,56,color=(255,126,106),thickness=3)


def time_sign(u, d):
    year, month, day, hour, minute = time.localtime()[:5]
    if year < 2024:
        minutes = d.uptime//60000
        hour, minute = minutes//60, minutes%60
        date = "点此校时"
    else:
        date = "%d月%d日  周%s" % (month,day,weekday(year,month,day))
    for x in (47,156):
        u.rect(x-2,0,5,24,INK)
        u.rect(x-1,0,2,24,BUTTER)
    u.rect(18,16,168,90,INK,19)
    for x in (47,156):
        u.circle(x,25,4,EDGE)
        u.circle(x,25,2,BUTTER)
    u.text(101,50,"%02d:%02d" % (hour,minute),39,WHITE,"center")
    u.text(101,85,date,18,BUTTER,"center")
    if d.clock.counting:
        from clocks import as_time
        u.button(18,111,168,46,as_time(d.clock.left+999),BUTTER,INK,20)


class Home:
    interval = 60

    def __init__(self, desk):
        self.desk = desk
        self.fish = Companion(desk,desk.root)
        self.drawer = self.origin = self.ripple = None
        self.tab = self.scroll = 0
        self.groups = [tuple(k for k in group if k in desk.apps) for group in GROUPS]
        extra = sorted(k for k in desk.apps if k.startswith("app_") and
                       k not in GROUPS[2] and k not in GROUPS[3])
        self.groups[3] += tuple(extra)
        self.next_chat = desk.uptime+24000
        self.say("我叫大肥鱼，摸摸我的头吧！" if desk.uptime < 1000 else "",4300)

    def say(self, message, duration=2700):
        self.words = message
        self.until = self.desk.uptime+duration

    def menu(self, name):
        self.drawer = name
        self.tab = {"games":2, "vision":1}.get(name,0)
        self.scroll = 0
        self.opened = self.desk.uptime
        self.words = ""
        self.fish.play("walk",172)
        self.desk.dirty = True

    def perform(self, name):
        self.drawer = None
        if name in ("apps","play","games","vision"):
            self.menu(name)
        elif name in ("day","night"):
            self.desk.set_theme(name=="night")
            self.fish.play("wave")
        elif name in self.desk.apps:
            self.desk.open(name)
        elif name=="wake" or any(name==item[0] for item in TRICKS):
            self.fish.play(name)
            if name=="sleep":
                self.say("戳我一下就会醒。")
        else:
            self.say("这个应用还没装好。")

    def tick(self):
        now = self.desk.uptime
        self.fish.tick(bool(self.drawer))
        if self.drawer or self.fish.press or self.fish.action=="sleep":
            self.next_chat = now+26000
        elif now >= self.next_chat and self.fish.action=="idle":
            import random
            self.next_chat = now+28000+random.getrandbits(14)
            line = getattr(self.desk,"chatter",0)
            self.say(CHATTER[line % len(CHATTER)],3700)
            self.desk.chatter = line+1
        active = self.fish.action not in ("idle","sleep") or self.fish.press
        self.interval = 36 if active or self.ripple else 75

    def _items(self):
        if self.drawer=="play":
            return TRICKS
        return [(name,self.desk.apps[name][1]) for name in self.groups[self.tab]]

    def _rows(self):
        items = self._items()
        for i, (action,label) in enumerate(items[self.scroll:self.scroll+8]):
            yield 353+i%2*202, 117+i//2*74, action, label

    def _menu_height(self):
        count = len(self._items())
        if count > 6 or (self.drawer != "play" and self.tab == 2):
            return 404
        return 330 if count > 4 else 259

    def _draw_menu(self, u):
        # Keep every text origin on the LCD while the notebook settles.
        dx = int(22*(1-ease((self.desk.uptime-self.opened)/240)))
        x = 327+dx
        items = self._items()
        games = self.drawer!="play" and self.tab==2
        height = self._menu_height()
        plaque(u,x,40,448,height,PAPER,23)
        for y in range(82,40+height-15,61):
            u.rect(x-8,y,23,8,INK,4)
            u.rect(x-7,y+1,19,4,BUTTER,2)
        if self.drawer=="play":
            u.text(x+31,79,"陪我玩",27,INK)
            u.text(x+345,80,"上一页" if self.scroll else "更多动作",18,TEAL,"right")
        else:
            for i,title in enumerate(TABS):
                left = x+20+i*90
                if i==self.tab:
                    u.rect(left,60,88,42,TEAL,19)
                u.text(left+44,80,title,19,WHITE if self.tab==i else INK,"center")
        for s in (-1,1):
            u.img.draw_line(x+398,80+s*10,x+418,80-s*10,color=INK,thickness=3)
        for left,y,_,label in self._rows():
            left += dx
            u.rect(left,y+3,190,60,(215,192,145),16)
            u.rect(left,y,190,60,(250,230,189),16)
            u.circle(left+16,y+30,4,CORAL if self.drawer=="play" else TEAL)
            u.text(left+96,y+29,label,20,INK,"center")
        if games:
            self._games(u,x)
        if len(items)>8:
            u.text(x+224,422,"<   %d / %d   >" % (self.scroll//8+1,(len(self._items())+7)//8),
                   18,INK,"center")
        elif self.drawer!="play":
            u.text(x+224,height+15,"左右滑动换一页",17,(106,93,73),"center")

    def _games(self, u, x):
        # Both illustrations are touch targets as well as the game titles.
        for i, name in enumerate(self.groups[2]):
            left = x+26+202*i
            if name=="app_gomoku":
                u.rect(left,194,190,191,(230,178,104),19)
                for j in range(9):
                    offset = 15+j*20
                    u.rect(left+offset,209,1,161,(145,92,45))
                    u.rect(left+15,194+offset,161,1,(145,92,45))
                for j, (c,r) in enumerate(((2,2),(3,2),(3,3),(4,2),(4,4),(4,3),
                                           (5,5),(6,6),(4,5),(2,3),(5,4))):
                    u.circle(left+15+20*c,209+20*r,9,INK if j%2==0 else WHITE)
            elif name=="app_snake":
                u.rect(left,194,190,191,(42,84,89),19)
                for j, (c,r) in enumerate(((2,3),(2,4),(2,5),(3,5),(4,5),(4,4),(4,3),(5,3),(6,3))):
                    u.rect(left+5+20*c,199+20*r,19,19,MINT if j<8 else BUTTER,5)
                for y in (264,274):
                    u.circle(left+138,y,2,INK)
                u.circle(left+154,269,7,(254,96,95))

    def _menu_tap(self, x, y):
        if not inside(x,y,327,40,448,self._menu_height()+4) or inside(x,y,710,45,66,69):
            self.drawer = None
            self.fish.play("walk",400)
        elif self.drawer=="play" and inside(x,y,555,51,145,60):
            self.scroll = 8-self.scroll
        elif self.drawer!="play" and inside(x,y,347,51,360,60):
            self.tab = (x-347)//90
            self.scroll = 0
        elif y>=403 and len(self._items())>8:
            last = (len(self._items())-1)//8*8
            self.scroll = max(0,min(last,self.scroll+(-8 if x<550 else 8)))
        else:
            for left,top,action,_ in self._rows():
                height = 270 if self.drawer!="play" and self.tab==2 else 64
                if inside(x,y,left,top,190,height):
                    self.perform(action)
                    return

    def draw(self, u):
        d = self.desk
        now = d.uptime
        d.background(u)
        if self.ripple:
            x,y,start = self.ripple
            t = now-start
            if t>720:
                self.ripple = None
            else:
                for i in range(12):
                    a = i*.524
                    r = 4+t//16
                    u.circle(x+int(r*cos(a)),y+int(.46*r*sin(a)),2 if t<350 else 1,WHITE)
        if not self.drawer:
            time_sign(u,d)
            sky_controls(u)
        self.fish.draw(u)
        if self.drawer:
            self._draw_menu(u)
            return
        if self.words and now<self.until and self.fish.top>124 and not self.fish.press:
            balloon(u,max(260,min(540,self.fish.x)),self.fish.top+20,self.words)
        control(u,135,404,152,"应用",False,"bag")
        control(u,306,400,188,"说话",True,"mic")
        control(u,513,404,152,"陪我玩",False,"heart")

    def tap(self, x, y):
        if not self.drawer and y<400 and not (x<190 and y<110) and self.fish.tap(x,y):
            self.words = ""
            return
        self.origin = self.last = x,y

    def move(self, x, y):
        if self.origin:
            self.last = x,y
        else:
            self.fish.move(x,y)

    def cancel_touch(self):
        self.origin = None
        if self.fish.press is not None or self.fish.pending is not None:
            self.fish.play("idle")

    def release(self):
        if not self.origin:
            self.fish.release()
            return
        x,y = self.origin
        self.origin = None
        dx,dy = self.last[0]-x,self.last[1]-y
        if abs(dx)>48 and abs(dx)>abs(dy):
            if not self.drawer and dx<0:
                self.menu("apps")
            elif self.drawer=="play":
                self.scroll = 8-self.scroll
            elif self.drawer:
                self.tab = (self.tab+(1 if dx<0 else -1)) % len(TABS)
                self.scroll = 0
            return
        if max(abs(dx),abs(dy))>17:
            return
        d = self.desk
        if self.drawer:
            self._menu_tap(x,y)
        elif inside(x,y,8,8,188,101):
            d.open("date" if time.localtime()[0]<2024 else "clock")
        elif d.clock.counting and inside(x,y,15,110,175,52):
            d.clock.tab = 1
            d.open("clock")
        elif inside(x,y,640,8,74,70):
            d.open("wifi")
        elif inside(x,y,714,8,84,70):
            d.set_theme(not d.ui.dark)
        elif inside(x,y,125,398,170,75):
            self.menu("apps")
        elif inside(x,y,298,395,204,80):
            d.open("assistant",True)
        elif inside(x,y,505,398,170,75):
            self.menu("play")
        elif 235<=y<=390 and self.fish.action!="sleep":
            self.ripple = (x,y,d.uptime)
            self.fish.play("walk",max(LEFT,min(RIGHT,x)))
