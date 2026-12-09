"""Nonblocking-display inputs for Chop's Shop weather panel.

API data directly from https://open-meteo.com/en/docs; it is forecast model
output, not a personal weather station. Approximate Morgan Hill city center.
All wire times are Unix seconds in GMT; conversion is display-only.
"""
import datetime as dt
import json
import math
import os
from pathlib import Path
import tempfile
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SOURCE = 'Open-Meteo'
BASE = 'https://api.open-meteo.com/v1/forecast'
TZ = ZoneInfo('America/Los_Angeles')
CACHE = Path(os.environ.get('XDG_CACHE_HOME', str(Path.home() / '.cache'))) / 'chop-shop-gui' / 'weather-v1.json'
GOLD, VIOLET, WHITE, MUTED = '#ffda83', '#dcb3ff', '#f6eaff', '#d0badb'
FIELDS = ('temperature_2m', 'relative_humidity_2m', 'weather_code', 'wind_speed_10m', 'wind_direction_10m')
CURRENT = FIELDS + ('visibility', 'is_day')
HOURLY = FIELDS + ('is_day',)
QUERY = urlencode({
    'latitude': 37.13, 'longitude': -121.65, 'timezone': 'GMT',
    'timeformat': 'unixtime', 'forecast_days': 3,
    'temperature_unit': 'fahrenheit', 'wind_speed_unit': 'mph',
    'current': ','.join(CURRENT), 'hourly': ','.join(HOURLY), 'daily': 'sunrise,sunset',
})
LOCK = threading.Lock()
REFRESH_LOCK = threading.Lock()
_next = 0
_failed = False

def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def _compact(raw):
    """Normalize and validate the payload before replacing last-known-good."""
    c, h, d = (raw[k] for k in ('current', 'hourly', 'daily'))
    if raw['current_units']['temperature_2m'] != '°F' or raw['current_units']['wind_speed_10m'] != 'mp/h':
        raise ValueError('Weather units changed')
    if raw['current_units']['visibility'] != 'm':
        raise ValueError('Visibility units changed')
    if not all(_number(c[k]) for k in ('time',) + FIELDS):
        raise ValueError('Current weather fields missing')
    fetched = time.time()
    if not fetched - 5400 <= c['time'] <= fetched + 900:
        raise ValueError('Current weather is outside freshness bounds')
    hours = []
    for values in zip(*(h[k] for k in ('time',) + HOURLY), strict=True):
        if all(_number(v) for v in values):
            hours.append(values)
    base = int(fetched // 3600) * 3600
    if not any(base + v * 3600 in {h[0] for h in hours} for v in OFFSETS):
        raise ValueError('Forecast horizon missing')
    suns = {k: [v for v in d[k] if _number(v)] for k in ('sunrise', 'sunset')}
    if not all(any(v > fetched for v in vals) for vals in suns.values()):
        raise ValueError('Future solar events missing')
    return {'fetched': fetched, 'current': {k: c.get(k) for k in ('time',) + CURRENT},
            'hours': hours, 'suns': suns}

def _load():
    try:
        if CACHE.stat().st_size > 100_000:
            return None
        data = json.loads(CACHE.read_text(encoding='utf-8'))
        # Validate cache records as well; use original receipt time for provenance.
        c, h, d = (data[k] for k in ('current', 'hours', 'suns'))
        if not _number(data['fetched']) or not all(_number(c[k]) for k in ('time',) + FIELDS):
            return None
        if c['time'] <= 0 or c['time'] >= 4_102_444_800 or not h:
            return None
        if any(len(row) not in (6, 7) or not all(_number(v) for v in row)
               or not 0 < row[0] < 4_102_444_800 for row in h):
            return None
        if any(not all(_number(v) and 0 < v < 4_102_444_800 for v in d[k])
               for k in ('sunrise', 'sunset')):
            return None
        return data
    except (OSError, TypeError, ValueError, KeyError, OverflowError):
        return None

_data = _load()
_failed = _data is not None  # A loaded cache is not live until our first good fetch.

def _save(data):
    CACHE.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False,
                                         dir=CACHE.parent, prefix='.weather-') as handle:
            temporary = handle.name
            json.dump(data, handle, separators=(',', ':'), allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, CACHE)
        temporary = None
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)

def refresh():
    """Call in a background worker. Short network timeout; no overlapping fetches."""
    global _next, _failed, _data
    if not REFRESH_LOCK.acquire(blocking=False):
        return False
    try:
        if time.monotonic() < _next:
            return False
        _next = time.monotonic() + 120
        try:
            request = Request(BASE + '?' + QUERY, headers={'User-Agent': 'Chops-Shop/1 weather', 'Accept': 'application/json'})
            with urlopen(request, timeout=7) as response:
                body = response.read(131_073)
            if len(body) > 131_072:
                raise ValueError('Oversized weather response')
            raw = json.loads(body)
            data = _compact(raw)
        except (OSError, ValueError, TypeError, KeyError, OverflowError):
            with LOCK:
                _failed = True
            return False
        cache_failed = False
        try:
            _save(data)
        except (OSError, ValueError):
            cache_failed = True  # Today's live reading still usable in RAM.
        with LOCK:
            _data, _failed = data, 'CACHE OFF' if cache_failed else False
        _next = time.monotonic() + 15 * 60
        return True
    finally:
        REFRESH_LOCK.release()

def _condition(code, day=True):
    code = int(code)
    if code == 0:
        return 'Clear', 'sun' if day else 'moon'
    if code in (1, 2):
        return ('Mostly clear' if code == 1 else 'Partly cloudy'), 'part'
    if code == 3:
        return 'Overcast', 'cloud'
    if code in (45, 48):
        return 'Fog', 'fog'
    if code in (51, 53, 55, 56, 57):
        return ('Icy drizzle' if code >= 56 else 'Drizzle'), 'rain'
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return ('Icy rain' if code in (66, 67) else 'Showers' if code >= 80 else 'Rain'), 'rain'
    if code in (71, 73, 75, 77, 85, 86):
        return 'Snow', 'snow'
    if code in (95, 96, 99):
        return 'Thunder', 'storm'
    return 'Unknown', 'other'

DIR = ('N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW')

def _wind(speed, direction):
    if speed < 0.5:
        return 'Calm'
    return f'{DIR[int(direction % 360 / 22.5 + .5) % 16]} {speed:.0f} mph'

def _stamp(value):
    return dt.datetime.fromtimestamp(value, TZ).strftime('%I:%M%p').lstrip('0').lower()

def _countdown(value, current):
    minutes = max(1, math.ceil((value - current) / 60))
    hours, mins = divmod(minutes, 60)
    return f'{hours}h {mins:02d}m' if hours else f'{mins}m'


# Font-independent, hand-pixeled weather silhouettes. Period pixels are clear.
PIXEL_COLORS = {
    'Y': '#ffdf8a', 'G': '#e8a855', 'P': '#f5dcff', 'L': '#c6a7f2',
    'C': '#94dce9', 'B': '#7ea9db', 'N': '#7f79a7', 'W': '#e9f0ff',
}
PIXELS = {
    'sun': (
        "......Y......", "..Y...Y...Y..", "...Y.....Y...", ".....YYY.....",
        "....YYYYY....", "...YYYYYYG...", "YY.YYYYYYG.YY", "...YYYYYGG...",
        "....YYGGG....", ".....GGG.....", "...Y.....Y...", "..Y...Y...Y..",
        "......Y......",
    ),
    'moon': (
        ".........W...", "....LL.......", "...LPP.......", "..LPP........",
        ".LPPP.....W..", ".LPPP........", ".LPPPP.......", ".LPPPPP......",
        "..LPPPPPPPL..", "...LLPPPPL...", ".....LLL.....", "..........W..",
        ".............",
    ),
    'part': (
        "...Y.........", ".Y.Y.Y.......", "..YYY...LL...", "Y.YYY..LWWL..",
        "..YYY.LWWWWL.", "...G.LWWWWWL.", "..LWWWWWWWWWL", ".LWWWWWWWWWWL",
        ".LWWWWWWWWWWL", "..LLLLLLLLLL.", ".............", ".............",
        ".............",
    ),
    'nightpart': (
        "..PP.....W...", ".LPP.........", ".LPP....LL...", ".LPPP..LWWL..",
        "..LLLLLWWWWL.", ".....LWWWWWL.", "..LWWWWWWWWWL", ".LWWWWWWWWWWL",
        ".LWWWWWWWWWWL", "..LLLLLLLLLL.", ".............", ".............",
        ".............",
    ),
    'cloud': (
        ".............", ".....LL......", "....LWWL.....", "...LWWWWLL...",
        "..LWWWWWWWL..", ".LWWWWWWWWWL.", "LWWWWWWWWWWWL", "LWWWWWWWWWWWL",
        ".LLLLLLLLLLL.", ".............", ".............", ".............",
        ".............",
    ),
    'fog': (
        ".............", "......LL.....", ".....LWWL....", "..LLLWWWWLL..",
        ".LWWWWWWWWWL.", "..LLLLLLLLL..", ".............", "CCC.CCCC.CCC.",
        ".............", ".BBB.BBBB.BBB", ".............", "..CCC.CCCC...",
        ".............",
    ),
    'rain': (
        ".............", ".....LL......", "....LWWL.....", "...LWWWWLL...",
        "..LWWWWWWWL..", ".LWWWWWWWWWL.", "..LLLLLLLLL..", ".............",
        "....C....C...", "...CB...CB...", "..CB...CB....", "......C......",
        ".....CB......",
    ),
    'snow': (
        ".............", ".....LL......", "....LWWL.....", "...LWWWWLL...",
        "..LWWWWWWWL..", ".LWWWWWWWWWL.", "..LLLLLLLLL..", ".............",
        "...W.....W...", "..WCW...WCW..", "...W.....W...", "......W......",
        ".....WCW.....",
    ),
    'storm': (
        ".............", ".....NN......", "....NLLN.....", "...NLLLLNN...",
        "..NLLLLLLLN..", ".NLLLLLLLLLN.", "..NNNNNNNNN..", "......YY.....",
        ".....YY......", "....YYYY.....", "......YG.....", ".....YG..C...",
        "....YG..C....",
    ),
    'other': (
        ".............", ".....LLL.....", "....L...L....", "........L....",
        ".......L.....", "......L......", "......L......", ".............",
        "......L......", ".............", ".............", ".............",
        ".............",
    ),
}
OFFSETS = (1, 2, 3, 6, 12, 18)

def _as_epoch(now):
    if isinstance(now, dt.datetime):
        return (now if now.tzinfo is not None else now.replace(tzinfo=TZ)).timestamp()
    return now

def _icon_key(code, day):
    name, icon = _condition(code, day)
    return name, 'nightpart' if not day and icon == 'part' else icon

def _old_cache_day(instant, suns):
    # Legacy hourly rows carried no is_day; rank known solar events.
    events = sorted((v, name) for name, times in suns.items() for v in times)
    previous = next((name for v, name in reversed(events) if v <= instant), None)
    if previous is None and events:
        return events[0][1] == 'sunset'
    return previous == 'sunrise'

def frame(now):
    """Return native pixel placements and labels from one immutable snapshot.

    Row layouts are in text cells. Sprites are (row, cell, pixel_size, key).
    """
    now = _as_epoch(now)
    with LOCK:
        data, failed = _data, _failed
    if data is None:
        return ([('Waiting for first reading...' if not failed else 'No weather yet', MUTED),
                 (f'{SOURCE} // Pacific time', MUTED)], [])
    c = data['current']
    day = bool(c['is_day']) if _number(c['is_day']) else _old_cache_day(c['time'], data['suns'])
    name, icon = _icon_key(c['weather_code'], day)
    visibility = c['visibility']
    vis = f'{visibility / 1609.344:.1f} mi' if _number(visibility) and visibility >= 0 else 'n/a'
    out = [
        (f"       {name}   {c['temperature_2m']:.0f}°F", WHITE),
        (f"       {c['relative_humidity_2m']:.0f}% RH   {_wind(c['wind_speed_10m'], c['wind_direction_10m'])}", WHITE),
        (f'       Visibility: {vis}', WHITE),
    ]
    sprites = [(0, 0, 3, icon)]
    next_events = sorted((value, k) for k, seq in data['suns'].items()
                         for value in [next((v for v in seq if v > now), None)] if value is not None)
    if next_events:
        out.extend((f'{k.title():<7} in {_countdown(value, now):<8} / {_stamp(value)}', VIOLET)
                   for value, k in next_events)
    else:
        out.append(('No upcoming solar events cached', MUTED))
    out.append(('PACIFIC FORECAST / * TOMORROW / WIND MPH', GOLD))
    hours = {h[0]: h for h in data['hours']}
    base = int(now // 3600) * 3600
    today = dt.datetime.fromtimestamp(now, TZ).date()
    checkpoints = [base + offset * 3600 for offset in OFFSETS]
    # Size the condition column for this table, not for an absent long label.
    condition_width = max((len(_condition(hours[t][3])[0])
                           for t in checkpoints if t in hours), default=5)
    gutter = max(1, min(4, (52 - 37 - condition_width) // 2))
    icon_start = 16 + gutter
    condition_start = icon_start + 3
    for instant in checkpoints:
        local = dt.datetime.fromtimestamp(instant, TZ)
        # +1 is the next top of hour; computing on UTC preserves real hours across DST.
        rollover = '*' if local.date() != today else ' '
        period = 'ante meridiem' if local.hour < 12 else 'post meridiem'
        # Right-align the hour; fixed stops for period, icon and reading.
        label_time = f'{local.hour % 12 or 12:>2} {period}{rollover}'
        prefix = f'{label_time:<{condition_start}}'
        h = hours.get(instant)
        if h is None:
            out.append((prefix + ' Unavailable', MUTED))
            continue
        _, temp, rh, code, speed, direction, *day_night = h
        label, icon = _icon_key(code, bool(day_night[0]) if day_night else _old_cache_day(instant, data['suns']))
        sprites.append((len(out), icon_start, 1, icon))
        out.append((prefix + f'{label:>{condition_width}}' + ' ' * gutter + f'{temp:>3.0f}°F {rh:>3.0f}% {_wind(speed, direction).removesuffix(" mph")}', WHITE))
    age = max(0, int((now - c['time']) / 60))
    label = 'STALE' if age >= 45 else 'CACHED' if failed is True else failed or 'MODEL'
    out.append((f'{SOURCE} / {label} / {_stamp(c["time"])} PT', MUTED))
    return out, sprites

def rows(now):
    """Return human-readable labels; safe on the GUI thread."""
    return frame(now)[0]
