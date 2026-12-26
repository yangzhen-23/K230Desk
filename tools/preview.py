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
    desktop.time = SimpleNamespace(localtime=lambda: (2026,12,26,7,12,0))
    desktop.online.ifconnected = lambda: True
    screen = Screen()
    sys.modules['image'] = SimpleNamespace(Image=load_image,RGB565=1)
    desk = desktop.Desk(screen)
    out = BASE / "preview"
    out.mkdir(exist_ok=True)
    desk.step(390)
    for dark,name in ((True,"night"),(False,"home")):
        desk.ui.theme(dark)
        desk.load_paper()
        for index in range(desk.page.count):
            desk.index = index
            desk.draw()
            screen.frame.save(out/(name+("" if index==0 else "_"+str(index+1))+".jpg"),
                              subsampling=0,quality=96)


    def snapshot(name):
        desk.draw()
        screen.frame.save(out/(name+".jpg"),quality=95,subsampling=0)

    for name in ("app_gomoku","app_snake","translate"):
        desk.open(name)
        if name=="app_gomoku":
            for x,y in ((232,268),(257,268),(257,243)):
                desk.touch("tap",x,y)
                desk.touch("release",0,0)
                desk.step(300)
                desk.draw()
        snapshot(name)
    desk.home()
    desk.index = 0
    frames = []
    for i in range(126):
        if i in (3,43,46):
            desk.touch("tap",90,425)
            desk.touch("release",0,0)
        if i == 94:
            desk.page.show("大海为什么是蓝色的？","你说")
            desk.page.question = "大海为什么是蓝色的？"
        if i == 104:
            desk.page.pending = [("阳光照进海水时，红光很快被吸收，蓝光能传播得更远。部分蓝光散射回你的眼睛，海面就呈现出蓝色。","")]
        if i == 114:
            desk.touch("tap",710,35)
        desk.step(80)
        desk.draw()
        if i in (18,91,100,110,121):
            snapshot({18:"wave",91:"ocean",100:"question",110:"answer",121:"starlight"}[i])
        frames.append(screen.frame.copy())
    frames[0].save(out/"whale.gif",save_all=True,append_images=frames[1:],loop=0,duration=80)


if __name__ == "__main__":
    preview()
