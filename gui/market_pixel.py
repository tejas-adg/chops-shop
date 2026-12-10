"""Native pixel-instrument view over market_core's existing USD feed."""
from functools import lru_cache
import math
import cairo
import market_core as m

_PALETTES = (
    ("#241B2D", "#322133", "#805330", "#FECD78", "#FFF3B6"),
    ("#28182D", "#382038", "#874861", "#F992BA", "#FFE1EF"),
    ("#211C34", "#2D2546", "#59447B", "#B9A0FE", "#E6D9FF"),
)
from shop_theme import CANVAS as _BG
from feed_time import updated
_MID = "#9989B9"
_INK = "#DFD4F0"
_NAME_INK = "#c9ae76"
_NAMES = {
    "BTC-USD": "Bitcoin", "SOL-USD": "Solana", "ETH-USD": "Ethereum",
    "^GSPC": "S&P 500", "^DJI": "Dow Jones Industrial Average",
}


@lru_cache(maxsize=64)
def _rgb(hex_color):
    return tuple(int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _fill(ctx, x, y, w, h, ink, alpha=1):
    ctx.set_source_rgba(*_rgb(ink), alpha)
    ctx.rectangle(x, y, w, h)
    ctx.fill()


def _txt(ctx, x, baseline, value, color, size=12, bold=False, right=False):
    ctx.save()
    ctx.set_antialias(cairo.ANTIALIAS_GRAY)
    ctx.select_font_face("DejaVu Sans Mono", cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ctx.set_source_rgb(*_rgb(color))
    if right:
        x -= ctx.text_extents(value).x_advance
    ctx.move_to(x, baseline)
    ctx.show_text(value)
    ctx.restore()


def _ticker_name(ctx, symbol, label, value, baseline, width):
    """Use font extents, rather than a character count, to reserve quote space."""
    if not label or label.upper() == symbol.upper():
        return
    ctx.save()
    try:
        ctx.select_font_face("DejaVu Sans Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(14)
        x = 23 + ctx.text_extents(symbol).x_advance
        ctx.select_font_face("DejaVu Sans Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(12)
        quote = ctx.text_extents(value)
        right = width - 14 - quote.x_advance + min(0, quote.x_bearing)
        free = right - x - 10
        ctx.set_font_size(11)
        def fits(s):
            ext = ctx.text_extents(s)
            return max(ext.x_advance, ext.x_bearing + ext.width) <= free
        if fits(label):
            fitted = label
        else:
            fitted = ""
            for n in range(len(label)-1, 1, -1):
                candidate = label[:n].rstrip() + "\u2026"
                if fits(candidate):
                    fitted = candidate
                    break
    finally:
        ctx.restore()
    if fitted:
        _txt(ctx, x, baseline, fitted, _NAME_INK, 11)


def _buckets(closes, start, end, columns):
    """Same last-close-per-bucket policy as ASCII; holes are never fabricated."""
    days = (end - start).days
    if days < 1:
        return ()
    vals = {}
    for when, close in closes:
        offset = (m.date.fromisoformat(when) - start).days
        if 0 <= offset < days:
            vals[min(columns - 1, offset * columns // days)] = (offset, close)
    return tuple((column, value[0], value[1]) for column, value in sorted(vals.items()))


def _axis(value):
    return (f"{value / 1000:.1f}k" if value >= 1000 else f"{value:.2f}").removesuffix(".00")


@lru_cache(maxsize=16)
def _lift_chart_ink(ink):
    # Match the map's roughly five-percent lift toward white, in chart pixels only.
    return "#" + "".join(f"{round(255 * (0.95 * channel + 0.05)):02X}" for channel in _rgb(ink))


def _chart(ctx, x, y, width, height, points, palette, equity, *, shared_sky=False):
    back, grid, dull, neon, spark = map(_lift_chart_ink, palette)
    step = 3
    columns = width // step
    levels = height // step
    if shared_sky:
        # Clear just the plot window; leave the card, heading, and scale opaque.
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_CLEAR)
        ctx.rectangle(x,y,width,height)
        ctx.fill()
        ctx.restore()
    _fill(ctx, x, y, width, height, back, .32 if shared_sky else 1)
    if not points:
        _txt(ctx, x + 8, y + height // 2 + 4, "No daily closes in this range", _MID, 11)
        return None

    low = min(p[2] for p in points)
    high = max(p[2] for p in points)
    def point_level(price):
        return levels // 2 if high == low else 2 + round((high - price) * (levels - 5) / (high - low))

    # Between closes, use unaliased square stairs; do not draw through a gap
    # that could be a source outage. In equities, shorter gaps represent
    # ordinary market closures without implying a price on those dates.
    trace = {}
    px = prev_day = py = None
    for column, number, price in points:
        py_now = point_level(price)
        if px is not None and number - prev_day <= max(1, math.ceil((len(points) and (points[-1][1]+1)) / columns)) + (3 if equity else 1):
            for xx in range(px + 1, column):
                trace[xx] = (py, py)
            trace[column] = (min(py, py_now), max(py, py_now))
        else:
            trace[column] = (py_now, py_now)
        px, prev_day, py = column, number, py_now

    ctx.save()
    ctx.rectangle(x, y, width, height)
    ctx.clip()
    for column, (level_top, level_bottom) in trace.items():
        xx = x + column * step
        # A faint uninterrupted tint below the stair leaves the shared sky visible.
        under = (level_bottom + 1) * step
        _fill(ctx, xx, y + under, step, max(0,height-under), dull, .22)
        _fill(ctx, xx, y + level_top * step + step,
              step, (level_bottom - level_top + 1) * step, dull)
        _fill(ctx, xx, y + level_top * step,
              step, (level_bottom - level_top + 1) * step, neon)

    xx = x + px * step
    yy = y + py * step
    _fill(ctx, xx - 2, yy + 1, 7, 3, dull)
    _fill(ctx, xx, yy - 1, 3, 7, dull)
    _fill(ctx, xx, yy, 3, 3, spark)
    ctx.restore()
    return low, high


def _live_snapshot(stamp):
    tick = int(stamp.timestamp()) // m.CYCLE_SECONDS
    ranges = m.RANGES
    selected = ranges[tick % len(ranges)]
    registry = m._registry()
    pages = [registry[index:index + 3] for index in range(0, len(registry), 3)]
    pageno = (tick // len(ranges)) % len(pages)
    today = stamp.date()
    start = m._ranges(today)[selected]
    # Core writes immutable replacement entry dicts under its lock. Hold only
    # references here; the expensive drawing stays entirely outside the lock.
    with m._LOCK:
        entries = [m._state.get(symbol, {}) for symbol, _provider in pages[pageno]]
    core_rows = m.rows(stamp)
    inputs = []
    for ii, ((symbol, _provider), snap) in enumerate(zip(pages[pageno], entries)):
        title = core_rows[1 + ii * 5][0]
        health = core_rows[5 + ii * 5][0].strip()
        closes = snap.get("closes", {})
        points = tuple(sorted((key, val) for key, val in closes.items() if start.isoformat() <= key < today.isoformat()))
        label = _NAMES.get(symbol) or m.display_name((snap.get("quote") or {}).get("name"))
        display_symbol = {"^GSPC": "S&P 500", "^DJI": "Dow Jones"}.get(symbol, symbol) if snap.get("quote") else symbol
        value = title[max(9, len(display_symbol)):].strip()
        inputs.append((symbol, value, health, points, symbol not in m.CRYPTO, label))
    notes = [text for text, _color in core_rows[1 + len(inputs) * 5:] if text]
    fetched = []
    for snap in entries:
        mark = (snap.get("quote") or {}).get("fetched")
        if mark:
            fetched.append(m._stamp(mark).timestamp())
    if notes:
        separator = " " + chr(0x2022) + " "
        notes[0] = separator.join(part.strip() for part in notes[0].split("/"))
        notes[0] += separator + updated(max(fetched,default=0))
    return selected, pageno, len(pages), start, today, tuple(inputs), tuple(notes)


@lru_cache(maxsize=6)
def _surface(width, height, snap, shared_sky=False, capture=None, offset=(0,0)):
    selected, pageno, page_count, start, today, cards, notes = snap
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surf)
    if capture is not None:
        from shop_goodnight import Pen
        ctx = Pen(ctx,capture,*offset)
    ctx.set_antialias(cairo.ANTIALIAS_NONE)
    if not shared_sky:
        _fill(ctx, 0, 0, width, height, _BG)

    for ii, label in enumerate(m.RANGES):
        x = 11 + ii * 48
        active = label == selected
        _fill(ctx, x, 1, 40, 17, "#382540" if active else "#171023")
        if active:
            _fill(ctx, x, 16, 40, 2, "#FFD78D")
        _txt(ctx, x + (13 if len(label) == 2 else 9), 13, label,
             "#FFE7B7" if active else "#AD9DCA", 11, active)
    _txt(ctx, width - 11, 13, f"USD   PAGE {pageno+1}/{page_count}", _MID, 11, right=True)

    first_y = 23
    note_h = 14 * len(notes)
    card_h = max(36, (height - first_y - note_h - 5) // 3)
    for ii, (symbol, value, health, raw, equity, label) in enumerate(cards):
        y = first_y + ii * card_h
        palette = _PALETTES[ii]
        back, grid, dull, neon, spark = palette
        _fill(ctx, 7, y, width-14, card_h-4, back)
        _fill(ctx, 7, y, 2, card_h-4, neon)
        _txt(ctx, 15, y + 15, symbol, spark, 14, True)
        _txt(ctx, width - 14, y + 15, value or "--", _INK, 12, right=True)
        _ticker_name(ctx, symbol, label, value or "--", y + 15, width)
        if health:
            _txt(ctx, width - 14, y + 29, health, _MID, 10, right=True)
        px, cy = 15, y + 23
        pw, ph = (width - 72) // 3 * 3, (card_h - 30) // 3 * 3
        if pw <= 0 or ph < 15:
            continue
        points = _buckets(raw, start, today, pw // 3)
        limits = _chart(ctx, px, cy, pw, ph, points, ("#100C1D", grid, dull, neon, spark), equity, shared_sky=shared_sky)
        if limits:
            low, high = limits
            if high == low:
                _txt(ctx, width - 14, cy + ph // 2 + 4, _axis(high), _MID, 10, right=True)
            else:
                _txt(ctx, width - 14, cy + 14, _axis(high), _MID, 10, right=True)
                _txt(ctx, width - 14, cy + ph - 1, _axis(low), _MID, 10, right=True)

    for ii, note in enumerate(notes):
        # Keep the warning and timestamp on the same line even in the narrow panel.
        size=min(11, (width-22)/(.604*max(1,len(note))))
        _txt(ctx, 11, height - (len(notes) - ii - 1) * 14 - 5, note, _MID, size)
    return surf



def opening_state(now):
    return _live_snapshot(m._as_utc(now))


@lru_cache(maxsize=8)
def _separated(width,height,snap,shared_sky,x,y):
    glyphs=[]
    surf=_surface.__wrapped__(width,height,snap,shared_sky,glyphs,(x,y))
    return surf,tuple(glyphs)


def paint(cr, x, y, width, height, now=None, *, shared_sky=False, shutdown_capture=None,
          opening=None, amount=1., transition_ink=None):
    """Render directly into the Cairo panel. Never performs network or disk I/O."""
    width, height = int(width), int(height)
    if width < 250 or height < 210:
        return
    live=opening_state(now)
    if shutdown_capture is not None:
        # A per-transition glyph list is intentionally not a cache key.
        frame=_surface.__wrapped__(width,height,opening if opening is not None else live,
                                   shared_sky,shutdown_capture,(x,y))
    elif transition_ink is not None:
        # Use the ordinary atomic chart/range switch, not an opacity dip.
        snap=opening if opening is not None and amount<.5 else live
        frame,_=_separated(width,height,snap,shared_sky,x,y)
        _,glyphs=_separated(width,height,live,shared_sky,x,y)
        transition_ink.extend(glyphs)
    else:
        frame=_surface(width,height,live,shared_sky)
    cr.save()
    cr.rectangle(x,y,width,height)
    cr.clip()
    cr.set_source_surface(frame,x,y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
