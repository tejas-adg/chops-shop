"""Short post-opening transition; no polling, network or storage on this path."""
import cairo
from datetime import date

DURATION=3.2
# Pacific date of the original graphical opening (v1.0.4).
OPENING_CALENDAR_DATE=date(2026,12,9)


def progress(elapsed):
    x=max(0.,min(1.,elapsed/DURATION))
    return x*x*(3.-2.*x)


def mix(cr, old, new, x, y, amount):
    """Blend premultiplied pixels without darkening transparent artwork."""
    def source(s):
        cr.set_source_surface(s,x,y)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.save()
    cr.rectangle(x,y,new.get_width(),new.get_height())
    cr.clip()
    if old is None or old is new or amount>=1.:
        source(new)
        cr.paint()
    elif amount<=0.:
        source(old)
        cr.paint()
    else:
        cr.push_group()
        source(old)
        cr.paint_with_alpha(1-amount)
        cr.set_operator(cairo.OPERATOR_ADD)
        source(new)
        cr.paint_with_alpha(amount)
        cr.pop_group_to_source()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.paint()
    cr.restore()


def glyph_key(g):
    x, y = g.matrix.transform_point(g.x, g.y)
    return round(x+g.offset_x,1), round(y+g.offset_y,1)


def _draw(cr, g, value, alpha=1.):
    if not value.strip() or alpha<=0:
        return
    cr.save()
    cr.translate(g.offset_x,g.offset_y)
    cr.transform(g.matrix)
    for rect in g.clips:
        cr.rectangle(*rect)
    if g.clips:
        cr.clip()
    cr.set_scaled_font(g.font)
    r, green, b, a = g.color
    cr.set_source_rgba(r,green,b,a*alpha)
    cr.move_to(g.x,g.y)
    cr.show_text(value)
    cr.restore()


def ink(cr, old, new, amount):
    """Keep stable runs literally unchanged; only changed glyphs roll."""
    from shop_goodnight import SCRAMBLES
    if amount<=0:
        for g in old:
            _draw(cr,g,g.text)
        return
    if amount>=1:
        for g in new:
            _draw(cr,g,g.text)
        return
    previous = {glyph_key(g):g for g in old}
    for g in new:
        key=glyph_key(g)
        before=previous.pop(key,None)
        if before is not None and before.text==g.text:
            if before.color != g.color:
                rgba=tuple(a+(b-a)*amount for a,b in zip(before.color,g.color))
                g=g._replace(color=rgba)
            _draw(cr,g,g.text)
            continue
        salt=round(key[0])*31+round(key[1])*53
        a=before.text if before is not None else ""
        b=g.text
        # Compare cells, not words: dates, temperatures and ticker values
        # keep the unaffected digits and punctuation steady.
        u=max(0.,min(1.,(amount-(salt%17)/95)/.80))
        if before is not None and u<=0:
            _draw(cr,before,a)
        elif u>=1:
            _draw(cr,g,b)
        else:
            glyph=before if before is not None and u<.5 else g
            chars=[]
            for i,(x,y) in enumerate(zip(a.ljust(max(len(a),len(b))),
                                         b.ljust(max(len(a),len(b))))):
                if x==y:
                    chars.append(x)
                    continue
                j=(salt+i*71)%19/19
                spin=SCRAMBLES[(salt+i*11+int(u*40)*17)%len(SCRAMBLES)]
                if u < .20+j*.22:
                    chars.append(x)
                elif u > .58+j*.22:
                    chars.append(y)
                else:
                    chars.append(spin)
            _draw(cr,glyph,"".join(chars).rstrip(),min(1.,u*5) if before is None else 1.)
    for key,g in previous.items():
        salt=round(key[0])*31+round(key[1])*53
        u=max(0.,min(1.,(amount-(salt%17)/95)/.80))
        scrambled="".join(ch if ch.isspace() or u<.18 else
                          SCRAMBLES[(salt+i*23+int(u*36)*13)%len(SCRAMBLES)]
                          for i,ch in enumerate(g.text))
        _draw(cr,g,scrambled,min(1.,(1-u)*2))


class ScenePen:
    """Record panel ink into scene coordinates, not physical display pixels."""
    def __new__(cls, cr, out):
        from shop_goodnight import Pen
        inverse=cr.get_matrix()
        inverse.invert()
        class Normalized(Pen):
            def show_text(self,value):
                super().show_text(value)
                if value:
                    g=out[-1]
                    out[-1]=g._replace(matrix=g.matrix * inverse)
        return Normalized(cr,out)
