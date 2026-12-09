#!/usr/bin/env python3
"""Live top-down inner planets. NASA/JPL SSD approximate positions, table 1.
https://ssd.jpl.nasa.gov/planets/approx_pos.html
Earth marker uses Earth-Moon barycenter; UTC approximates ephemeris time.
"""
import argparse
import curses
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PACIFIC_ZONE = ZoneInfo("America/Los_Angeles")
DELHI_ZONE = ZoneInfo("Asia/Kolkata")
import math as m
import random

TABLE = [
 ('Mercury', (0.38709927,.20563593,7.00497902,252.25032350,77.45779628,48.33076593),
             (.00000037,.00001906,-.00594749,149472.67411175,.16047689,-.12534081)),
 ('Venus', (.72333566,.00677672,3.39467605,181.97909950,131.60246718,76.67984255),
           (.00000390,-.00004107,-.00078890,58517.81538729,.00268329,-.27769418)),
 ('Earth', (1.00000261,.01671123,-.00001531,100.46457166,102.93768193,0.),
           (.00000562,-.00004392,-.01294668,35999.37244981,.32327364,0.)),
 ('Mars', (1.52371034,.09339410,1.84969142,-4.55343205,-23.94362959,49.55953891),
          (.00001847,.00007882,-.00813131,19140.30268499,.44441088,-.29257343)),
]
# JPL approximate Keplerian table, plus the Pluto row in Standish & Williams,
# Explanatory Supplement to the Astronomical Almanac, table 8.10.2.
OUTER = [
 ('Jupiter', (5.20288700,.04838624,1.30439695,34.39644051,14.72847983,100.47390909),
             (-.00011607,-.00013253,-.00183714,3034.74612775,.21252668,.20469106)),
 ('Saturn', (9.53667594,.05386179,2.48599187,49.95424423,92.59887831,113.66242448),
            (-.00125060,-.00050991,.00193609,1222.49362201,-.41897216,-.28867794)),
 ('Uranus', (19.18916464,.04725744,.77263783,313.23810451,170.95427630,74.01692503),
            (-.00196176,-.00004397,-.00242939,428.48202785,.40805281,.04240589)),
 ('Neptune', (30.06992276,.00859048,1.77004347,-55.12002969,44.96476227,131.78422574),
             (.00026291,.00005105,.00035372,218.45945325,-.32241464,-.00508664)),
 ('Pluto', (39.48211675,.24882730,17.14001206,238.92903833,224.06891629,110.30393684),
           (-.00031596,.00005170,.00004818,145.20780515,-.04062942,-.01183482)),
]
def orbit(t, base, rates):
    a,e,i,L,p,n = [v+t*r for v,r in zip(base,rates)]
    i,w,n = map(m.radians,(i,p-n,n))
    M = m.radians((L-p+180)%360-180)
    E = M
    for _ in range(8):
        E -= (E-e*m.sin(E)-M)/(1-e*m.cos(E))
    def point(angle):
        x=a*(m.cos(angle)-e)
        y=a*m.sqrt(1-e*e)*m.sin(angle)
        u=m.cos(w)*x-m.sin(w)*y
        v=(m.sin(w)*x+m.cos(w)*y)*m.cos(i)
        return complex(m.cos(n)*u-m.sin(n)*v,m.sin(n)*u+m.cos(n)*v)
    return point(E), [point(m.tau*j/320) for j in range(320)]

# Each drawing is literal printable ASCII, not a font glyph or image.
SPRITES = {
 'Sun':     [r"\ | /",r" .-. ",r"-(@)-",r" '-' ",r"/ | \\"[:-1]],
 'Mercury': [" . ","(o)"," ' "],
 'Venus':   [" .-. ","(===)"," '-' "],
 'Earth':   [" .-. ","(~#~)"," '-' "],
 'Mars':    [" .-. ","(.:.)"," '-' "],
}
def moon_vector(t):
    # Approximate Astronomical Almanac series, reproduced in NASA NTRS 19890004071.
    def trig(fn, terms):
        return sum(a*fn(m.radians((b+c*t)%360)) for a,b,c in terms)
    longitude = 218.32 + (481267.833-1.397)*t + trig(m.sin, [
        (6.29,134.9,477198.85),(-1.27,259.2,-413335.38),
        (.66,235.7,890534.23),(.21,269.9,954397.70),
        (-.19,357.5,35999.05),(-.11,186.6,966404.05)])
    latitude = trig(m.sin, [(5.13,93.3,483202.03),(.28,228.2,960400.87),
                            (-.28,318.3,6003.18),(-.17,217.6,-407332.20)])
    parallax = .9508 + trig(m.cos, [(.0518,134.9,477198.85),(.0095,259.2,-413335.38),
                                    (.0078,235.7,890534.23),(.0028,269.9,954397.70)])
    km = 6378.137/m.sin(m.radians(parallax))
    length = km*m.cos(m.radians(latitude))
    theta=m.radians(longitude%360)
    return length*complex(m.cos(theta),m.sin(theta)),km,km*m.sin(m.radians(latitude))

def moon_phase(lunar, km, lunar_z, earth):
    """Geocentric phase label and projected sunlit fraction (no eclipses)."""
    sun = -earth * 149597870.7
    elong_deg = m.degrees(m.atan2((lunar*sun.conjugate()).imag,
                                  (lunar*sun.conjugate()).real)) % 360
    # At the Moon, take the angle between the directions to Earth and Sun.
    toward_sun=sun-lunar
    cosine=(-(toward_sun*lunar.conjugate()).real+lunar_z*lunar_z)/(km*m.hypot(abs(toward_sun),lunar_z))
    lit = (1 + max(-1.0,min(1.0,cosine)))/2
    major = ('New Moon','First Quarter','Full Moon','Last Quarter')
    for i,name in enumerate(major):
        if abs((elong_deg - 90*i + 180) % 360 - 180) <= 1:
            return name,lit,elong_deg<180
    return ('Waxing Crescent','Waxing Gibbous','Waning Gibbous','Waning Crescent')[int(elong_deg//90)],lit,elong_deg<180

def phase_disk(put, cx, cy, lit, waxing):
    # Sample a projected sphere in each character cell. Use a fixed
    # north-up-style view; the lit side is right when waxing, left when waning.
    along_view=2*lit-1
    across=(1 if waxing else -1)*m.sqrt(max(0.0,1-along_view**2))
    shades=" .:-=+*#@"
    bright=0
    for row in range(-2,3):
        for col in range(-5,6):
            inside=light=0
            for sy in range(8):
                ny=(row+(sy+.5)/8-.5)/2.475
                for sx in range(8):
                    nx=(col+(sx+.5)/8-.5)/4.95
                    r2=nx*nx+ny*ny
                    if r2<=1:
                        inside+=1
                        if across*nx+along_view*m.sqrt(1-r2)>0:
                            light+=1
            if inside>=6:
                if row in (-2,2):
                    put(cx+col,cy+row,':' if row==-2 else '.',7)
                    continue
                shade=round((len(shades)-1)*light/64)
                if shade:
                    bright+=1
                    put(cx+col,cy+row,shades[shade],1)
                else:
                    put(cx+col,cy+row,':' if inside<48 else '.',2)
    if not bright and lit>0.0005:
        put(cx+(5 if waxing else -5),cy,"'",1)

def whole_system(put, x, top, t, rot, inner):
    width = 30
    def label(y, s, color=2):
        put(x,top+y,'|'+s.center(width-2)+'|',color)
    edge='+'+'-'*(width-2)+'+'
    put(x,top,edge,2)
    label(1,'SOLAR SYSTEM / 8 + PLUTO',1)
    for y in range(2,13):
        label(y,'')
    cx,cy=x+14,top+7
    def dot(p):
        z=p*rot
        return cx+round(2.03*m.log1p(abs(z)/.20)*m.cos(m.atan2(z.imag,z.real))),cy-round(1.00*m.log1p(abs(z)/.20)*m.sin(m.atan2(z.imag,z.real)))
    objects=inner+[orbit(t,b,r) for _,b,r in OUTER]
    for _,ring in objects[4:]:
        for p in ring[::2]:
            a,b=dot(p)
            if x+1<=a<x+width-1 and top+2<=b<=top+12:
                put(a,b,'.',2)
    occupied={(cx,cy)}
    put(cx,cy,'*',1)
    for i,((p,_),glyph) in enumerate(zip(objects,'mveaJSUNp')):
        a,b=dot(p)
        # Char-grid rounding sometimes puts two distinct bodies in one cell;
        # move the glyph one cell if necessary to keep the map legible.
        options=[(dx,dy) for dy in range(-2,3) for dx in range(-2,3)]
        for dx,dy in sorted(options,key=lambda z:z[0]**2+4*z[1]**2):
            q=(a+dx,b+dy)
            if q not in occupied and x+1<=q[0]<x+width-1 and top+2<=q[1]<=top+12:
                occupied.add(q)
                put(*q,glyph,(3,4,5,6,4,1,5,5,3)[i])
                break
    label(13,'')
    label(14,'m/v/e/a = inner planets')
    label(15,'J/S/U/N  p = Pluto')
    label(16,'OBJECT 10: SEARCHING...',1)
    # An underscore sits at the bottom of the last text cell, unlike a dash.
    put(x,top+17,'|'+'_'*(width-2)+'|',2)

def make_stars():
    rng=random.Random(73140)
    return tuple((rng.uniform(.2,.8),rng.uniform(.2,.8),
                  rng.uniform(16,48),rng.uniform(19,65),
                  rng.uniform(1.25,18),rng.random(),
                  rng.choices((1,2,3,4,5),weights=(27,24,24,17,8))[0],
                  rng.uniform(.50,2.5)) for _ in range(224))

STARS=make_stars()

def starfield(put,w,h,seconds):
    # Decorative, not a catalog: one persistent position/velocity per star.
    # Paint these before the orbits, sprites and labels, and never in the insets.
    span_x,span_y=w-2,h-6
    area=span_x*span_y
    sparse=min(36,max(5,area//62))
    dense=min(len(STARS),max(5,area//7))
    count=round(sparse+.30*(dense-sparse))
    # Stratified random placement leaves fewer empty patches over time.
    cols=max(1,m.ceil(m.sqrt(count*span_x/span_y)))
    nrows=m.ceil(count/cols)
    dx,dy=span_x/cols,span_y/nrows
    for k,(fx,fy,drift_x,drift_y,period,offset,size,shape) in enumerate(STARS[:count]):
        zone=int((k+.5)*cols*nrows/count)
        tx=fx+.19*m.sin(m.tau*((seconds/drift_x+offset)%1))
        ty=fy+.19*m.cos(m.tau*((seconds/drift_y+offset)%1))
        x=1+int((zone%cols+tx)*dx)
        y=2+int((zone//cols+ty)*dy)
        wave=.5+.5*m.cos(m.tau*((seconds/period+offset)%1))
        if wave<=.24:
            continue
        pulse=((wave-.24)/.76)**shape
        level=min(size-1,int(pulse*size))
        glyph=".':*+"[level]
        # Only the rare largest stars gain a one-cell halo at peak.
        if size==5 and pulse>.996:
            for sx,sy in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if 1<=sx<w-1 and 2<=sy<h-4:
                    put(sx,sy,'.',8)
        put(x,y,glyph,9 if glyph=='+' else 8)

def frame(w,h,now):
    rows=[[(' ',0)]*w for _ in range(h)]
    def put(x,y,s,c=0):
        if 0<=y<h:
            for k,ch in enumerate(s):
                if 0<=x+k<len(rows[y]): rows[y][x+k]=(ch,c)
    put(1,0,'INNER ORBITS',1)
    if w<24 or h<10:
        put(1,2,'Enlarge this pane.',1)
        return rows
    if not 1800 <= now.year < 2050:
        put(1,3,'Check clock (model: 1800-2050)',1)
        return rows
    t=(now.timestamp()/86400+2440587.5-2451545)/36525
    datasets = [orbit(t,b,r) for _,b,r in TABLE]
    full_w=w
    solar=w>=75 and h>=34
    inset=w>=69 and h>=16
    if inset: w-=32 if solar else 24
    starfield(put,w,h,now.timestamp()-946728000)
    ox,oy=round(w*.27),max(4,round(h*.27))
    # Screen cells are roughly twice as tall as they are wide.
    # Auto-frame by rotating the whole camera and fitting the visible markers
    # with ONE uniform scale; never bend the relative angles/distances.
    bounds=(ox-4,w-5-ox,2*(oy-3),2*(h-5-oy))
    def fit(angle):
        rot=complex(m.cos(angle),m.sin(angle))
        pts=[p*rot for p,_ in datasets]
        demand=max(max(-p.real/bounds[0],p.real/bounds[1],p.imag/bounds[2],-p.imag/bounds[3]) for p in pts)
        return 0.91/max(demand,1e-9),rot
    scale,rot=max((fit(m.radians(j*2)) for j in range(180)),key=lambda x:x[0])
    def project(p):
        z=p*rot*scale
        return round(ox+z.real),round(oy-z.imag/2)
    for _,arc in datasets:
        for p in arc:
            x,y=project(p)
            if 1<=x<w-1 and 2<=y<h-3:
                put(x,y,'.',2)
    spots=[(ox,oy,'*','Sun',1)]+[(*project(p),name[0] if name!='Mars' else 'R',name,k+3)
                                             for k,((p,_),(name,_,_)) in enumerate(zip(datasets,TABLE))]
    used={(x,y) for x,y,*_ in spots}
    radii={}
    # Keep the true marker center even if a tiny pane needs a one-cell fallback.
    for x,y,c,name,color in spots:
        sprite=SPRITES[name]
        left=x-len(sprite[0])//2
        top=y-len(sprite)//2
        cells={(left+dx,top+dy) for dy,line in enumerate(sprite) for dx in range(len(line))}
        if all(1<=a<w-1 and 2<=b<h-3 for a,b in cells) and not ((used-{(x,y)})&cells):
            used.update(cells)
            for dy,line in enumerate(sprite): put(left,top+dy,line,color)
            radii[name]=(len(sprite[0])//2,len(sprite)//2)
        else:
            put(x,y,c,color)
            radii[name]=(0,0)
    for x,y,c,name,color in spots:
        rx,ry=radii[name]
        label=' '+name
        for a,b in ((x+rx+1,y),(x-rx-len(label),y),(x,y-ry-1),(x,y+ry+1),(x-len(label)+1,y+ry+1)):
            cells={(k,b) for k in range(a,a+len(label))}
            if 1<=a and a+len(label)<w and 2<=b<h-3 and not (used&cells):
                put(a,b,label,color)
                used.update(cells)
                break
    legend=('ASCII / TOP-DOWN / REAL TIME' if all(rx for rx,_ in radii.values())
            else '* Sun  M Mercury  V Venus  E Earth  R Mars')
    if w>len(legend)+2: put(1,h-3,legend,2)
    put(1,h-2,now.strftime('%Y-%m-%d %H:%M:%S UTC'),1)
    pacific=now.astimezone(PACIFIC_ZONE).strftime('%m/%d %H:%M')
    delhi=now.astimezone(DELHI_ZONE).strftime('%m/%d %H:%M')
    if w>=45:
        put(1,h-1,f'Pacific {pacific}  |  New Delhi {delhi}',1)
    elif w>=38:
        put(1,h-1,f'PT {pacific}  |  Delhi {delhi}',1)
    else:
        put(1,h-3,f'Pacific {pacific}',1)
        put(1,h-1,f'New Delhi {delhi}',1)
    lunar,km,lunar_z=moon_vector(t)
    phase,lit,waxing=moon_phase(lunar,km,lunar_z,datasets[2][0])
    moon=lunar*rot
    if inset:
        bx=full_w-22
        put(bx,0,'+--------------------+',2)
        put(bx,1,'| EARTH / MOON       |',1)
        put(bx,2,'|'+f'{round(km/1000)*1000:,} km / zoom'.center(20)+'|',2)
        for y in range(3,15):
            put(bx,y,'|                    |',2)
        put(bx,15,'+--------------------+',2)
        phase_disk(put,bx+6,12,lit,waxing)
        first,last=phase.split(' ',1)
        put(bx+13,10,first.center(8),1)
        put(bx+13,11,last.center(8),1)
        pct='<0.1%' if 0<lit<.0005 else f'{100*lit:.1f}%'
        put(bx+13,13,pct.center(8),3)
        put(bx+13,14,'lit'.center(8),7)
        cx,cy=bx+10,6
        for j in range(80):
            angle=j*m.tau/80
            put(round(cx+4.8*m.cos(angle)),round(cy+2.4*m.sin(angle)),'.',2)
        put(cx-1,cy,'(~)',5)
        put(round(cx+moon.real/83000),round(cy-moon.imag/166000),'o',3)
        if solar: whole_system(put,full_w-30,h-18,t,rot,datasets)
    elif full_w>=39:
        heading=('right','upper right','up','upper left','left','lower left','down','lower right')
        i=round(m.atan2(moon.imag,moon.real)/(m.tau/8))%8
        if full_w>=44: put(26,h-2,'Moon: '+heading[i],3)
    return rows
def live(scr):
    curses.curs_set(0)
    colors=[curses.A_NORMAL]*10
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()
        for i,fg in enumerate((curses.COLOR_YELLOW,curses.COLOR_MAGENTA,curses.COLOR_WHITE,
                              curses.COLOR_YELLOW,curses.COLOR_CYAN,curses.COLOR_RED,curses.COLOR_WHITE),1):
            curses.init_pair(i,fg,-1)
            colors[i]=curses.color_pair(i)|(curses.A_BOLD if i not in (2,7) else curses.A_DIM)
        curses.init_pair(8,curses.COLOR_BLUE,-1)
        curses.init_pair(9,curses.COLOR_WHITE,-1)
        colors[8]=curses.color_pair(8)|curses.A_DIM
        colors[9]=curses.color_pair(9)|curses.A_DIM
    scr.timeout(325)
    while True:
        h,w=scr.getmaxyx()
        scr.erase()
        for y,row in enumerate(frame(w,h,datetime.now(timezone.utc))):
            for x,(ch,c) in enumerate(row):
                if ch==' ':
                    continue
                if (y,x)==(h-1,w-1):
                    # Addch here tries to wrap and can raise at the last row.
                    scr.insch(y,x,ch,colors[c])
                else:
                    scr.addch(y,x,ch,colors[c])
        scr.refresh()
        if scr.getch() in (ord('q'),ord('Q')): return
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--snapshot',nargs=2,type=int,metavar=('COLS','ROWS'))
    p.add_argument('--at',help='ISO timestamp in UTC for snapshots')
    args=p.parse_args()
    if args.snapshot:
        when=datetime.fromisoformat(args.at).replace(tzinfo=timezone.utc) if args.at else datetime.now(timezone.utc)
        for row in frame(*args.snapshot,when):
            print(''.join(ch for ch,_ in row).rstrip())
    else:
        curses.wrapper(live)
