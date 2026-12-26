"""Build the Desk UI artwork offline. Run on PC with Python, Pillow, NumPy."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
from layout import DOCK_X, PANEL, GRID, LABELS
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[1] / "board"
S = 3
W, H = 800*S, 480*S
FONTS = Path("C:/Windows/Fonts")


def font(name, size):
    return ImageFont.truetype(str(FONTS/name), size*S)


def box(*args):
    return tuple(round(n*S) for n in args)


def hexrgb(color):
    return bytes.fromhex(color.lstrip("#"))


def gradient(size, stops):
    positions, colors = zip(*stops)
    colors = [hexrgb(c) for c in colors]
    ramp = np.array([np.interp(np.arange(size[1])/S, positions, row)
                     for row in zip(*colors)], np.uint8).T
    return Image.fromarray(ramp[:, None, :]).resize(size)


def landscape(night):
    rng = random.Random(654)
    sky = [(0,"111441"),(98,"383480"),(175,"7952aa"),(215,"bf7aa3"),(260,"fdad9e")] if night else [
        (0,"21539a"),(76,"468ac4"),(148,"81b9dc"),(185,"ecc1bd"),(221,"ffb68d"),(263,"ffdcaa")]
    canvas = gradient((W,H), sky)
    x0, y0 = 554, 171
    y,x = np.ogrid[:H,:W]
    radius = np.hypot((x/S-x0)*.64,(y/S-y0))
    glow = np.exp(-(radius/98)**2)*(.18 if night else .63)
    upper = np.asarray(canvas).astype(float)
    for c,col in enumerate((180,177,255) if night else (255,202,150)):
        upper[:,:,c] += (col-upper[:,:,c])*glow
    canvas = Image.fromarray(upper.astype(np.uint8))
    d = ImageDraw.Draw(canvas,"RGBA")
    if night:
        for _ in range(480):
            x,y = rng.randrange(W),rng.randrange(204*S)
            r = rng.choice([1,1,1,2,2,3])
            d.ellipse((x-r,y-r,x+r,y+r),(232,244,255,rng.randrange(45,210)))
    for _ in range(70):
        x,y = rng.randrange(-200,800),rng.randrange(120,220)
        ln = rng.randrange(36,262)
        d.ellipse(box(x,y,x+ln,y+rng.random()*3), (255,222,202,rng.randrange(8,35)))
    radius = 22 if night else 32
    for r,alpha in [(radius+20,10),(radius+11,15),(radius+4,24),(radius,255)]:
        d.ellipse(box(x0-r,y0-r,x0+r,y0+r),(244,245,255,alpha) if night else (255,251,222,alpha))
    horizon = 264
    ranges = [
        [(0,158),(132,180),(236,212),(312,202),(356,211),(414,180),(439,198),(476,192),(548,224),(628,178),(681,201),(745,175),(800,170)],
        [(0,160),(156,188),(268,226),(352,219),(426,231),(502,209),(556,232),(647,208),(718,160),(800,119)],
        [(0,174),(120,205),(241,247),(341,238),(415,247),(558,248),(661,215),(733,192),(800,160)],
        [(0,206),(63,220),(128,238),(236,256),(345,268),(562,266),(670,247),(764,217),(800,198)],
        [(0,220),(66,242),(128,255),(197,264),(630,268),(720,253),(800,233)]]
    palette = ["#a684c1","#705caa","#48458d","#292d69","#141d4d"] if night else [
        "#e29f99","#9b89ad","#536e9d","#285785","#0e3961"]
    for i, (knots,col) in enumerate(zip(ranges,palette)):
        xs,ys = zip(*knots)
        heights = np.interp(np.arange(W)/S,xs,ys)
        for detail in [40,14,5,2]:
            steps=800//detail
            values = [rng.uniform(-1,1)*detail**.63*.6 for _ in range(steps+1)]
            heights += np.interp(np.arange(W),np.linspace(0,W,steps+1),values)
        points = [(x,int(h*S)) for x,h in enumerate(heights)]
        d.polygon(points+[(W,H),(0,H)],col)
        if i in (1,2):
            # Long slopes catch the last light on one edge.
            for x1 in (687,729,751,782):
                k=x1*S
                d.polygon([points[k],points[k-42],box(x1-46,heights[k]+32)], (255,196,201,36))
        if i>=2:
            for px,py in points[::2]:
                h = rng.uniform(0, (i-1)**2*.96) * S
                d.polygon([(px-h*.22,py+2),(px,py-h),(px+h*.22,py+2)],col)
    # The lake reflects the same ridges. Wave displacement grows towards the viewer.
    a = np.array(canvas)
    for py in range(horizon*S,H):
        v = (py-horizon*S)/S
        intensity = 0.75 * math.exp(-v/105)
        sample = max(0, int((horizon-v*.79+rng.uniform(-.8,.8))*S))
        dx = int(rng.gauss(0,2+v*.11)*S)
        ref = np.roll(a[sample].astype(float),dx,axis=0)
        base = (11,16,52) if night else (12,48,94)
        a[py] = (ref*intensity + np.array(base)*(1-intensity)).astype(np.uint8)
    y,x = np.ogrid[:H,:W]
    shade = (.34 if not night else .12)*np.exp(-((x/S-72)/290)**2-((y/S-169)/103)**2)
    a=(a*(1-shade[...,None])).astype(np.uint8)
    canvas = Image.fromarray(a)
    d = ImageDraw.Draw(canvas,"RGBA")
    for _ in range(360):
        x,y = rng.uniform(0,800),rng.uniform(265,410)
        d.line(box(x,y,x+rng.uniform(8,112),y),(139,187,255,rng.randrange(8,35)),rng.randint(1,3))
    for _ in range(148):
        x,y = rng.gauss(x0,18),rng.uniform(265,366)
        d.line(box(x,y,x+rng.uniform(1,14),y),(255,222,189,int((365-y)*rng.random()*1.7)),rng.randint(1,3))
    for x,y,k in [(401,137,1),(419,127,.65),(434,133,.53),(386,144,.48)]:
        d.line(box(x-k*6,y-k*2,x-k*2,y-k*1.6,x,y,x+k*1.8,y-k*2.6,x+k*5,y-k*4),(32,53,92,217),round(k*4))
    return canvas


def icon(i):
    colors = [("f0f1f6","aeb3bf"),("ffffff","faf8ff"),("20e3c0","008796"),
              ("23222a","050509"),("4a4c59","131622"),("ffc161","ff642f"),("e0e3eb","8c97a7")]
    colors.extend([("ffb338","ff6500"),("50d7ff","0760e2"),("476aff","6d28d2")])
    colors.extend([("ba83ff","6034df"),("48e797","079664"),("53caff","2254df"),
                   ("ff997c","f63457"),("23cefb","0065ea"),("303d55","101728")])
    colors.extend([("ffdc94","dc8438"), ("32d7bf","087786")])
    tile = gradient((68*S,68*S),[(0,colors[i][0]),(68,colors[i][1])])
    d = ImageDraw.Draw(tile, "RGBA")
    def disk(x,y,r,c):
        d.ellipse(box(x-r,y-r,x+r,y+r),c)
    def line(points,c="white",w=2):
        d.line(box(*points),c,round(w*S),joint="curve")
    def rect(x,y,w,h,r,c):
        d.rounded_rectangle(box(x,y,x+w,y+h),r*S,c)
    def radial(angle,r):
        return (34+math.cos(angle)*r,34+math.sin(angle)*r)
    def arc(x,y,r,start,end,c,w):
        outer = r+w/2
        d.arc(box(x-outer,y-outer,x+outer,y+outer),start,end,c,round(w*S))
        for a in (math.radians(start),math.radians(end)):
            disk(x+math.cos(a)*r,y+math.sin(a)*r,w/2,c)
    if i==0:
        rect(10,21,48,32,7,"#262732")
        rect(23,16,22,13,4,"#262732")
        for radius,col in [(13,"#9399a5"),(11,"#111623"),(7,"#19365d"),(5,"#0d1421")]:
            disk(34,36,radius,col)
        disk(36,33,2,"#6fb0de")
        disk(51,26,2,"#ffe78a")
    if i==1:
        for k,c in enumerate(["ff9b10","ffdd00","90cd26","12bd81","27a7ef","8061dc","fb4a88","ff512a"]):
            petal=Image.new("RGBA",tile.size)
            ImageDraw.Draw(petal).rounded_rectangle(box(26,6,42,33),8*S,tuple(hexrgb(c))+(188,))
            petal=petal.rotate(-45*k,resample=Image.Resampling.BICUBIC)
            tile.paste(petal,(0,0),petal)
        disk(34,34,3,"#ffffff")
    if i==2:
        for x,y,a,b in [(15,15,1,1),(53,15,-1,1),(15,53,1,-1),(53,53,-1,-1)]:
            line((x+a*10,y,x,y,x,y+b*10),w=3)
            if a+b>=0:
                rect(x+6*a-(10 if a<0 else 0),y+6*b-(10 if b<0 else 0),10,10,2,"white")
        for x,y in ((37,37),(41,41),(45,37),(45,45),(37,45)):
            rect(x,y,4,4,.5,"white")
        rect(11,32.5,46,3,1.5,"#d6fff6")
    if i==3:
        disk(34,34,29,"white")
        for tick in range(60):
            a=tick*math.pi/30
            main=tick%5==0
            line((*radial(a,22 if main else 24.5),*radial(a,27)),"#1a1d23" if main else "#898990",1.55 if main else .7)
        line((23,23,34,34,50,21),"#161824",3)
        line((32,30,44,54),"#ff8314",1.5)
        disk(34,34,2.6,"#ff8314")
    if i==4:
        for j in range(4):
            x,y = 21+26*(j%2),21+26*(j//2)
            disk(x,y,11.5,("#80828c","#ff9d10","#80828c","#ff9d10")[j])
            if j==2:
                line((x-4,y-4,x+4,y+4),w=2)
                line((x+4,y-4,x-4,y+4),w=2)
            else:
                line((x-6,y-2*(j==3),x+6,y-2*(j==3)),w=2)
                if not j: line((x,y-6,x,y+6),w=2)
                if j==3: line((x-6,y+3,x+6,y+3),w=2)
    if i==5:
        d.arc(box(10,39,49,55),40,320,"#ffe093",3*S)
        d.polygon([box(19,48),box(22,37),box(45,14),box(54,23),box(31,46)],"white")
        line((40,18,50,28),"#ff973a",2.5)
        line((22,36,32,46),"#ff973a",2.2)
        disk(20,47,1.8,"white")
    if i==6:
        for rad,col in ((29,"#515c6d"),(26,"#283143"),(24,"#adb9c7"),(21,"#323c49")):
            disk(34,34,rad,col)
        for tick in range(24):
            a=tick*math.pi/12
            line((*radial(a,17),*radial(a,25)),"#eceef2",2.3)
        disk(34,34,17.5,"#eff1f6")
        disk(34,34,14,"#626e80")
        disk(34,34,10.5,"#232936")
        disk(34,34,8,"#afbbc9")
    if i==7:
        for start,stop in [(12,32),(36,56)]:
            shift = 0 if start==12 else 4
            d.polygon([box(start,15+shift),box(stop,19-shift),box(stop,52-shift),box(start,48+shift)],"white")
        line((34,22,34,52),"#ffdc9a",1)
    if i==8:
        for x,y,a,b in [(13,15,1,1),(55,15,-1,1),(13,53,1,-1),(55,53,-1,-1)]:
            line((x+a*10,y,x,y,x,y+b*10),w=3)
        for yy,length in [(25,26),(33,26),(41,17)]:
            rect(21,yy,length,3,1.5,"white")
        line((9,37,59,37),"#63f8ff",1)
    if i==9:
        rect(9,11,32,33,8,"white")
        d.text(box(25,25),"A",font=font("segoeuib.ttf",23),anchor="mm",fill="#4956dc")
        rect(28,28,31,30,7,"#71f4db")
        d.text(box(44,42),"文",font=font("msyhbd.ttc",20),anchor="mm",fill="#242372")
    if i==10:
        # Three separated faces keep the cube legible in RGB565.
        for points, color in [
            ([(34,10),(53,20),(34,30),(15,20)],"white"),
            ([(13,23),(32,33),(32,56),(13,45)],"#e9deff"),
            ([(36,33),(55,23),(55,45),(36,56)],"#a9f8fc")]:
            d.polygon([box(*p) for p in points],color)
        for x,y,r in ((54,12,5),(12,52,3)):
            d.polygon([box(x+a*r,y+b*r) for a,b in (
                (0,-1),(.3,-.3),(1,0),(.3,.3),(0,1),(-.3,.3),(-1,0),(-.3,-.3))],"white")
    if i==11:
        for x,y,a,b in ((12,12,1,1),(56,12,-1,1),(12,56,1,-1),(56,56,-1,-1)):
            line((x+11*a,y,x+4*a,y,x,y+4*b,x,y+11*b),w=3.5)
            for xx,yy in ((x+11*a,y),(x,y+11*b)):
                disk(xx,yy,1.7,"white")
        d.ellipse(box(19,19,49,49),outline="white",width=3*S)
        disk(34,34,6,"#eaffbd")
        for k in range(4):
            line((*radial(k*math.pi/2,12),*radial(k*math.pi/2,19)),w=2.5)
    if i==12:
        d.rounded_rectangle(box(12,11,56,57),radius=16*S,outline="white",width=3*S)
        for x in (23,45):
            rect(x-1.9,23,3.8,8,1.9,"white")
        line((34,25,34,35,31,36),"#d2fafa",2.8)
        arc(34,34,13,47,133,"white",3)
    if i==13:
        # Round fingertips of different lengths, a separate thumb and a curved palm.
        for x,y in ((21,15),(30,8),(39,12),(48,20)):
            rect(x,y,7,31,3.5,"white")
        disk(38,42,17,"white")
        rect(21,32,34,14,3,"white")
        line((14,32,30,51),w=9)
        disk(14,32,4.5,"white")
        arc(28,51,12,273,341,"#ff9b96",2.2)
    if i==14:
        for r in (37,26,15):
            arc(34,52,r,227,313,"white",6)
        disk(34,51,4.8,"white")
    if i==15:
        arc(34,34,24,132,340,"#58f5d2",3.5)
        arc(34,34,24,0,111,"#3986fa",3.5)
        rect(16,32,16,4,2,"#58f5d2")
        rect(22,26,4,16,2,"#58f5d2")
        d.text(box(42,32),"1",font=font("segoeuib.ttf",30),anchor="mm",fill="white")
    if i==16:
        for t in (14,34,54):
            line((t,8,t,60),(94,46,19,126),1.5)
            line((8,t,60,t),(94,46,19,126),1.5)
        for x,y,base,top,gloss in ((24,22,"#171a2b","#303444","#67768b"),
                                   (43,43,"#b4baca","#f4f6ff","#ffffff")):
            disk(x,y+2,14,(96,37,12,100))
            disk(x,y,14,base)
            disk(x,y-2,12,top)
            disk(x-3,y-6,3,gloss)
    if i==17:
        for t in range(2):
            line((14,48,31,48,31,24,46,24),("#06797f","#cbff83")[t],14-2*t)
            for x,y in ((14,48),(31,48),(31,24)):
                disk(x,y,7-t,("#06797f","#cbff83")[t])
        rect(37,14,21,20,8,"#eaff98")
        for y in (20,28):
            disk(51,y,2,"#143b46")
        disk(50,48,7,"#ff6662")
        disk(48,46,2,"#ffd5ae")
    y,x = np.ogrid[-1:1:complex(68*S),-1:1:complex(68*S)]
    mask = Image.fromarray(((x**4+y**4)<=1).astype(np.uint8)*255)
    tile.putalpha(mask)
    return tile


def glass(canvas,coords,r,shade):
    x,y,x1,y1 = box(*coords)
    bounds=(x,y,x1,y1)
    mask=Image.new("L",canvas.size)
    ImageDraw.Draw(mask).rounded_rectangle(bounds,radius=r*S,fill=255)
    blur=canvas.filter(ImageFilter.GaussianBlur(14*S))
    ImageDraw.Draw(blur,"RGBA").rectangle(bounds,shade)
    canvas.paste(blur,(0,0),mask)
    ImageDraw.Draw(canvas,"RGBA").rounded_rectangle(bounds,radius=r*S,outline=(255,255,255,120),width=3)


def place_icon(bg,cx,cy,half,index,label):
    tile = icon(index)
    if half != 34:
        tile = tile.resize((2*half*S,2*half*S),Image.Resampling.LANCZOS)
    shadow = Image.new("L",bg.size)
    shadow.paste(tile.getchannel("A"),box(cx-half,cy-half+4))
    shadow = shadow.filter(ImageFilter.GaussianBlur(4*S)).point(lambda p:p*.28)
    bg.paste((0,12,51),(0,0,W,H),shadow)
    bg.paste(tile,box(cx-half,cy-half),tile)
    ImageDraw.Draw(bg,"RGBA").text(box(cx,cy+half+16),label,anchor="mm",font=font("msyh.ttc",17),fill="white")


def build(night):
    bg=landscape(night)
    glass(bg,(179,334,621,460),35,(192,222,255,51 if night else 73))
    glass(bg,PANEL,32,(22,28,74,79 if night else 115))
    d=ImageDraw.Draw(bg,"RGBA")
    # Interlocking Y and Z with a shared shoulder.
    d.polygon([box(x,y) for x,y in ((31,27),(40,27),(45,38),(56,27),(66,27),(48,45),(45,57),(37,57),(40,44))],"white")
    d.polygon([box(x,y) for x,y in ((69,27),(89,27),(87,33),(65,50),(83,50),(81,57),(50,57),(52,51),(74,34),(62,34))],"#acf3ff")
    name="night" if night else "dawn"
    for cx,index,label in zip(DOCK_X,(0,7,3,6),LABELS[:4]):
        place_icon(bg,cx,385,34,index,label)
    bg.resize((800,480),Image.Resampling.LANCZOS).save(OUT/(name+".jpg"),quality=97,subsampling=0)
    pages = (
        ("_grid", (1,2,8,9,4,5), LABELS[4:]),
        ("_ai", (10,11,12,13,14,15), ("物体识别","物体检测","人脸识别","手部识别","Wi-Fi","计数器")),
        ("_games", (16,17), ("五子棋","贪吃蛇")),
    )
    for suffix,icons,labels in pages:
        page = bg.copy()
        for (cx,cy),index,label in zip(GRID,icons,labels):
            place_icon(page,cx,cy,29,index,label)
        page.crop(box(376,78,760,286)).resize((384,208),Image.Resampling.LANCZOS).save(
            OUT/(name+suffix+".jpg"), quality=97, subsampling=0)


if __name__=="__main__":
    for dark in (False,True):
        build(dark)
