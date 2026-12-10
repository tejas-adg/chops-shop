"""Afterglow's eight-octant ring, drawn in the Corner's native logical pixels."""
from functools import lru_cache
from math import atan2, cos, hypot, tau

import cairo
from pixel_corner_motion import DISPLAY_LEFT

# Shared with the interaction target; the antenna is on the far-right shoulder.
X, Y, W, H = DISPLAY_LEFT, 8, 30, 18
SHELF_X, SHELF_W = X-2, W+4
TUNE_X = X+4
WEDGES = 48


def rect(cr,x,y,w,h,c):
    cr.set_source_rgb(*rgb(c))
    cr.rectangle(x,y,w,h)
    cr.fill()


@lru_cache(maxsize=128)
def rgb(c):
    return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))


def poly(cr, points, ink):
    cr.set_source_rgb(*rgb(ink))
    cr.move_to(*points[0])
    for point in points[1:]:
        cr.line_to(*point)
    cr.close_path()
    cr.fill()


def squircle(cr, x,y,w,h, ink):
    # Soft corner steps without any half-lit pixels at native resolution.
    poly(cr, [(x+2,y),(x+w-2,y),(x+w-1,y+1),(x+w,y+3),
              (x+w,y+h-3),(x+w-1,y+h-1),(x+w-2,y+h),(x+2,y+h),
              (x+1,y+h-1),(x,y+h-3),(x,y+3),(x+1,y+1)],ink)


def draw_shell(cr):
    x,y=X,Y
    rect(cr,SHELF_X,27,SHELF_W,2,"593955")
    rect(cr,SHELF_X+1,27,SHELF_W-2,1,"8d606d")
    rect(cr,SHELF_X+3,29,3,2,"442b46")
    rect(cr,SHELF_X+SHELF_W-6,29,3,2,"442b46")
    rect(cr,x+4,24,5,3,"654960")
    rect(cr,x+22,24,5,3,"654960")
    poly(cr,[(x+23,y+1),(x+24,y+1),(x+29,y-4),(x+29,y-6),(x+28,y-6),(x+28,y-4)],
         "ac86a1")
    rect(cr,x+28,y-6,2,1,"e8b99a")
    squircle(cr,x+1,y+1,W,H-1,"171022")
    squircle(cr,x,y,W,H-1,"806279")
    squircle(cr,x+1,y+1,W-2,H-3,"1c152a")
    rect(cr,x+3,y,19,1,"b88b99")
    rect(cr,x+4,y+1,17,1,"37243d")
    rect(cr,x+23,y+4,1,9,"302239")
    for dy in (5,7,9,11):
        rect(cr,x+25,y+dy,2,1,"59425e")


# Six adjacent logarithmic FFT bands drive each of the eight screen octants.
OCTANTS = 8
CENTRE = (X+12,Y+8)
MAX_RADIUS = 7
PALETTE=("f8cb90","f1b082","eea1a0","d88cb8","b680ce","ad87d9","d99bd2","f6baa6")
def polar_samples():
    for dx in range(-MAX_RADIUS,MAX_RADIUS+1):
        for dy in range(-MAX_RADIUS,MAX_RADIUS+1):
            distance=hypot(dx,dy)
            if not 0 < distance <= MAX_RADIUS:
                continue
            phase=(atan2(dy,dx)+tau/4+tau/16)%tau/(tau/8)
            octant=int(phase)
            # A raised cosine is a bell with flat ends, so adjoining sectors
            # meet without a sudden change in radius or slope.
            bell=.5-.5*cos(tau*(phase-octant))
            yield dx,dy,distance,octant,bell


PIXELS=tuple(polar_samples())


def octant_levels(bands):
    if len(bands)!=WEDGES:
        return (0.,)*OCTANTS
    def lift(level):
        return max(0.,min(1.,(level-.035)/.965))**.62
    return tuple(lift(max(bands[i:i+6])) for i in range(0,WEDGES,6))


def draw_signal(cr, bands, awake):
    levels=octant_levels(bands)
    energy=max(levels)
    cx,cy=CENTRE
    dark=rgb("1c152a")
    dot_strength=max(0.,1-energy*3)
    if dot_strength:
        cr.set_source_rgb(*(a+(b-a)*dot_strength for a,b in zip(dark,rgb("f8cb90"))))
        cr.rectangle(cx,cy,1,1)
        cr.fill()
    if energy:
        # Every wedge shares the wake-up from the centre, then follows its own
        # spectrum level. Fractional brightness makes subpixel motion visible.
        base_radius=1.0+2.6*energy
        cr.save()
        cr.rectangle(X+2,Y+1,21,H-3)
        cr.clip()
        for dx,dy,distance,sector,bell in PIXELS:
            radius=base_radius+3.4*levels[sector]*bell
            strength=min(1.,energy*3.5,max(0.,1.17-abs(distance-radius)))
            if strength < .04:
                continue
            tint=rgb(PALETTE[sector])
            cr.set_source_rgb(*(a+(b-a)*strength for a,b in zip(dark,tint)))
            cr.rectangle(cx+dx,cy+dy,1,1)
            cr.fill()
        cr.restore()
    rect(cr,X+25,Y+13,1,1,"a8e6a4" if awake or energy>.08 else "70bb88")


EXIT_DURATION = 1.45


def smoothstep(f):
    f=max(0.,min(1.,f))
    return f*f*(3-2*f)


def exit_edges(age):
    """The front reaches the glass first; the delayed back thins the ring."""
    outer=.5+6.5*smoothstep(age/.78)
    inner=6.76*smoothstep((age-.16)/1.16)
    return outer,inner


def draw_exit(cr, age):
    """Paint the powered-off LED and a two-edge pulse behind the glass."""
    rect(cr,X+25,Y+13,1,1,"f27478")
    if age>=EXIT_DURATION:
        return
    cx,cy=CENTRE
    outer,inner=exit_edges(age)
    fade=1-smoothstep((age-.94)/(EXIT_DURATION-.94))
    ink=rgb("f8cb90")
    cr.save()
    cr.rectangle(X+2,Y+1,21,H-3)
    cr.clip()
    for dx,dy,distance in ((0,0,0.), *((x,y,r) for x,y,r,_,_ in PIXELS)):
        coverage=min(1.,outer+.5-distance,distance+.7-inner)
        if coverage<=0:
            continue
        cr.set_source_rgba(*ink,coverage*fade)
        cr.rectangle(cx+dx,cy+dy,1,1)
        cr.fill()
    cr.restore()
