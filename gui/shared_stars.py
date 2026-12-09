"""The Solar Instrument twinkle recipe on a dashboard-wide three-pixel grid."""
from functools import lru_cache
import math
import random
import cairo

PIX = 3
TICK_HZ = 6
REFERENCE_AREA = (144-6)*(161-15)
PALETTE = ("452d49","523756","624768","83668c","bca1ba","573e60","462d49","493452")

def original_count(originals):
    area = 52*28
    sparse = min(36, max(5, area//62))
    dense = min(len(originals), max(5, area//7))
    return round(sparse + .30*(dense-sparse))

@lru_cache(maxsize=4)
def _layout(originals, w, h, corner_x, corner_y):
    # Equal-area strata across the complete logical plane. The Corner is
    # clipped after projection so the density outside it is not redistributed.
    count = round(1.10*original_count(originals)*w*h/REFERENCE_AREA)
    cols = max(1, math.ceil(math.sqrt(count*w/h)))
    rows = math.ceil(count/cols)
    randomizer = random.Random(514929)
    choices = list(originals)
    result = []
    for k in range(count):
        if k%len(originals) == 0:
            randomizer.shuffle(choices)
        fx, fy, dx, dy, period, offset, size, shape = choices[k%len(choices)]
        zone = int((k+.5)*cols*rows/count)
        # A separate phase per instance prevents repeated stars pulsing in sync.
        result.append((zone%cols,zone//cols,fx,fy,dx,dy,period,
                       (offset+randomizer.random())%1,size,shape))
    return cols, rows, tuple(result)

@lru_cache(maxsize=2)
def _frame(originals, w, h, corner_x, corner_y, tick):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
    cr = cairo.Context(surf)
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    cols, rows, stars = _layout(originals,w,h,corner_x,corner_y)
    t = tick/TICK_HZ
    dots = [[] for _ in PALETTE]
    for col,row,fx,fy,dx,dy,period,offset,size,shape in stars:
        x = round((col+fx+.19*math.sin(math.tau*((t/dx+offset)%1)))*w/cols)
        y = round((row+fy+.19*math.cos(math.tau*((t/dy+offset)%1)))*h/rows)
        wave = .5+.5*math.cos(math.tau*((t/period+offset)%1))
        if wave <= .24: continue
        pulse = ((wave-.24)/.76)**shape
        level = min(size-1,int(pulse*size))
        dots[level].append((x,y))
        if level >= 3:
            dots[5 if level==4 else 6].extend(((x+1,y),(x-1,y),(x,y+1),(x,y-1)))
        if level==4 and pulse>.92:
            dots[7].extend(((x,y+2),(x,y-2)))
    for i in (7,6,5,0,1,2,3,4):
        rgb = tuple(int(PALETTE[i][ix:ix+2],16)/255 for ix in (0,2,4))
        cr.set_source_rgba(*rgb,.70)
        for x,y in dots[i]:
            cr.rectangle(x,y,1,1)
        cr.fill()
    return surf

def paint(cr, originals, width, height, corner_x, corner_y, seconds):
    w,h = math.ceil(width/PIX),math.ceil(height/PIX)
    frame = _frame(tuple(originals),w,h,corner_x,corner_y,int(seconds*TICK_HZ))
    cr.save()
    # Use exact logical coordinates: no star or halo can bleed into the room.
    cr.rectangle(0,0,width,corner_y)
    cr.rectangle(corner_x,corner_y,width-corner_x,height-corner_y)
    cr.clip()
    cr.scale(PIX,PIX)
    cr.set_source_surface(frame)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
