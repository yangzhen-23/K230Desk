"""Replay the actual desktop and assistant on a PC with simulated replies."""
from functools import lru_cache
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE/"board"), str(BASE/"board/apps")]
import desktop
import pier
desktop.ROOT = str(BASE/"board")


@lru_cache(maxsize=32)
def font_at(size):
    font = os.environ.get("K230DESK_FONT")
    if not font:
        fonts = Path("C:/Windows/Fonts")
        font = next(fonts.glob("SourceHanSansSC-Normal*.otf"), fonts / "msyh.ttc")
    return ImageFont.truetype(str(font), size)


def load_image(path, *args):
    if args:
        return Screen()
    return SimpleNamespace(to_rgb565=lambda: Image.open(path).convert("RGB"))


class Screen:
    def __init__(self):
        self.frame = Image.new("RGB", (800,480))
        self.draw = ImageDraw.Draw(self.frame)

    def draw_image(self, other, x, y, roi=None, alpha=256):
        if isinstance(other,Screen):
            other = other.frame
        if roi:
            a,b,w,h = roi
            other = other.crop((a,b,a+w,b+h))
        if alpha < 256:
            other = Image.blend(self.frame,other,alpha/256)
        self.frame.paste(other, (x,y))

    def draw_line(self,x,y,x1,y1,color,thickness=1):
        self.draw.line((x,y,x1,y1),fill=color,width=thickness)

    def draw_circle(self, x,y,r,color,fill=True):
        self.draw.ellipse((x-r,y-r,x+r,y+r),fill=color)

    def draw_rectangle(self,x,y,w,h,color,fill=True):
        self.draw.rectangle((x,y,x+w-1,y+h-1),fill=color)

    def draw_string_advanced(self,x,y,size,text,color):
        font = font_at(size)
        self.draw.text((x,y+round(size*0.56)),text,anchor="lm",font=font,fill=color)


def preview():
    pier.time = SimpleNamespace(localtime=lambda: (2026,12,26,7,12,0))
    desktop.online.ifconnected = lambda: True
    screen = Screen()
    sys.modules['image'] = SimpleNamespace(Image=load_image,RGB565=1)
    desk = desktop.Desk(screen)
    out = BASE / "preview"
    out.mkdir(exist_ok=True)
    def snapshot(name):
        desk.draw()
        screen.frame.save(out/(name+".jpg"),quality=95,subsampling=0)

    def tap(x,y):
        desk.touch("tap",x,y)
        desk.touch("release",x,y)

    desk.step(535)
    snapshot("home")
    desk.ui.theme(True)
    desk.load_paper()
    desk.step(4000)
    snapshot("night")
    desk.page.menu("vision")
    desk.step(1500)
    snapshot("vision")
    desk.page.menu("games")
    desk.step(850)
    snapshot("games")
    desk.page.menu("play")
    desk.step(900)
    snapshot("play")
    for name in ("app_gomoku","app_snake","translate"):
        desk.open(name)
        snapshot(name)
    desk.home()
    desk.page.say("听说你在找我？",3000)
    frames = []
    for i in range(214):
        if i == 6:
            tap(400,255)
        if i == 52:
            desk.touch("tap",400,255)
        if 52 < i <= 60:
            desk.touch("move",400-(i-52)*24,255-(i-52)*14)
        if i == 61:
            desk.touch("release",0,0)
        if i == 87:
            desk.page.menu("play")
        if i == 105:
            tap(610,76)
        if i == 114:
            tap(448,147)
        if i == 150:
            desk.open("assistant")
        if i == 163:
            desk.page.question="大海为什么是蓝色的？"
            desk.page.show(desk.page.question,"你说")
        if i == 176:
            desk.page.fish.play("think")
            desk.page.pending=[]
            desk.page.show("让我想一想…","大肥鱼")
        if i == 193:
            desk.page.pending=[("阳光照进海水时，红光很快被吸收，蓝光能传播得更远。部分蓝光散射回你的眼睛，海面就呈现出蓝色。","")]
        desk.step(90)
        desk.draw()
        if i in (27,72,140,155,170,206):
            snapshot({27:"wave",72:"toss",140:"bubbles",155:"ocean",170:"question",206:"answer"}[i])
        frames.append(screen.frame.copy())
    frames[0].save(out/"whale.gif",save_all=True,append_images=frames[1:],loop=0,duration=90)


if __name__ == "__main__":
    preview()
