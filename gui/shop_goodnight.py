#!/usr/bin/env python3
"""Chop's Shop closing credits: diagonal ink and art wipes, then a live iris."""
import math
from typing import NamedTuple

import cairo

WAVE = 16.2
INK_LAG = .48
INK_WINDOW = 1.75
ART_LAG = INK_LAG + INK_WINDOW + .18
ART_WINDOW = 1.32
IRIS_BEGIN = 20.0
IRIS_HOLD = 22.35
MIN_RELEASE = 23.35
CLOSE = 1.00
SCRAMBLES = "ABCDEGHKMNPRTVXY234578+=*"


def clamp(v):
    return max(0., min(1., v))


def ease(v):
    v = clamp(v)
    return v*v*(3-2*v)


def phase(x, y, width, height):
    """A screen-normalized wave: zero at top-right, one at bottom-left."""
    return clamp(((1-x/width) + y/height)*.5)


class Timing:
    def __init__(self, started):
        self.started = started
        self.released = None

    def release(self, now):
        if self.released is None:
            self.released = now

    def close_at(self):
        if self.released is None:
            return math.inf
        return max(MIN_RELEASE, self.released-self.started)

    def dark(self, age):
        return age >= self.close_at()+CLOSE


class Glyph(NamedTuple):
    x: float
    y: float
    text: str
    color: tuple
    font: cairo.ScaledFont
    matrix: cairo.Matrix
    clips: tuple
    offset_x: float
    offset_y: float


class Pen:
    """Record glyphs in their true font, coordinates and clip, rather than OCR.
    All other commands draw the artwork through the original Cairo context.
    """
    def __init__(self, ctx, glyphs, x=0, y=0):
        self.ctx, self.glyphs, self.x, self.y = ctx, glyphs, x, y

    def __getattr__(self, name):
        return getattr(self.ctx, name)

    def show_text(self, value):
        if not value:
            return
        ctx = self.ctx
        x, y = ctx.get_current_point()
        try:
            clips = tuple(ctx.copy_clip_rectangle_list())
        except cairo.Error:
            clips = (ctx.clip_extents(),)
            clips = tuple((x0,y0,x1-x0,y1-y0) for x0,y0,x1,y1 in clips)
        self.glyphs.append(Glyph(x,y,value,ctx.get_source().get_rgba(),
                             ctx.get_scaled_font(),ctx.get_matrix(),clips,self.x,self.y))
        e = ctx.text_extents(value)
        ctx.move_to(x+e.x_advance,y+e.y_advance)


def ink_age(age,x,y,w,h):
    return age - INK_LAG - WAVE*phase(x,y,w,h)


def draw_ink(cr, glyphs, age, w, h):
    turn = int(age*8)
    for g in glyphs:
        xa, ya = g.matrix.transform_point(g.x,g.y)
        xa += g.offset_x
        ya += g.offset_y
        approx = len(g.text)*14*max(.75,abs(g.matrix.xx))
        lo = min(ink_age(age,xa-approx,ya,w,h),ink_age(age,xa+approx,ya,w,h))
        hi = max(ink_age(age,xa-approx,ya,w,h),ink_age(age,xa+approx,ya,w,h))
        if lo >= INK_WINDOW:
            continue
        cr.save()
        try:
            cr.translate(g.offset_x,g.offset_y)
            cr.transform(g.matrix)
            for rect in g.clips:
                cr.rectangle(*rect)
            if g.clips:
                cr.clip()
            cr.set_scaled_font(g.font)
            r, gr, b, a = g.color
            if hi <= 0:
                cr.set_source_rgba(r,gr,b,a)
                cr.move_to(g.x,g.y)
                cr.show_text(g.text)
                continue
            # These dashboard labels use a fixed-width font. Preserve each
            # cell's position, even for a reflected glyph run.
            dx = cr.text_extents("M").x_advance
            for i,ch in enumerate(g.text):
                if ch.isspace():
                    continue
                gx = g.x + dx*i
                px, py = g.matrix.transform_point(gx,g.y)
                ga = ink_age(age,px+g.offset_x,py+g.offset_y,w,h)
                if ga >= INK_WINDOW:
                    continue
                if ga > 0:
                    seed = int(px)*31 + int(py)*53 + turn*17 + i*11
                    ch = SCRAMBLES[(seed ^ (seed>>5)) % len(SCRAMBLES)]
                cr.set_source_rgba(r,gr,b,a*(1-ease((ga-.07)/(INK_WINDOW-.07))))
                cr.move_to(gx,g.y)
                cr.show_text(ch)
        finally:
            cr.restore()


def reveal(cr, surface, age, lag, duration, w, h):
    """Mask the separate ink-rule or art plane in linear device space."""
    if age >= lag + WAVE + duration:
        return
    cr.set_source_surface(surface,0,0)
    if age <= lag:
        cr.paint()
        return
    edge = (age-lag)/WAVE
    low = edge-duration/WAVE
    ax, ay = -.5/w, .5/h
    n = ax*ax + ay*ay
    ramp = cairo.LinearGradient(w,0,w+ax/n,ay/n)
    if edge <= 0 or low >= 1:
        if edge <= 0:
            cr.paint()
        return
    # Smooth-step sampled into the mask. Keep the unvisited art fully opaque.
    for i in range(9):
        u=i/8
        pos=low+(edge-low)*u
        if 0 <= pos <= 1:
            ramp.add_color_stop_rgba(pos,0,0,0,ease(u))
    for pos in (0,1):
        ramp.add_color_stop_rgba(pos,0,0,0,ease((pos-low)/(edge-low)))
    cr.mask(ramp)


def iris_radius(age, timing, full, hold):
    if age < IRIS_BEGIN:
        return full
    if age < IRIS_HOLD:
        return full+(hold-full)*ease((age-IRIS_BEGIN)/(IRIS_HOLD-IRIS_BEGIN))
    if age < timing.close_at():
        return hold
    return hold*(1-ease((age-timing.close_at())/CLOSE))


def vignette(cr, w, h, x, y, age, timing):
    if age < IRIS_BEGIN:
        return
    cr.set_source_rgb(0,0,0)
    if timing.dark(age):
        cr.paint()
        return
    # Pull the camera to the pet, not the pet to the camera.
    u=ease((age-IRIS_BEGIN)/(IRIS_HOLD-IRIS_BEGIN))
    cx=w/2+(x-w/2)*u
    cy=h/2+(y-h/2)*u
    full=math.hypot(w,h)*.61
    hold=96*min(w/1920,h/1072)
    radius=max(.01,iris_radius(age,timing,full,hold))
    feather=max(.005,min(radius*.72,35*min(w/1920,h/1072)))
    brush=cairo.RadialGradient(cx,cy,radius-feather,cx,cy,radius)
    brush.add_color_stop_rgba(0,0,0,0,0)
    brush.add_color_stop_rgba(.30,0,0,0,.09)
    brush.add_color_stop_rgba(.70,0,0,0,.80)
    brush.add_color_stop_rgba(1,0,0,0,1)
    cr.set_source(brush)
    cr.paint()
