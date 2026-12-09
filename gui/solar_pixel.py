"""Chop's Solar Instrument: genuine pixel artwork over the original orbit math.

Coordinates are projected in continuous AU, then quantized once to a 3px
lattice. Text is standard UI type, not part of the planetary sprites.
"""
from datetime import timezone
from functools import lru_cache
import math
import cairo
from shop_theme import CANVAS

PIX = 3
GOLD = "f5c981"
VIOLET = "b79ac8"
PALE = "ceb9d1"
ASH = "aa93ac"
INSET_LEFT = 146
BASE = CANVAS[1:]
CARD = BASE
DISK = BASE
RAIL = "73527a"
ORBIT = "60476a"
OUT_ORBIT = "573e64"
PALETTES = {
    # Dark rim, shadow, body, bright, spot accent.
    "Sun":("6b3852","b55e6c","e99a74","ffe1a1","f6b976"),
    "Mercury":("574452","766372","a58d8a","d8bbab","936c72"),
    "Venus":("6b414b","ad695e","da9d72","ffdca5","db8669"),
    "Earth":("352c60","424582","6669aa","adbbd6","87a28d"),
    "Mars":("653745","9b4c54","cc695c","f7a177","914a58"),
    "Moon":("41394e","6b627d","a394a9","dacca9","8b779a"),
    "Jupiter":("624858","a46c68","cc8d74","edb493","91546a"),
    "Saturn":("594653","8d6c68","c79878","f2cfa2","b17672"),
    "Uranus":("364451","536782","759eaf","abcbd2","516f8d"),
    "Neptune":("34324f","504677","6469b0","949ed9","625985"),
    "Pluto":("4e3949","746173","ad8994","e4bea9","8f6f7b"),
}

@lru_cache(maxsize=256)
def _ink(h):
    return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))

def _fill(cr,x,y,w,h,c):
    if w<=0 or h<=0: return
    cr.set_source_rgb(*_ink(c))
    cr.rectangle(x,y,w,h)
    cr.fill()

def _line(cr,points,c,weight=1):
    if len(points)<2: return
    cr.set_source_rgb(*_ink(c)); cr.set_line_width(weight)
    cr.move_to(points[0][0]+.5,points[0][1]+.5)
    for x,y in points[1:]: cr.line_to(x+.5,y+.5)
    cr.stroke()

def _font(cr,size,bold=False):
    cr.select_font_face("DejaVu Sans Mono", cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)

def _txt(cr,x,y,text,color=PALE,size=11.0,bold=False,align="left"):
    _font(cr,size,bold)
    if align != "left":
        w=cr.text_extents(text).x_advance
        x-=w/(2 if align=="center" else 1)
    cr.set_source_rgb(*_ink(color)); cr.move_to(x,y); cr.show_text(text)


def _fit(data, w=54, h=34, extra_bottom=0):
    """Same upper-left anchor, aspect correction and rotational search as TTY."""
    ox,oy=round(w*.27),max(4,round(h*.27))
    bounds=(ox-4,w-5-ox,2*(oy-3),2*(h-5-oy+extra_bottom))
    def fit(angle):
        rot=complex(math.cos(angle),math.sin(angle))
        pts=[p*rot for p,_ in data]
        demand=max(max(-p.real/bounds[0],p.real/bounds[1],
                       p.imag/bounds[2],-p.imag/bounds[3]) for p in pts)
        return .91/max(demand,1e-9),rot
    k,rot=max((fit(math.radians(j*2)) for j in range(180)),key=lambda pair:pair[0])
    return ox,oy,k,rot


def _pixel_starfield(cr,orbits,w,h,seconds):
    # Same distribution and per-star periods/drift as the TTY before rounding.
    originals=orbits["STARS"]
    src_w, src_h = 52, 28
    area=src_w*src_h
    sparse=min(36,max(5,area//62))
    dense=min(len(originals),max(5,area//7))
    count=round(sparse+.30*(dense-sparse))
    cols=max(1,math.ceil(math.sqrt(count*src_w/src_h)))
    nrows=math.ceil(count/cols)
    pads=(3,12,3,3)
    for k,(fx,fy,drift_x,drift_y,period,offset,size,shape) in enumerate(originals[:count]):
        zone=int((k+.5)*cols*nrows/count)
        tx=fx+.19*math.sin(math.tau*((seconds/drift_x+offset)%1))
        ty=fy+.19*math.cos(math.tau*((seconds/drift_y+offset)%1))
        x=round(pads[0]+((zone%cols+tx)/cols)*(w-pads[0]-pads[2]))
        y=round(pads[1]+((zone//cols+ty)/nrows)*(h-pads[1]-pads[3]))
        wave=.5+.5*math.cos(math.tau*((seconds/period+offset)%1))
        if wave<=.24: continue
        pulse=((wave-.24)/.76)**shape
        level=min(size-1,int(pulse*size))
        c=("452d49","523756","624768","83668c","bca1ba")[level]
        _fill(cr,x,y,1,1,c)
        if level>=3:
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                _fill(cr,x+dx,y+dy,1,1,"573e60" if level==4 else "462d49")
        if level==4 and pulse>.92:
            _fill(cr,x,y+2,1,1,"493452")
            _fill(cr,x,y-2,1,1,"493452")


@lru_cache(maxsize=100)
def _body_pixels(name,r,mode):
    a,b,c,d,e=PALETTES[name]
    coords=[]
    for y in range(-r,r+1):
        for x in range(-r,r+1):
            dl=math.hypot(x,y)
            if dl>r+.22: continue
            if r<2:
                col=d if (x,y)==(0,0) else b
            else:
                light=x*(-.43)+y*(-.63)
                col=a if dl>r-.56 and light<.1 else b if light<-.4 else c if light<r*.53 else d
                if name=="Earth" and (
                    abs(x+r*.24+math.sin((y+mode)*1.28))<1.2 and -r*.71<y<r*.57
                    or abs(x-r*.52)<.7 and (y<1 and y>-2)):
                    col=e if light>-.3 else "576880"
                elif name in ("Jupiter","Venus","Saturn") and (y%3==0 or name=="Jupiter" and y==-1) and abs(x)<r:
                    col=e if light<r*.65 else c
                elif name in ("Mercury","Moon","Mars","Pluto") and (abs(x+y*3)%5==1) and dl<r-.8:
                    col=e
                elif name=="Sun" and ((x+3)*(y+8)%17<3) and dl<r-1:
                    col=e if light>0 else "cf7c6c"
            coords.append((x,y,col))
    return tuple(coords)


def _planet(cr,name,cx,cy,r,seconds=0):
    cx,cy=round(cx),round(cy)
    if name=="Sun" and r>=5:
        # A modest irregular corona, more lantern than glyph.
        for k in range(20):
            a=math.tau*k/20
            var=int(math.sin(k*.873+seconds*.8)>.42)
            off=r+2+var+(k%5==1)
            a0,b0=round(math.cos(a)*(r+1)),round(math.sin(a)*(r+1))
            a1,b1=round(math.cos(a)*off),round(math.sin(a)*off)
            _line(cr,[(cx+a0,cy+b0),(cx+a1,cy+b1)],"7c4059" if k%3 else "a55f6c")
        for yy in range(-r-2,r+3):
            for xx in range(-r-2,r+3):
                ds=math.hypot(xx,yy)
                if r<ds<r+1.9:
                    _fill(cr,cx+xx,cy+yy,1,1,"7b4c61" if ds>r+1.1 else "b6726d")
    if name=="Saturn" and r>=2:
        rx=r+2
        _line(cr,[(cx-rx,cy+1),(cx+rx,cy-2)],"9b7b86")
    for xx,yy,t in _body_pixels(name,r,0):
        _fill(cr,cx+xx,cy+yy,1,1,t)
    if name=="Saturn" and r>=2:
        _line(cr,[(cx-r-2,cy+1),(cx-1,cy+1),(cx+r+2,cy-1)],"e2b796")


def _phase(cr,x,y,r,lit,waxing):
    # North-up style: sample the sunward surface, independently of the overview
    # camera. No radial wipe and no implication of Earth blocking sunlight.
    along=2*lit-1
    across=(1 if waxing else -1)*math.sqrt(max(0,1-along*along))
    palette=("7e738c","9e8ca3","c1abb4","dbbcc0","f0dac6")
    craters=((-4,-2,2.4),(3,1,1.8),(-2,4,1.25),(5,-3,1.5),(-4,1,1.15))
    for dy in range(-r-1,r+2):
        for dx in range(-r-1,r+2):
            nx,ny=dx/r,dy/r
            ds=nx*nx+ny*ny
            if ds>1.13: continue
            rim=ds>.94
            if rim:
                color="8d708d" if dy<0 else "695773"
            else:
                sun=across*nx+along*math.sqrt(max(0,1-ds))
                depression=any((dx-cx)**2+(dy-cy)**2<rr*rr for cx,cy,rr in craters)
                grain=int((dx*7+dy*17)%19 in (3,4,10))
                if sun<=0:
                    color="251d35" if depression else "322843" if grain else "2c233b"
                else:
                    sl=3.9*min(1,sun+.34)
                    idx=min(4,max(0,round(sl)-int(depression)+grain))
                    color=palette[idx]
            _fill(cr,x+dx,y+dy,1,1,color)


def _card(cr,x,y,w,h,shared_sky=False):
    if not shared_sky:
        _fill(cr,x,y,w,h,CARD)
        _fill(cr,x+2,y+2,w-4,h-4,DISK)
    _fill(cr,x,y,w,1,RAIL); _fill(cr,x,y+h-1,w,1,RAIL)
    _fill(cr,x,y,1,h,RAIL); _fill(cr,x+w-1,y,1,h,RAIL)
    _fill(cr,x,y,4,1,"84576c"); _fill(cr,x,y,1,4,"84576c")
    _fill(cr,x+w-4,y+h-1,4,1,"84576c"); _fill(cr,x+w-1,y+h-4,1,4,"84576c")


def _label_planets(cr, bodies, area):
    x0,y0,x1,y1 = area
    used=[]
    for name,x,y,r in bodies: used.append((x-r-3,y-r-3,x+r+3,y+r+3))
    size=11.3
    _font(cr,size,True)
    for name,x,y,r in bodies:
        length=cr.text_extents(name).x_advance+2
        # y values are baselines; none of these labels displace the planets.
        places=((x+r+4,y+4),(x-r-4-length,y+4),(x-length*.5,y-r-4),
                (x-length*.5,y+r+12),(x-r-11-length,y-6),
                (x+r+10,y-6),(x-length*.5,y-r-16))
        for a,b in places:
            rect=(a,b-10,a+length,b+2)
            if a<x0 or a+length>x1 or b-10<y0 or b+2>y1: continue
            if any(rect[0]<s2 and s0<rect[2] and rect[1]<s3 and s1<rect[3] for s0,s1,s2,s3 in used): continue
            _txt(cr,a,b,name,PALETTES[name][3],size,True)
            used.append(rect)
            break


def _angle_orbit(cr,cx,cy,r,c):
    _line(cr,[(round(cx+r*math.cos(j*math.tau/64)),
               round(cy+r*math.sin(j*math.tau/64))) for j in range(65)], c)


def _bounded_trails(cr,project,trails):
    # Caller provides actual AU path samples. Anti-aliasing stays off at 3px.
    for _,path in trails:
        pts=[project(p) for p in path]
        _line(cr,pts,"dcb47a")
        for x,y in pts[-1:]:
            _fill(cr,x-1,y,3,1,"ffdf9a"); _fill(cr,x,y-1,1,3,"ffdf9a")


def _segment_distance(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/max(1.,dx*dx+dy*dy)))
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)


def _crosses(a,b,c,d):
    def turn(p,q,r):
        return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    return turn(a,b,c)*turn(a,b,d)<0 and turn(c,d,a)*turn(c,d,b)<0


@lru_cache(maxsize=32)
def _callouts(points):
    """Fit text on either margin; route from each actual projected body."""
    bodies=[(name,x*PIX+1.5,y*PIX+1.5,max(3,r*PIX+2)) for name,x,y,r in points]
    candidates={}
    for name,x,y,radius in bodies[5:]:
        opts=[]
        width=math.ceil(len(name)*6.2)
        for side in (-1,1):
            left=449 if side<0 else 678-width
            ax=left+width+4 if side<0 else left-4
            for cy in sorted({min(516,max(300,round(y)+k)) for k in
                              (0,-9,9,-18,18,-27,27,-39,39,-54,54,-72,72,-100,100,-150,150)}):
                box=(left-3,cy-7,left+width+3,cy+7)
                if any(box[0]-rad<px<box[2]+rad and box[1]-rad<py<box[3]+rad
                       for _,px,py,rad in bodies):
                    continue
                end=(ax,cy-.5)
                length=math.hypot(ax-x,cy-.5-y)
                if length<radius+6: continue
                start=(x+(ax-x)*radius/length,y+(cy-.5-y)*radius/length)
                obstructions=sum(_segment_distance((px,py),start,end)<rad+1
                    for other,px,py,rad in bodies if other!=name)
                cost=length+abs(cy-y)*.38+obstructions*140
                opts.append((cost,left,cy,box,start,end))
        candidates[name]=sorted(opts)
    used=[]
    for name in sorted(candidates,key=lambda n:(len(candidates[n]),n)):
        def penalty(item):
            _,_,_,box,a,b=item
            score=0
            for _,_,_,other,c,d in used:
                if box[0]<other[2] and other[0]<box[2] and box[1]<other[3] and other[1]<box[3]:
                    score+=2500
                if _crosses(a,b,c,d): score+=130
                for text, (p,q) in ((box,(c,d)),(other,(a,b))):
                    u,v,w,z=text
                    path=((u,v),(w,v),(w,z),(u,z),(u,v))
                    if any(_crosses(p,q,e,f) for e,f in zip(path,path[1:])): score+=400
            return item[0]+score
        if candidates[name]:
            _,left,cy,box,a,b=min(candidates[name],key=penalty)
            used.append((name,left,cy,box,a,b))
    return tuple(used)


def _paint_callouts(cr,points):
    entries=_callouts(points)
    cr.set_line_width(1.)
    for _,_,_,_,a,b in entries:
        cr.set_source_rgb(*_ink("967e9d"))
        cr.move_to(*a); cr.line_to(*b); cr.stroke()
    for name,x,y,_,_,_ in entries:
        _txt(cr,x,y+3,name,PALE,9.8)


def paint_header_join(cr, x, y, width, height):
    """Join the inset rails to the title, on the shared canvas."""
    scale=width/688
    left_width=INSET_LEFT*PIX*scale
    _fill(cr,x+left_width,y,PIX*scale,height,RAIL)
    right=math.ceil(688/PIX)-1
    _fill(cr,x+right*PIX*scale,y,width-right*PIX*scale,height,RAIL)


def paint(cr, orbits, now, width, height, *, star_seconds=None, trails=(),
          allow_extended=False, joined_header=False, shared_sky=False):
    """Paint a standalone panel at local 0,0. 'now' must represent a UTC instant.

    trails: iterable of (name, iterable of heliocentric ecliptic complex AU).
    allow_extended: only for explicitly marked extrapolation demonstration.
    An earlier/later time is rejected in live mode, as in the original panel.
    """
    if width<320 or height<245:
        _txt(cr,12,20,"Enlarge Solar Instrument.",GOLD)
        return
    if now.tzinfo is None:
        raise ValueError("Solar Instrument requires an aware datetime")
    now=now.astimezone(timezone.utc)
    epoch=now.timestamp()
    seconds=epoch-946728000 if star_seconds is None else float(star_seconds)
    trails=tuple((name,tuple(points)) for name,points in trails)
    t=(epoch/86400+2440587.5-2451545)/36525
    cr.save()
    cr.rectangle(0,0,width,height); cr.clip()
    cr.scale(width/688,height/544)
    if not 1800 <= now.year < 2050 and not allow_extended:
        _fill(cr,0,0,688,544,BASE)
        _txt(cr,9,23,"INNER ORBITS",GOLD,13,True)
        _txt(cr,9,50,"Check clock (model: 1800–2050)",PALE)
        cr.restore()
        return
    ds=[orbits["orbit"](t,b,r) for _,b,r in orbits["TABLE"]]
    outer=[orbits["orbit"](t,b,r) for _,b,r in orbits["OUTER"]]
    # Preserve the upper-left anchor and give the live fit the former footer area.
    lx,ly,scale,rot=_fit(ds,extra_bottom=2.5 if shared_sky else 0)
    raw=cairo.ImageSurface(cairo.FORMAT_ARGB32 if shared_sky else cairo.FORMAT_RGB24,math.ceil(688/PIX),math.ceil(544/PIX))
    p=cairo.Context(raw);p.set_antialias(cairo.ANTIALIAS_NONE)
    pw,ph=raw.get_width(),raw.get_height()
    seam, right, split = INSET_LEFT, pw-1, 86
    inset_width = right-seam+1
    # Keep the same plot and label envelopes; on the dashboard the clear
    # lanes between them are the boundaries. Standalone plates retain rails.
    if not shared_sky:
        _fill(p,0,0,pw,ph,BASE)
        for y in (10,163):
            _fill(p,0,y,seam,1,RAIL)
        _card(p,seam,0,inset_width,split+1)
        _card(p,seam,split,inset_width,ph-split)
        if joined_header:
            _fill(p,seam+1,0,inset_width-2,1,CARD)
        _fill(p,seam,0,1,ph,RAIL)
        _fill(p,right,0,1,ph,RAIL)
        for y in (10,53,96):
            _fill(p,seam+2,y,inset_width-4,1,RAIL)
        _pixel_starfield(p,orbits,144,161,seconds)

    def inner_project(z):
        v=z*rot*scale
        return round((lx+v.real)*8/PIX),round((ly-v.imag/2)*16/PIX)

    p.save()
    p.rectangle(0,11,seam,163 if shared_sky else 151);p.clip()
    for n,(_,ring) in enumerate(ds):
        pts=[inner_project(z) for z in ring[::2]]
        _line(p,pts+pts[:1],["6d536d","795767","6c5376","5d486d"][n])
    _bounded_trails(p,inner_project,trails)
    spots=[("Sun",*inner_project(0j),7)]
    for i,((z,_),(name,_,_)) in enumerate(zip(ds,orbits["TABLE"])):
        ra=[2,3,4,3][i]
        spots.append((name,*inner_project(z),ra))
    # Close conjunctions may reduce both glyph sizes, but centers remain honest.
    draw=[]
    for name,x,y,r in spots:
        near=min([math.hypot(x-x2,y-y2) for n2,x2,y2,_ in spots if n2!=name] or [100])
        sr=min(r,max(1,math.floor((near-1)/2)))
        draw.append((name,x,y,sr))
        _planet(p,name,x,y,sr,seconds)
    p.restore()

    lunar,km,lz=orbits["moon_vector"](t)
    phase,lit,waxing=orbits["moon_phase"](lunar,km,lz,ds[2][0])
    moon=lunar*rot
    mcx,mcy=(seam+right)//2,32
    moon_zoom=1.30
    _angle_orbit(p,mcx,mcy,17,ORBIT)
    _planet(p,"Earth",mcx,mcy,5)
    _planet(p,"Moon",mcx+moon.real*moon_zoom/83000*8/PIX,
            mcy-moon.imag*moon_zoom/166000*16/PIX,3)
    _phase(p,173,69,13,lit,waxing)

    def full_project(z):
        v=z*rot
        angle=math.atan2(v.imag,v.real)
        d=math.log1p(abs(v)/.20)
        return (round((560+2.03*8*d*math.cos(angle))/PIX),
                round((374-16*d*math.sin(angle))/PIX))
    p.save();p.rectangle(seam+2,97,inset_width-4,68);p.clip()
    for _,ring in outer:
        pts=[full_project(z) for z in ring[::2]]
        _line(p,pts+pts[:1],OUT_ORBIT)
    _bounded_trails(p,full_project,trails)
    _planet(p,"Sun",*full_project(0j),3)
    names=[item[0] for item in orbits["TABLE"]+orbits["OUTER"]]
    used=[]
    full_bodies=[("Sun",*full_project(0j),3)]
    for i,((z,_),name) in enumerate(zip(ds+outer,names)):
        fx,fy=full_project(z)
        radius=[1,1,1,1,3,2,2,2,2][i]
        if name!="Pluto" and any(math.hypot(fx-u,fy-v)<radius+s+1 for u,v,s in used):
            radius=1
        used.append((fx,fy,radius))
        full_bodies.append((name,fx,fy,radius))
        _planet(p,name,fx,fy,radius)
    p.restore()

    raw.flush()
    cr.save();cr.scale(PIX,PIX)
    cr.set_source_surface(raw,0,0);cr.get_source().set_filter(cairo.FILTER_NEAREST);cr.paint()
    cr.restore()
    _txt(cr,10,22,"INNER ORBITS",GOLD,13.,True)
    sub="PIXEL SKY / TOP-DOWN"
    if allow_extended and not 1800<=now.year<2050:
        sub="PLANET MODEL EXTRAPOLATED"
    if not shared_sky or (allow_extended and not 1800<=now.year<2050):
        _txt(cr,422,22,sub,VIOLET,9.3,False,"right")
    _label_planets(cr,[(n,x*PIX,y*PIX,r*PIX) for n,x,y,r in draw],(7,35,428,517 if shared_sky else 484))
    if trails:
        good=next((str(n) for n,points in trails if points),"").strip()
        if good:
            _txt(cr,421,480,good[:44],GOLD,10.4,True,"right")
    elif not shared_sky:
        _txt(cr,10,480,"ORBITS IN AU / TOP-DOWN / REAL TIME",ASH,9.4)
    utc_label=now.strftime("%Y-%m-%d %H:%M:%S UTC")
    delhi=now.astimezone(orbits["DELHI_ZONE"]).strftime("%m/%d %H:%M")
    if shared_sky:
        pac_label=now.astimezone(orbits["PACIFIC_ZONE"]).strftime("%m/%d %H:%M:%S PT")
        _txt(cr,10,535,pac_label,GOLD,12,True)
        next_x=10+cr.text_extents(pac_label).x_advance
        _txt(cr,next_x,535,"  "+chr(0x2022)+f"  {delhi} IST",GOLD,11.5)
    else:
        _txt(cr,10,511,utc_label,GOLD,12,True)
        pac=now.astimezone(orbits["PACIFIC_ZONE"]).strftime("%m/%d %H:%M")
        _txt(cr,10,533,f"Pacific {pac}  |  New Delhi {delhi}",GOLD,11.5)
    _txt(cr,450,23,"EARTH / MOON",GOLD,11,True)
    _txt(cr,680,46,f"{round(km/1000)*1000:,} km / zoom",VIOLET,9.3,False,"right")
    words=phase.split(" ",1)
    _txt(cr,625,183,words[0],PALE,10.7,True,"center")
    _txt(cr,625,199,words[-1] if len(words)>1 else "",PALE,10.7,True,"center")
    pct="<0.1%" if 0<lit<.0005 else f"{100*lit:.1f}%"
    _txt(cr,625,222,pct,GOLD,12,True,"center")
    _txt(cr,625,237,"lit",VIOLET,9.7,False,"center")
    _txt(cr,450,281,"SOLAR SYSTEM / 8 + PLUTO",GOLD,11,True)
    _paint_callouts(cr,tuple(full_bodies))
    egg="OBJECT 10: SEARCHING..."
    if shared_sky:
        cr.save()
        _font(cr,10.3,True)
        # Anchor the reflected ink edge, not the advance width, to the margin.
        bearing=cr.text_extents(egg).x_bearing
        cr.translate(685+bearing,541)
        cr.scale(-1,1)
        _txt(cr,0,0,egg,GOLD,10.3,True)
        cr.restore()
    else:
        _txt(cr,450,535,egg,GOLD,10.3,True)
    cr.restore()
