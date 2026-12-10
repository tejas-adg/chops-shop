"""Pixel art for Chop's Corner: all fills are authored in a 408 x 53 grid.

The stage is a pure presentation function. The simulator owns positions, props
and action timing. All rotation and path curves use discrete pixels in here.
"""
from functools import lru_cache
from math import cos, pi, sin

import cairo
from afterglow_display import X as DISPLAY_X, draw_shell, draw_signal, draw_exit

W, H = 408, 53
FLOOR = 46
TOP_WALL_BAND = 3
SKY_FADE_ROWS = 10
_DEFAULTS = {"bowl": 235, "lamp": 303, "plant": 382}


@lru_cache(maxsize=256)
def _ink(h):
    return tuple(int(h[i:i+2],16)/255 for i in [0,2,4])


def _r(cr,x,y,w,h,c):
    if w <= 0 or h <= 0: return
    cr.set_source_rgb(*_ink(c))
    cr.rectangle(round(x),round(y),round(w),round(h))
    cr.fill()


def _p(cr,xy,c):
    cr.set_source_rgb(*_ink(c))
    cr.move_to(*xy[0])
    for q in xy[1:]: cr.line_to(*q)
    cr.close_path()
    cr.fill()


def _blit(cr,s):
    cr.set_source_surface(s, 0, 0)
    cr.paint()


def _ctx(s):
    cr=cairo.Context(s)
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    return cr


def _get(frame,k,default):
    if hasattr(frame,"get"): return frame.get(k,default)
    return getattr(frame,k,default)


def _shadow(cr,x,y,w,deep=False):
    _r(cr,x-w//2+2,y-1,w-4,3,"170f20" if deep else "22172b")
    _r(cr,x-w//2,y,w,1,"21152a" if deep else "27192e")


@lru_cache(maxsize=1)
def _room():
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    cr=_ctx(s)
    # Apply coverage to the wall only. The live sky is composited underneath,
    # and the foreground artwork is still drawn at its original opacity.
    for top,h,c in [(0,TOP_WALL_BAND,"38233c"),(TOP_WALL_BAND,5,"302039"),
                    (8,8,"2b1d34"),(16,8,"271b30"),(24,6,"23182c"),
                    (30,1,"392642"),(31,9,"26182e"),(40,1,"352340"),
                    (41,2,"1d1226"),(43,3,"38273d"),(46,7,"312136")]:
        end=top+h
        for y in range(top,min(end,SKY_FADE_ROWS)):
            u=max(0.,(y-1)/(SKY_FADE_ROWS-2))
            cr.set_source_rgba(*_ink(c),u*u*(3.-2.*u))
            cr.rectangle(0,y,W,1)
            cr.fill()
        start=max(top,SKY_FADE_ROWS)
        _r(cr,0,start,W,end-start,c)
    for x in range(4,W,16):
        _r(cr,x,34,1,5,"2d1e35")
        _r(cr,x+1,34,1,1,"26182e")
    # Polygonal walnut boards, flowing from wall toward the viewer.
    for x in range(-25,W+13,14):
        dx=(x-204)//36
        _p(cr,[(x,43),(x+1,43),(x+dx+2,53),(x+dx,53)],"291b32")
    _r(cr,0,47,W,1,"3b2a42")
    _r(cr,0,51,W,1,"35253a")
    for x in range(3,W,13):
        _r(cr,x,44+(x//13)%7,3+(x//13)%4,1,"422e46")
    # Wide rug: muted sunset edging, centred under the dog, not a pane boundary.
    _p(cr,[(77,44),(175,44),(182,51),(69,51)],"44293f")
    _r(cr,74,46,104,1,"624050")
    _r(cr,71,49,109,1,"654351")
    _r(cr,77,50,97,1,"51354a")
    for x in range(76,175,5):
        _r(cr,x,51,2,1,"624557")
    # Gallery shelf and tightly packed sunset-themed books.
    _r(cr,166,28,39,2,"55354f")
    _r(cr,168,30,3,2,"36243e")
    _r(cr,199,30,3,2,"36243e")
    for x,y,sz,c in [(167,22,2,"704653"),(170,21,3,"6c557d"),(174,24,2,"8c595c"),
                     (177,20,2,"6a476e"),(180,21,3,"795347"),(184,24,2,"53436e"),
                     (188,23,3,"714374"),(192,24,2,"8c626c")]:
        _r(cr,x,y,sz,28-y,c)
        _r(cr,x,y+2,sz,1,"a47c78")
    _r(cr,198,24,4,4,"624958")
    _r(cr,199,23,2,1,"94737f")
    # Small framed pixel sky over the sofa and a clock near center.
    _r(cr,110,8,21,12,"593950")
    _r(cr,111,9,19,10,"37223a")
    _r(cr,112,10,17,8,"514166")
    _p(cr,[(112,17),(117,12),(121,16),(125,13),(129,16),(129,18),(112,18)],"2e253f")
    _r(cr,114,11,1,1,"e1a288")
    _p(cr,[(216,7),(223,7),(225,9),(225,15),(223,17),(216,17),(214,15),(214,9)],"58405c")
    _r(cr,216,9,7,6,"33283e")
    _r(cr,219,10,1,4,"bf8c79")
    _r(cr,220,13,2,1,"bf8c79")
    draw_shell(cr)
    # A dim picture-sized wall mirror, at the dog's reflection stop.
    _p(cr,[(258,11),(268,11),(271,14),(271,21),(268,24),(258,24),
           (255,21),(255,14)],"5b405b")
    _p(cr,[(259,12),(267,12),(270,15),(270,20),(267,23),(259,23),
           (256,20),(256,15)],"352940")
    _p(cr,[(259,14),(267,14),(269,16),(269,20),(267,22),(259,22),
           (257,20),(257,16)],"463953")
    _p(cr,[(258,19),(265,13),(267,13),(258,22)],"55445e")
    _r(cr,259,12,7,1,"76546d")
    s.flush()
    return s


def _window(cr,age):
    x=7
    _r(cr,x,4,31,31,"191222")
    _r(cr,x+1,4,28,30,"67435a")
    _r(cr,x+2,5,26,28,"a26975")
    _r(cr,x+3,6,24,26,"463157")
    for y,h,c in [(7,4,"47406d"),(11,4,"655080"),(15,4,"955979"),
                  (19,4,"be6878"),(23,2,"cf857e"),(25,5,"725774")]:
        _r(cr,x+4,y,22,h,c)
    # Moon and tiny high stars over a stepped skyline.
    _r(cr,x+7,9,1,1,"efc4a8")
    _r(cr,x+23,12,1,1,"e8a8aa" if sin(age*.8)>.0 else "c383ab")
    _r(cr,x+16,11,4,3,"e4a98c")
    _r(cr,x+17,10,2,5,"e4a98c")
    _r(cr,x+18,10,2,2,"655080")
    for a,b,c in [(4,26,2),(6,23,2),(8,27,3),(11,25,2),(14,27,2),(16,24,4),(20,27,2),(22,25,2),(24,22,2)]:
        _r(cr,x+a,b,c,30-b,"4d3a59")
        if b<26: _r(cr,x+a+1,b+1,1,1,"d88e89")
    # Palm silhouettes. The right-hand frond shifts a single pixel in the breeze.
    wind=int(sin(age*.8)>.68)
    _p(cr,[(x+7,30),(x+9,30),(x+11,21),(x+10,20),(x+9,26)],"332440")
    _p(cr,[(x+11,20),(x+7,18),(x+4,20),(x+9,20),(x+5,23),(x+9,22),
           (x+11,21),(x+13,23),(x+15+wind,23),(x+12,20),(x+16+wind,19),(x+13,18)],"332440")
    _r(cr,x+14,6,2,26,"714b66")
    _r(cr,x+3,19,24,1,"714b66")
    _r(cr,x,32,30,2,"9c6675")
    _r(cr,x-1,34,32,1,"583f57")
    _p(cr,[(x+5,35),(x+17,35),(x+34,45),(x+4,45)],"3e293e")
    _r(cr,x+7,44,23,1,"513648")


def _bed(cr):
    _shadow(cr,50,47,35)
    _p(cr,[(32,43),(35,39),(40,37),(58,37),(65,39),(68,43),(65,47),(35,47)],"25182a")
    _p(cr,[(34,41),(39,37),(60,37),(66,42),(65,45),(36,45)],"845776")
    _p(cr,[(37,41),(42,39),(59,39),(64,43),(62,45),(39,45)],"563d5d")
    _r(cr,37,44,27,2,"ad7585")
    _r(cr,40,45,21,1,"c18d98")
    _r(cr,46,42,4,1,"664968")
    _r(cr,56,42,3,1,"6c4d6f")
    _r(cr,38,40,1,2,"c394a4")
    _r(cr,63,41,1,1,"ba8791")


def _couch(cr):
    _shadow(cr,122,47,51)
    _r(cr,99,45,4,2,"523245")
    _r(cr,140,45,4,2,"523245")
    _p(cr,[(101,36),(102,29),(106,26),(137,26),(142,29),(144,36),
           (145,43),(141,45),(101,45),(97,42),(97,36)],"4e3051")
    _p(cr,[(103,34),(104,29),(107,27),(136,27),(140,29),(141,35),
           (137,36),(105,36)],"915b79")
    _p(cr,[(104,35),(106,30),(109,29),(119,29),(121,31),(122,29),
           (134,29),(138,31),(139,35)],"774c6b")
    _r(cr,121,31,1,5,"6b4261")
    for x in (111,133):
        _r(cr,x,32,1,1,"a57188")
    _p(cr,[(102,37),(105,34),(135,34),(140,36),(141,40),(101,40)],"a46982")
    _r(cr,104,36,16,2,"b87b90")
    _r(cr,123,36,13,2,"ad718b")
    _r(cr,103,40,38,3,"774761")
    _r(cr,103,43,38,1,"986776")
    for ax in (97,138):
        _p(cr,[(ax,35),(ax+5,34),(ax+8,36),(ax+8,42),(ax+6,44),(ax,43)],"8b5570")
        _r(cr,ax+1,35,4,1,"ba8293")
        _r(cr,ax+1,40,1,3,"754761")
    # One little gold pillow, several plump pixels.
    _p(cr,[(106,31),(109,30),(113,31),(114,35),(111,37),(106,35)],"d59872")
    _r(cr,108,31,3,1,"efb686")
    _r(cr,111,34,2,1,"a86d68")
    # Folded plum blanket at right end, not part of dog's sprite.
    _p(cr,[(132,32),(136,32),(138,34),(140,38),(138,42),(135,42),(137,38)],"64487d")
    _r(cr,135,34,2,1,"a979a6")
    _r(cr,136,39,3,1,"9a6aa2")


def _lamp_glow(cr,x,on):
    if not on:
        return
    # Pixel-stepped washes are upstream of the room furnishings.
    for off,hexv,alpha in [(19,"bb668d",.065),(14,"ec8f81",.073),(9,"ffbc7b",.075)]:
        cr.set_source_rgba(*_ink(hexv),alpha)
        cr.move_to(x-5,18)
        cr.line_to(x+5,18)
        cr.line_to(x+off,42)
        cr.line_to(x+off-2,47)
        cr.line_to(x-off+2,47)
        cr.line_to(x-off,42)
        cr.close_path()
        cr.fill()


def _lamp(cr,x,on):
    _shadow(cr,x,47,18)
    _r(cr,x-6,44,12,2,"775365")
    _r(cr,x-5,44,10,1,"a87676")
    _r(cr,x,20,1,25,"ad7a78" if on else "805967")
    _r(cr,x+1,22,1,22,"523745")
    _p(cr,[(x-4,13),(x+5,13),(x+8,21),(x+7,23),(x-7,23),(x-8,21)],
       "c58979" if on else "644962")
    _p(cr,[(x-3,14),(x+4,14),(x+6,20),(x+5,22),(x-5,22),(x-6,20)],
       "e9af84" if on else "8b697f")
    _r(cr,x-3,15,4,4,"ffd19c" if on else "9d7387")
    _r(cr,x-6,22,13,1,"ffd4aa" if on else "ad8291")
    _r(cr,x-3,24,7,1,"cea58b" if on else "51394e")
    _r(cr,x+5,23,1,4,"806170")
    _r(cr,x+5,26,1,1,"dbac83" if on else "ad8291")


def _bowl(cr,x,age):
    _shadow(cr,x,47,18)
    _p(cr,[(x-8,40),(x-6,38),(x+6,38),(x+8,40),(x+6,45),(x+3,46),
           (x-4,46),(x-6,44)],"725379")
    _p(cr,[(x-7,40),(x-5,39),(x+5,39),(x+7,40),(x+5,42),(x-5,42)],"bb91ac")
    _r(cr,x-5,40,11,1,"6276a4")
    _r(cr,x-3+int(age*2)%4,40,2,1,"d4b1cd")
    _r(cr,x-4,43,7,1,"957594")
    _r(cr,x-4,45,8,1,"a6869d")


def _plant(cr,x,age):
    _shadow(cr,x,47,14)
    _p(cr,[(x-6,37),(x+6,37),(x+5,43),(x+3,46),(x-3,46),(x-5,43)],"875667")
    _r(cr,x-6,36,13,2,"b07781")
    _r(cr,x-4,39,2,5,"b6787b")
    _r(cr,x+2,40,2,4,"654354")
    _r(cr,x-3,45,7,1,"a87a83")
    sway=round(sin(age*1.6))
    _p(cr,[(x-1,36),(x+1,36),(x+2+sway,26),(x+sway,26)],"6e875e")
    _p(cr,[(x,34),(x-4,30),(x-7,30),(x-6,33),(x-3,35)],"749372")
    _p(cr,[(x+1,34),(x+4,30),(x+7,29),(x+7,32),(x+4,34)],"879c71")
    u=x+1+sway
    _r(cr,u-1,22,3,7,"db7e97")
    _r(cr,u-3,24,7,3,"dc7899")
    _r(cr,u-2,23,2,2,"f29eb2")
    _r(cr,u+1,26,2,2,"a95181")
    _r(cr,u,25,1,1,"ffd4a2")
    for i in range(3):
        t=age*(1.75+.41*i)+i*2.08
        fx=x+round((6+3*i)*cos(t))
        fy=24+round((3+2*i)*sin(t+i))
        _r(cr,fx,fy,1,1,"caa9a9")
        if int(age*11+i)%3==0: _r(cr,fx-1,fy,1,1,"786780")


def _ball(cr,x,y,age):
    _p(cr,[(x-1,y-2),(x+2,y-2),(x+3,y),(x+2,y+2),(x-1,y+2),(x-2,y)],"dc789a")
    _r(cr,x-1,y-1,2,1,"ffc3aa")
    _r(cr,x,y+1,2,1,"a94a78")


def _splash(cr,x,clock):
    if clock is None or not 0 <= clock < 1.35: return
    for i,(vx,vy) in enumerate([(-8,-14),(-5,-22),(-2,-15),(1,-26),(4,-21),(9,-13),(14,-11)]):
        t=clock-i*.014
        if t < 0: continue
        yy=39+t*vy+21*t*t
        if yy > 41: continue
        xx=x+t*vx
        _r(cr,xx,yy,1+(i%3==0 and t < .55),1,["bfd9e6","8c9bc6","f4d4dc"][i%3])
    a=int(clock*8)
    if a<9:
        _r(cr,x-a,40,1,1,"e8c3d9")
        _r(cr,x+a,41,1,1,"c59fbb")


_DARK = "100d16"
_FAR = "211624"
_BODY = "292031"
_LITE = "413045"
_RIM = "594054"
_TAN = "b97855"
_LIGHT_TAN = "df9d72"
_DIM_TAN = "81503f"
_COLLAR = "9b69ba"


def _dog(cr,x,facing,pose,phase,detail,mouth,age,*,lift=0.,squash=0.,arrival=""):
    pi2=2*pi
    osc=sin(pi2*phase)
    step=int(phase*8)%8
    gait = pose in {"walk","trot","dash","carry"}
    low = pose in {"sniff","sip","nudge","playbow"}
    seated = pose in {"sit","look","yawn","scratch"}
    asleep = pose == "curl"
    feet = [0,0,0,0]
    if gait: feet = [-1,1,1,-1] if step in (0,1,2,7) else [1,-1,-1,1]
    gy = 0
    if gait: gy -= (step%4==2)+(pose in {"dash","trot"} and step%4==1)
    if pose == "dash": gy -= 1
    if pose == "startled": gy = -round(3*sin(pi*phase))
    if pose == "toss": gy = -round(3*sin(pi*phase))
    if pose in {"shake","shiver"}: gy -= int(osc>.4)
    if pose=="stretch": gy=1
    if not arrival:
        _shadow(cr,round(x),47,37 if asleep or pose=="stretch" else 30)
    cr.save()
    cr.translate(round(x),FLOOR-round(lift))
    cr.scale((-1 if facing<0 else 1)*(1+.35*squash),1-squash)
    if arrival=="drop":
        # Slight drift of the silhouette, feet dangling until touchdown.
        for i in range(4):
            feet[i]=max(-1,feet[i]-1)

    if asleep:
        rise=int(sin(age*1.6)>.05)
        _p(cr,[(-18,-3),(-17,-7),(-13,-10-rise),(-5,-13-rise),(4,-12-rise),
               (9,-10),(13,-7),(17,-6),(19,-3),(15,-1),(-13,-1)],_DARK)
        _p(cr,[(-17,-4),(-16,-7),(-10,-11-rise),(-3,-12-rise),(5,-11),
               (9,-8),(8,-5),(3,-3),(-14,-2)],_BODY)
        _p(cr,[(-15,-7),(-10,-10-rise),(-2,-11-rise),(5,-10),(2,-8),
               (-6,-8),(-11,-6)],_LITE)
        _p(cr,[(-11,-3),(-8,-6),(-4,-7),(1,-7),(2,-4),(6,-3),(6,-1),(-9,-1)],_FAR)
        _r(cr,0,-3,5,2,_DIM_TAN)
        _p(cr,[(5,-7),(7,-10),(12,-10),(17,-7),(18,-4),(15,-2),(8,-3)],_BODY)
        _r(cr,5,-7,2,4,_COLLAR)
        _p(cr,[(12,-6),(16,-6),(18,-4),(16,-2),(12,-2),(10,-4)],_TAN)
        _r(cr,13,-6,2,1,_LIGHT_TAN)
        _r(cr,13,-5,3,1,_DARK)
        _r(cr,16,-4,2,1,_DARK)
        _r(cr,-17,-4,5,1,_RIM)
        if 0<age%5<2.6:
            f=age%5
            z=round(1+2*f)
            _p(cr,[(17+z,-12-z),(21+z,-12-z),(21+z,-11-z),(19+z,-9-z),
                   (21+z,-9-z),(21+z,-8-z),(17+z,-8-z),(17+z,-9-z),
                   (19+z,-11-z),(17+z,-11-z)],"a47da6")
        cr.restore()
        return
    # Tail, rear legs and shoulder are composed in back-to-front order.
    hip=-12 if not seated else -9
    shoulder=7
    tail=-round(2*osc) if pose in {"walk","shake","carry","playbow"} else round(sin(age*4.8))
    if pose in {"startled","toss"}: tail -= 3
    if seated: tail += 4
    _p(cr,[(hip+2,-10+gy),(hip-1,-9+gy),(hip-7,-11+tail+gy),
           (hip-10,-15+tail+gy),(hip-9,-16+tail+gy),(hip-6,-14+tail+gy),
           (hip-2,-12+gy),(hip+2,-13+gy)],_DARK)
    _p(cr,[(hip-7,-14+tail+gy),(hip-6,-14+tail+gy),(hip-2,-12+gy),
           (hip,-12+gy),(hip,-11+gy),(hip-3,-11+gy)],_LITE)

    for i,(px,height) in enumerate([(hip-1,9),(shoulder+2,10)]):
        q=px+2*feet[i]
        if seated and i==0: continue
        _p(cr,[(px-2,-height+gy),(px+3,-height+gy),(q+2,-4),
               (q+4,-3),(q+4,-1),(q-2,-1),(q-3,-4)],_FAR)
        _r(cr,q,-3,4,2,_DIM_TAN)
    back=-14 if seated else -13
    back += gy
    if pose=="stretch": back -= 2
    front=-14+gy
    if low: front+=3
    if pose=="playbow": front+=4
    mid=-8+gy
    _p(cr,[(hip-4,back+3),(hip-1,back),(hip+2,back-1),(1,back-1),(5,front-1),
           (10,front),(12,front+4),(11,mid+3),(7,mid+5),(0,mid+3),
           (hip+3,mid+4),(hip-2,mid+4),(hip-5,mid+2)],_DARK)
    _p(cr,[(hip-4,back+3),(hip-1,back+1),(2,back),(6,front),(10,front+1),
           (11,mid+2),(7,mid+4),(0,mid+2),(hip+2,mid+3),(hip-3,mid+2)],_BODY)
    _p(cr,[(hip-3,back+3),(hip,back+1),(2,back),(5,front),(8,front+1),
           (8,front+3),(2,back+2),(hip+2,back+2),(hip-1,back+4)],_LITE)
    _r(cr,hip+1,back+1,6,1,_RIM)
    if seated:
        _p(cr,[(hip-5,-6),(hip-2,-10),(hip+2,-10),(hip+5,-6),
               (hip+7,-3),(hip+7,0),(hip-4,0)],_DARK)
        _p(cr,[(hip-4,-5),(hip-2,-8),(hip+1,-8),(hip+4,-5),
               (hip+4,-2),(hip-3,-2)],_LITE)
        _r(cr,hip+1,-2,6,2,_TAN)
    elif pose=="stretch":
        hip-=4
    for i,(px,height) in enumerate([(hip+2,9),(shoulder,11)]):
        if seated and i==0: continue
        q=px+3*feet[i+2]
        shift=0
        if i==1:
            if low: height-=2
            if pose=="playbow": q+=7
            if pose in {"nudge","switch"}:
                q+=round(6*sin(pi*phase)); shift=-round(4*sin(pi*phase))
            if pose=="scratch": q+=2;shift=-round(5*abs(sin(phase*pi2*3)))
            if pose=="startled": shift=gy
        _p(cr,[(px-3,-height+gy),(px+3,-height+gy),(q+2,-4+shift),
               (q+5,-3+shift),(q+5,0+shift),(q-3,0+shift),(q-3,-5+shift)],_DARK)
        _p(cr,[(px-2,-height+gy),(px+1,-height+gy),(q+1,-4+shift),
               (q-2,-4+shift)],_LITE)
        _p(cr,[(q-2,-3+shift),(q+2,-3+shift),(q+4,-2+shift),(q+4,-1+shift),
               (q-2,-1+shift)],_TAN)
        _r(cr,q+2,-2+shift,2,1,_LIGHT_TAN)
        _r(cr,q,-1+shift,1,1,_DIM_TAN)
    # Bold chest and collar, then the broad head and pendulous ear.
    necky = gy
    if low: necky += 4 if pose!="playbow" else 6
    if seated: necky-=2
    if pose=="switch": necky-=1
    heady = -15+necky
    headx = 9
    if low:
        headx+=3
        if pose=="sip": heady+=2+int(osc>0)
    if pose=="stretch": headx+=4;heady+=1
    if pose=="toss": heady-=round(6*sin(pi*phase));headx+=2
    if pose=="startled": heady-=3
    if pose=="scratch": headx-=1
    if pose in {"shake","shiver"}:
        headx+=round(2*sin(pi2*phase*3))
        heady+=round(sin(pi2*phase*3))
    _p(cr,[(3,-13+necky),(6,-17+necky),(13,-16+necky),(13,-8+necky),
           (9,-5+necky),(5,-7+necky)],_BODY)
    _p(cr,[(8,-12+necky),(12,-12+necky),(12,-9+necky),(9,-6+necky),
           (7,-8+necky)],_DIM_TAN)
    _p(cr,[(4,-16+necky),(7,-17+necky),(11,-11+necky),(10,-9+necky),
           (7,-10+necky)],_COLLAR)
    _r(cr,8,-11+necky,3,1,"d49bd6")
    _r(cr,9,-9+necky,2,2,"d2a86f")
    cr.translate(headx,heady)
    _p(cr,[(-3,-3),(0,-6),(6,-6),(9,-4),(10,-1),(14,0),(15,2),(14,5),
           (9,6),(5,4),(4,3),(0,4),(-3,2)],_DARK)
    _p(cr,[(-2,-2),(1,-5),(6,-5),(8,-3),(9,0),(10,1),(7,3),
           (4,3),(2,2),(-2,2)],_BODY)
    _p(cr,[(-1,-2),(1,-4),(5,-5),(7,-4),(5,-3),(1,-2)],_LITE)
    _p(cr,[(-2,-3),(1,-2),(3,1),(2,4),(-1,5),(-4,3),(-4,0)],"27202d")
    _p(cr,[(-3,-2),(-1,-2),(1,0),(1,2),(-1,3),(-2,2)],"4b354a")
    _p(cr,[(6,0),(9,0),(13,1),(14,3),(13,5),(9,5),(7,3),(5,2)],_TAN)
    _p(cr,[(7,0),(9,0),(12,1),(12,2),(9,2),(7,1)],_LIGHT_TAN)
    _r(cr,12,0,3,2,_DARK)
    _r(cr,13,0,1,1,"786376")
    _r(cr,9,4,4,1,_DIM_TAN)
    eye_y=-2 if pose=="startled" else -1
    blink=(age%5.7)<.12 and pose not in {"startled","toss"}
    _r(cr,5,eye_y-1,3,1,_LIGHT_TAN)
    _r(cr,6,eye_y,3,1,_DARK)
    if not blink:
        _r(cr,7 if (pose in {"stand","walk"} and sin(age*1.1)<-.55) else 8,
           eye_y,1,1,"f4d9b5")
    if pose in {"yawn","toss"} and .18 < phase < .78:
        _p(cr,[(8,3),(13,3),(12,7),(10,7),(8,6)],_DARK)
        _r(cr,10,6,2,1,"c4768c")
    if pose=="sip" and osc>0:
        _r(cr,13,4,2,1,"e88ead")
    if mouth:
        _ball(cr,15,5,age)
    if pose=="startled":
        _r(cr,7,-11,1,3,"ffd69c")
        _r(cr,7,-7,1,1,"ffd69c")
    cr.restore()



# Secondary play, quiet in idle. The route's semantic prefix drives each effect;
# the stage never invents an interaction that the dog is not performing.
def _play_window(cr, detail, phase, age, curtain_open):
    pulling = detail == "shade: pulling"
    if not curtain_open or pulling:
        # Animate the pull. Simulator's persistent switch flips at mid-gesture.
        if pulling:
            old_open = curtain_open if phase < .6 else not curtain_open
            ease = phase*phase*(3-2*phase)
            drop = 3+round(20*(ease if old_open else 1-ease))
        else:
            drop = 23
        _r(cr,10,6,24,drop,"694861")
        for yy in range(8,6+drop,3): _r(cr,11,yy,22,1,"886177")
        _r(cr,10,5+drop,24,1,"ab7e86")
        _r(cr,32,6+drop,1,6,"ad8592")
        _r(cr,31,12+drop,2,1,"cc9a98")
    elif detail.startswith("window:") or detail.startswith("rain:"):
        tick=int(age*6)
        for i in range(7):
            px=11+(i*7+tick//4)%20
            py=7+(i*5+tick)%24
            if 13<px<33 and py<30 and px not in (21,22) and py!=19:
                _r(cr,px,py,1,1,"ba879d")
                if i%3==1 and py<28 and py!=18: _r(cr,px-1,py+1,1,1,"966f94")
        if "glint" in detail:
            _r(cr,27-round(7*phase),14+round(7*phase),2,1,"ebc8a7")


def _duck(cr, x, y, detail, phase, age):
    action=detail.startswith("duck:")
    f=sin(pi*phase)
    if action and ("roll" in detail or "pounce" in detail):
        x += round(8*f)
        y -= round(4*abs(sin(phase*pi*2)))
    crushed=action and f>.68
    c1,c2,c3=("ba7755","f0b675","ffd194")
    _shadow(cr,x,47,11)
    sy=1 if crushed else 0
    _p(cr,[(x-5,y-3),(x-2,y-1),(x+1,y-1),(x+3,y-4+sy),(x+6,y-4+sy),
       (x+7,y-1),(x+6,y+1),(x+3,y+2),(x-3,y+2),(x-5,y)],c1)
    _r(cr,x-4,y-1,9,2,c2)
    _r(cr,x+3,y-4+sy,3,3,c2)
    _r(cr,x-3,y-1,4,1,c3)
    _r(cr,x+5,y-3+sy,1,1,"4a2c3b")
    _r(cr,x+6,y-2+sy,2,1,"e77e61")
    if action:
        for i in range(3):
            dx=(4+i*3); yy=y-8-i*2-round(3*abs(sin(phase*2*pi)))
            if phase>((i+1)*.09) and phase<.86:
                _r(cr,x+dx,yy,2,1,"d59187")
                _r(cr,x+dx+1,yy-1,1,1,"edb39d")


def _radio(cr, detail, phase, on, bands):
    draw_signal(cr,bands,on)
    if not (detail.startswith("radio:") and on and .07<phase<.96):
        return
    for i in range(3):
        f=(phase*1.7+i*.28)%1
        if f>.79: continue
        x=DISPLAY_X+27+round(17*f)+2*i
        y=17-round(13*f)
        c=["b98cae","cf95b1","dca28c"][i]
        _r(cr,x,y,2,1,c);_r(cr,x+1,y-3,1,3,c)
        _r(cr,x+2,y-3,2,1,c)


def _rolled_rug(cr, detail, phase):
    if not detail.startswith("rug:"): return
    x=75+round(17*sin(pi*phase))
    _p(cr,[(x-4,49),(x+1,44),(x+7,45),(x+9,49),(x+8,51),(x-5,51)],
       "9b6274")
    _r(cr,x,48,7,1,"c18a89")
    _r(cr,x+3,46,3,1,"d09990")
    _r(cr,x+4,49,5,1,"76516a")


def _paper(cr, detail, phase):
    f=phase if detail.startswith("paper:") else 0.
    if detail == "paper: caught":
        f=1.
    x=199+round(48*f)
    y=23-round(15*sin(pi*f))+round(19*f**3)
    if f>=.89:
        x=244+round((f-.89)*34);y=42
    if detail == "paper: caught":
        if phase > .63: return
        x=230-round(10*sin(pi*phase));y=34+round(9*phase)
    _p(cr,[(x-4,y+2),(x+5,y),(x+2,y+4),(x,y+3),(x-2,y+4)],"c398a7")
    _r(cr,x+1,y+1,3,1,"ecc2b0")
    _r(cr,x-3,y+2,4,1,"dcc0be")
    if .12<f<.88:
        _r(cr,x-9,y+4,3,1,"926b9b");_r(cr,x-13,y+5,2,1,"684e78")


def _cookie(cr, detail, phase):
    # Tiny glass jar, resting below the star chart, and a biscuit only during play.
    x=280
    _r(cr,x-6,35,13,2,"553b50")
    _r(cr,x-3,30,7,5,"785368")
    _r(cr,x-4,29,9,1,"ad7c78")
    _r(cr,x-2,30,5,1,"c29282")
    _r(cr,x-1,33,3,1,"d59b76")
    _r(cr,x+2,31,1,3,"b78c8f")
    if detail == "treat: tipping" and phase<.92:
        xx=x-round(8*phase)
        yy=30+round(14*phase-10*sin(pi*phase))
        _r(cr,xx,yy,4,2,"d8a16f")
        _r(cr,xx+1,yy,2,1,"f3bf90")
    if detail == "treat: munching" and phase>.20:
        _r(cr,x-9,42,1,1,"e9b283")
        _r(cr,x-5,43,1,1,"bd8068")


def _play_fx(cr, x, face, detail, phase, age):
    # Sparks and other little visual signs are readable without an activity label.
    side = -1 if face<0 else 1
    x=round(x)+side*17
    if detail.startswith("plant:") and ("tracking" in detail or "dodged" in detail or "fly" in detail):
        y=25+round(5*sin(age*3.5))
        _r(cr,x+3*side,y,1,1,"e5b7ac")
        _r(cr,x+6*side,y-2,1,1,"c28b9a")
    if detail.startswith("treat:") and phase>.67:
        y=23-round(4*(phase-.67)*3)
        _r(cr,x,y-1,1,3,"e8b987");_r(cr,x-1,y,3,1,"e8b987")
        _r(cr,x+side*4,y-4,1,1,"d0a184")
    if detail == "mote: pursuit" or detail == "mote: escaped":
        g=phase
        if detail.endswith("escaped") and g>.73: return
        fly_x=x+side*(8+round(10*abs(sin(pi*g))))
        fly_y=17+round(10*sin(g*2*pi))
        if detail.endswith("escaped"): fly_y-=round(17*g)
        _r(cr,fly_x-1,fly_y,3,1,"aa7589")
        _r(cr,fly_x,fly_y-1,1,3,"aa7589")
        _r(cr,fly_x,fly_y,1,1,"ffe1a1")
        _r(cr,fly_x-4*side,fly_y+2,1,1,"ae838a")
        if int(age*12)%3==1: _r(cr,fly_x-7*side,fly_y+3,1,1,"604f7d")
    if detail.startswith("cushion:") or "testing cushion" in detail:
        # Pop the dog-paw target off the couch for a visible beat.
        xx=117+round(6*sin(pi*phase))
        yy=32-round(7*sin(pi*phase))
        if .10<phase<.90:
            _p(cr,[(xx-4,yy-1),(xx-2,yy-3),(xx+3,yy-2),(xx+4,yy+1),
                   (xx+1,yy+3),(xx-4,yy+2)],"c38972")
            _r(cr,xx-2,yy-1,4,1,"f3bb8b")
            _r(cr,xx+2,yy+1,2,1,"8d5c69")


def _mirror(cr, detail, phase):
    if not detail.startswith("mirror:") or "lost interest" in detail:
        return
    # Paint a miniature, reversed Chop profile into the mirror glass.
    yy=18+(1 if "leaning" in detail else 0)
    xx=264+(1 if "double-take" in detail and phase>.32 else 0)
    _p(cr,[(xx+3,yy-2),(xx+2,yy-4),(xx,yy-4),(xx-2,yy-2),
           (xx-4,yy-1),(xx-3,yy+1),(xx-1,yy+1),(xx+1,yy+3),
           (xx+4,yy+3),(xx+4,yy+1)],"352a3d")
    _r(cr,xx-3,yy-1,2,1,"9e786d")
    _r(cr,xx-1,yy-2,1,1,"c4a293")
    _r(cr,xx+1,yy+1,1,1,"9b77a2")
    if "double-take" in detail and .18<phase<.81:
        pos = 267-round(6*phase)
        _r(cr,pos,16,3,1,"b98671")
        _r(cr,pos+1,15,1,3,"d5a986")
    if "greeting" in detail and .23<phase<.68:
        _r(cr,264,12,1,1,"c29585")


def draw_arriving_dog(cr,frame,age,lift):
    """Paint just the airborne/landing character; caller owns viewport clip."""
    _dog(cr,frame.x,frame.facing,frame.pose,frame.phase,frame.detail,
         frame.mouth_ball,age,lift=lift,squash=frame.squash,arrival=frame.arrival)


def render(frame, age, *, include_dog=True, spectrum=(), exit_age=None):
    """Return a nearest-neighbor ARGB32 surface; no I/O or shared state."""
    age=float(age)
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    cr=_ctx(s)
    _blit(cr,_room())
    props=_get(frame,"props",{}) or {}
    bowl,lamp,plant=(round(float(props.get(k,_DEFAULTS[k]))) for k in ("bowl","lamp","plant"))
    on=bool(_get(frame,"lamp_on",True))
    _lamp_glow(cr,lamp,on)
    detail=_get(frame,"detail","") or ""
    phase=float(_get(frame,"phase",0.))
    _window(cr,age)
    _play_window(cr,detail,phase,age,bool(_get(frame,"curtain_open",True)))
    _bed(cr)
    _couch(cr)
    _rolled_rug(cr,detail,phase)
    _paper(cr,detail,phase)
    _cookie(cr,detail,phase)
    if exit_age is None:
        _radio(cr,detail,phase,bool(_get(frame,"radio_on",False)),spectrum)
    _mirror(cr,detail,phase)
    _duck(cr,177,44,detail,phase,age)
    _lamp(cr,lamp,on)
    _plant(cr,plant,age)
    _bowl(cr,bowl,age)
    ball=_get(frame,"ball",None)
    if ball is not None:
        bx,by=ball
        _shadow(cr,bx,46,5)
        _ball(cr,bx,by,age)
    x=float(_get(frame,"x",50))
    face=_get(frame,"facing",1)
    if include_dog:
        _dog(cr,x,face,_get(frame,"pose","stand"),phase,detail,_get(frame,"mouth_ball",False),age)
        _play_fx(cr,x,face,detail,phase,age)
    elif _get(frame,"arrival","") == "land":
        _shadow(cr,round(x),47,30)
    _splash(cr,bowl,_get(frame,"splash",None))
    if exit_age is not None:
        draw_exit(cr,exit_age)
    s.flush()
    return s
