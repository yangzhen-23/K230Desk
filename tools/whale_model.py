"""Offline, articulated mesh animation for the 800x480 RGB565 display."""
from pathlib import Path
from math import pi, sin, cos, sqrt
import sys

import numpy as np
from numba import njit
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
W, H, SS = 192, 232, 3
NAVY, BLUE, SILK = "31366c", "536cbf", "f7f4ff"
INK, SKIN, GOLD = "231c3f", "ffdfd4", "ffd380"


@njit
def raster(points, colors, rgb, depth):
    """Orthographic z-buffer with Gouraud shading on a parametric grid."""
    for i in range(points.shape[0]-1):
        for j in range(points.shape[1]-1):
            for k in range(2):
                p = points[i+k, j+k]
                a = points[i+1, j]
                b = points[i, j+1]
                dx, dy = a[0]-p[0], a[1]-p[1]
                ex, ey = b[0]-p[0], b[1]-p[1]
                det = dx*ey-dy*ex
                if abs(det) < 1.e-7:
                    continue
                x0 = max(0, int(min(p[0], a[0], b[0])))
                x1 = min(depth.shape[1], int(max(p[0], a[0], b[0]))+1)
                y0 = max(0, int(min(p[1], a[1], b[1])))
                y1 = min(depth.shape[0], int(max(p[1], a[1], b[1]))+1)
                for y in range(y0, y1):
                    for x in range(x0, x1):
                        u = ((x-p[0])*ey-(y-p[1])*ex)/det
                        v = ((y-p[1])*dx-(x-p[0])*dy)/det
                        w = 1-u-v
                        if min(u, v, w) < -1.e-5:
                            continue
                        z = w*p[2]+u*a[2]+v*b[2]
                        if z > depth[y,x]:
                            depth[y,x] = z
                            for c in range(3):
                                rgb[y,x,c] = w*colors[i+k,j+k,c]+u*colors[i+1,j,c]+v*colors[i,j+1,c]


def color(s):
    return np.array(tuple(bytes.fromhex(s)),float)


def smooth(knots, n):
    pts = np.array([knots[0], *knots, knots[-1]],float)
    t = np.linspace(0,len(knots)-1.00001,n)
    i = t.astype(int)
    u = (t-i)[:,None]
    a,b,c,d = (pts[i+j] for j in range(4))
    return b+.5*u*((c-a)+u*((2*a-5*b+4*c-d)+u*(3*(b-c)+d-a)))


class Model:
    def __init__(self, yaw=0, nod=0, roll=0, blink=0, wave=0, step=0, sway=0, happy=False, wink=False):
        self.depth = np.full((H*SS,W*SS),-1000.)
        self.rgb = np.zeros((H*SS,W*SS,3),np.uint8)
        self.yaw, self.nod, self.roll = yaw, nod, roll
        self.blink, self.wave, self.step, self.sway = blink, wave, step, sway
        self.happy, self.wink = happy, wink
        self.head = False
        self.dress()
        self.head = True
        self.hair()
        self.face()
        self.crown()

    def mesh(self, xyz, paint, gloss=0, soft=False):
        x,y,z = np.moveaxis(xyz,-1,0)
        if self.head:
            y = y-82
            y,z = cos(self.nod)*y-sin(self.nod)*z, sin(self.nod)*y+cos(self.nod)*z
            x,y = cos(self.roll)*x-sin(self.roll)*y, sin(self.roll)*x+cos(self.roll)*y+82
        angle = self.yaw*(1 if self.head else .82)
        x,z = cos(angle)*x+sin(angle)*z, cos(angle)*z-sin(angle)*x
        mesh = np.stack((x,y,z),axis=-1)
        normals = np.cross(np.gradient(mesh,axis=0),np.gradient(mesh,axis=1))
        normals /= np.maximum(np.linalg.norm(normals,axis=2,keepdims=True),1.e-7)
        normals *= np.where(normals[:,:,2:]<0,-1.,1.)
        light = normals @ [-.44,-.66,.61]
        shine = np.maximum(0,normals @ [-.24,-.36,.901])**18
        rim = (1-normals[:,:,2])**3
        base = color(paint) if isinstance(paint,str) else paint
        light = (.90+.14*light) if soft else (.76+.31*light)
        shade = base*light[:,:,None] + (shine*gloss)[:,:,None]
        shade += rim[:,:,None]*np.array([6,14,27])
        pixels = np.clip(shade,0,255)
        mesh[:,:,0] = (W/2+1.115*x)*SS
        mesh[:,:,1] = (4+1.115*y)*SS
        raster(mesh,pixels,self.rgb,self.depth)

    def orb(self, p, r, paint, gloss=0, soft=False, n=18):
        u,v = np.mgrid[0:pi:n*1j,0:2*pi:(n*2)*1j]
        uv = np.stack((np.sin(u)*np.sin(v),np.cos(u),np.sin(u)*np.cos(v)),axis=2)
        self.mesh(uv*r+p,paint,gloss,soft)

    def lock(self, knots, paint, gloss=0, end=None, thin=1):
        """Sweep tapered elliptical cross sections along a curved strand."""
        line = smooth(knots, max(12,6*len(knots)))
        path = line[:,:3]
        radius = np.maximum(.04,line[:,3:])
        tangent = np.gradient(path,axis=0)
        tangent /= np.maximum(.0001,np.linalg.norm(tangent,axis=1,keepdims=True))
        up = [0,0,1] if np.max(abs(tangent[:,2]))<.999 else [0,1,0]
        side = np.cross(tangent,up)
        side /= np.maximum(.0001,np.linalg.norm(side,axis=1,keepdims=True))
        front = np.cross(side,tangent)
        t = np.linspace(0,2*pi,19)
        uv = path[:,None,:]+radius[:,None,:]*(side[:,None,:]*np.cos(t)[None,:,None]
                                              +thin*front[:,None,:]*np.sin(t)[None,:,None])
        if end:
            paint = np.linspace(color(paint),color(end),len(line))[:,None,:]
        self.mesh(uv,paint,gloss)

    def bow(self,x,y,z,k=1,paint="58b3f3"):
        for s in (-1,1):
            self.lock([(x,y,z,.7*k),(x+s*5*k,y-1*k,z,4*k),(x+s*8*k,y-2*k,z,5*k),
                       (x+s*9*k,y-2*k,z,.1)],paint,28,thin=.52)
            self.lock([(x,y,z-1,1),(x+s*3*k,y+4*k,z-1,2.5*k),
                       (x+s*6*k,y+8*k,z-1,1.5*k)],paint,thin=.5)
        self.orb((x,y,z+2),(2*k,2.6*k,1.9*k),GOLD,55)

    def hair(self):
        wind = self.sway
        self.orb((0,70,-6),(54,49,44),"425698",35,n=38)
        self.orb((0,108,-20),(57,63,35),"354583",20,n=33)
        for s in (-1,1):
            def strand(knots, tint, end, shine=30):
                self.lock([(s*x+wind*max(0,(y-78)/10),y,z,r) for x,y,z,r in knots],
                          tint,shine,end)
            strand([(24,48,-27,11),(40,84,-26,22),(46,116,-15,19),(58,148,-9,14),
                    (68,151,-2,6),(74,146,0,.1)],"394685","759de5")
            strand([(27,63,-21,15),(31,96,-24,21),(37,135,-13,19),(34,158,-9,14),
                    (48,171,-3,7),(61,162,3,.1)],"374882","5c83cd")
            strand([(42,76,-17,4),(56,102,-12,6),(69,123,-7,3),(65,137,2,.2)],"35427e","6686c9")
            strand([(36,66,1,11),(46,96,2,13),(38,118,11,9),(31,131,20,6),
                    (39,137,23,.1)],"334587","7bb4ff")
            strand([(7,29,8,8),(32,46,23,21),(45,69,17,12),(44,91,18,11),
                    (36,108,23,6),(30,109,26,.1)],"5267b7","354684")
            # Paired side-swept bangs curl outward above the eyes.
            strand([(2,29,14,3),(18,39,30,13),(29,56,36,11),
                    (35,74,35,7),(40,83,33,.1)],"5264a9","465aa1")
            for j in range(3):
                strand([(42,75+j,1,3),(53+j*2,84,2,7-j),(65+j*2,91-j*2,4,4),
                        (70+j*2,88-j,4,.3)],SILK,"d2e4ff",10)
            strand([(43,71,2,5),(54,79,4,9),(65,85,6,5),(74,85,6,.1)],"33417a","263363")
        # Forelock and the little curling tuft.
        self.lock([(-3,30,11,4),(-6,38,31,13),(-8,54,43,14),(-5,72,45,10),
                   (2,84,43,4),(8,86,42,.1)],"5569b9",43,"4b60ac",.65)
        self.lock([(0,28,1,1),(0,12,4,2.2),(-10,7,6,2.8),(-25,13,6,2.3),
                   (-31+wind,23,6,.15)],"394687",25,"7399ec")

    def crown(self):
        # Curved headband follows the scalp.
        for i,angle in enumerate(np.linspace(-1.41,1.41,17)):
            x,y,z = (55*sin(angle),70-50*cos(angle),21)
            self.orb((x,y,z),(7,7,6),SILK,12,n=12)
            self.orb((x,y,z+4),(4,4,4),"fffaff",13,n=10)
            if i%2 == 0:
                self.orb((x,y,z+8),(1.5,1.5,1.5),GOLD,18,n=7)
        for s in (-1,1):
            self.bow(50*s,68,35,.87)

    def face(self):
        self.orb((0,76,9),(44,37,33),SKIN,4,True,n=44)

        def front(x,y):
            return 9+33*np.sqrt(np.maximum(.001,1-(x/44)**2-((y-76)/37)**2))

        def oval(cx,cy,w,h,offset,tint):
            u,v = np.mgrid[0:1:12j,0:2*pi:36j]
            x,y = cx+u*np.cos(v)*w,cy+u*np.sin(v)*h
            self.mesh(np.stack((x,y,front(x,y)+offset),axis=2),
                      tint(y) if callable(tint) else tint,soft=True)

        def stroke(knots,tint,offset=1.1):
            self.lock([(x,y,front(x,y)+offset,r) for x,y,r in knots],tint,thin=.42)

        for s in (-1,1):
            x = 18*s
            oval(x*1.33,98,6.5,2.4,.3,"ffb2b5")
            stroke([(s*11,68,.25),(s*20,65,1.12),(s*27,67,.2)],"463462")
            if self.blink>.88 or (self.wink and s==1):
                stroke([(s*10,91,.5),(s*18,87,1.7),(s*27,91,.7),(s*29,89,.05)],INK)
                continue
            h = 9.7*(1-self.blink)
            y = 89
            oval(x,y,9.6,h,.55,"fff7fc")
            oval(x,y,7.9,h,.83,INK)
            def iris(yy):
                f = np.clip((yy-y+.82*h)/(1.65*h),0,1)[:,:,None]
                return color("141957")+(color("72edff")-color("141957"))*f**1.45
            oval(x,y,7.1,h*.93,1.05,iris)
            oval(x,y-.16*h,3.3,h*.59,1.25,"192357")
            oval(x-2.8,y-.47*h,2.35,h*.226,1.55,"ffffff")
            oval(x+3.8,y+.17*h,1.02,h*.12,1.6,"ecfdff")
            oval(x+.6,y+.63*h,3.6,h*.17,1.55,"9cf2ff")
            stroke([(s*8.5,y-h*.24,.2),(s*12,y-h*.86,1.16),
                    (s*19,y-h,1.8),(s*26,y-h*.7,1.6),(s*29,y-h,.1)],INK,1.85)
        if self.happy:
            oval(0,101,3.4,3.6,.45,"853752")
            oval(0,102.4,2.75,1.86,.7,"ff8c9b")
        else:
            stroke([(-3,100,.36),(-.3,101,.63),(3,100,.36)],"773b59")

    def dress(self):
        step, wave = self.step, self.wave
        for s in (-1,1):
            foot = 193-5*max(0,s*step)
            z = s*step*15
            self.lock([(10*s,168,0,7),(11*s,181,z/2,6.5),(12*s,foot,z,6)],SILK)
            self.orb((12*s,foot,3+z),(8.1,6.5,11),"242346",35)
            self.orb((12*s,foot-3,10+z),(5,2,3),SILK)
        # Fishtail with two lobes just above the flounce.
        for d in (-1,1):
            self.lock([(29,173,5,5),(45,170,9,6),(54,166+d*6,12,7),
                       (62+d*8,155+d*11+self.sway*4,13,.1)],"38589e",37,"74dfff",.56)
        self.orb((0,125,0),(21,27,16),NAVY,17)
        for y0,y1,a,b,cloth,pleat in ((143,184,19,45,SILK,3),(136,177,17,43,NAVY,1.8),
                                       (169,172,38,40,GOLD,1.8),(135,141,19,21,SILK,0)):
            t,v = np.mgrid[0:1:16j,0:2*pi:121j]
            r = a+(b-a)*t+pleat*np.cos(14*v)+np.sin(pi*t)*1.4
            y = y0+(y1-y0)*t+np.cos(v)*2+t*np.cos(14*v)*pleat*.34
            self.mesh(np.stack((r*np.sin(v),y,r*.78*np.cos(v)),axis=2),cloth,12)
        self.orb((0,155,23),(21.5,18.5,8.5),SILK,4)
        for a in np.linspace(-2.,2.,18):
            self.orb((20*sin(a),154+17*cos(a),24),(2.6,2.8,3.2),SILK,n=9)
        self.orb((0,126,15),(10,15,3),SILK)
        self.bow(0,117,22,1.25,"30346a")
        for y in (127,133):
            self.orb((0,y,18.7),(1.2,1.2,1.2),GOLD,29,n=9)
        # Whale on the apron.
        self.orb((-1,157,31),(7.5,4.8,1.35),BLUE)
        for d in (-1,1):
            self.lock([(4,158,32,.8),(7,157,32,1.5),(9+d*2,154,32,1.8),(10+d*3,153,32,.15)],BLUE)
        self.orb((-4,156,32.5),(.95,1,.8),INK,n=8)
        for s in (-1,1):
            self.orb((17*s,120,3),(10,11,10),NAVY,9)
            lift = wave if s==1 else wave*.32
            angle = .48+lift*1.43
            px,py,pz = 19*s,120,11
            vx,vy,vz = s*sin(angle),cos(angle),-.46*s*step
            def arm(t,r):
                return (px+t*vx,py+t*vy,pz+t*vz+lift*t*.5,r)
            self.lock([arm(0,7),arm(10,7.8),arm(22,9)],NAVY,11)
            self.lock([arm(20,8.8),arm(21,9.2)],GOLD)
            self.lock([arm(22,8.4),arm(24,9),arm(26,7.8)],SILK)
            self.orb(arm(30,0)[:3],(6.5,6.5,6.5),SKIN,8,True)
            self.orb((px+27*vx-s*4,py+27*vy,arm(27,0)[2]+2),(3,3,3),SKIN,soft=True)

    def render(self):
        # Ink outer silhouette and depth discontinuities, then supersample to LCD resolution.
        depth, rgb = self.depth,self.rgb
        solid = depth>-500
        ink = np.zeros_like(solid)
        for d in (-2,2):
            for axis in (0,1):
                ink |= depth-np.roll(depth,d,axis)>6
        rgb[ink] = rgb[ink]*.30+color("161632")
        out = np.dstack((rgb,solid.astype(np.uint8)*255))
        return Image.fromarray(out).resize((W,H),Image.Resampling.LANCZOS)


def poses():
    for i in range(8):
        phase = i*pi/4
        yield dict(yaw=.098*sin(phase),roll=.052*cos(phase),nod=.03*sin(phase),sway=sin(phase))
    yield dict(blink=.52)
    yield dict(blink=1)
    for i in range(10):
        t = i/9
        yield dict(wave=.78*sin(t*pi)**.45*(1+.23*sin(t*5*pi)),yaw=-.18*sin(t*pi),
                   roll=-.15*sin(t*pi),sway=sin(t*2*pi),wink=2<i<7,happy=1<i<9)
    for i in range(12):
        phase = i*pi/6
        yield dict(yaw=.75+.06*cos(phase),roll=.06*sin(phase),step=sin(phase),sway=-.62+.36*cos(phase))
    for i in range(12):
        t = i/12
        yield dict(yaw=2*pi*t,wave=.34,roll=.15*sin(2*pi*t),sway=1.,happy=True)
    for i in range(4):
        yield dict(yaw=.75*i/4,step=i/5)


def build():
    sheets = []
    spans = bytearray()
    for i,pose in enumerate(poses()):
        frame = Model(**pose).render()
        if not i%4:
            sheets.append(Image.new("RGB",(W*2,H*2),(52,60,106)))
        sheet = sheets[-1]
        sheet.paste(frame,(i%2*W,(i%4)//2*H),frame)
        mask = np.asarray(frame)[:,:,3]>=112
        for row in mask:
            edges = np.flatnonzero(np.diff(np.r_[False,row,False]))
            spans.append(len(edges))
            spans.extend(edges.astype(np.uint8).tobytes())
    for i, sheet in enumerate(sheets):
        sheet.save(ROOT/"board"/("fish%d.jpg"%i),quality=96,subsampling=0)
    (ROOT/"board"/"fish.rle").write_bytes(spans)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        (ROOT/"preview").mkdir(exist_ok=True)
        result = Image.new("RGB",(W*5,H),"#89ccea")
        for j,i in enumerate((0,15,23,34,38)):
            im = Model(**list(poses())[i]).render()
            result.paste(im,(j*W,0),im)
        result.save(ROOT/"preview"/"poses.png")
    else:
        build()
