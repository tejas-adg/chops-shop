"""Chop's Shop pixel maps. Only refresh performs network IO."""
from bisect import bisect_right
from datetime import datetime, timezone
import calendar
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import threading
import time
from urllib.request import Request, urlopen
import zlib

import cairo
from live_handoff import mix
from shop_theme import CANVAS_RGB
from feed_time import updated

# Natural Earth 1:110m land polygons rasterized to 1-degree cells; public domain.
# https://www.naturalearthdata.com/about/terms-of-use/
_LAND = zlib.decompress(Path(__file__).with_name("maps_land.bin").read_bytes())
_CALTRANS = "https://cwwp2.dot.ca.gov/data/d4/lcs/lcsStatusD04.json"
_CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "chop-shop" / "maps_caltrans_corridor.json"
_LOCK = threading.Lock()
_NEXT_FETCH = 0.0
try:
    _traffic = json.loads(_CACHE.read_text())
    if not isinstance(_traffic["events"], list):
        raise ValueError
    float(_traffic["reported_at"])
except (ValueError, OSError, KeyError, TypeError):
    _traffic = {}
_BBOX = (-122.03, -121.47, 37.078, 37.479)
_CITY = (-121.651, 37.130)
# Approximate city point: https://arfinet.vssc.gov.in/arfinet/metadata.html
_BENGALURU = (77.59, 12.97)
_BL_GREEN = (.43,.98,.45)
_BL_BLUE = (.29,.73,1.)
_BL_ANCHOR = (.91,.91,1.)


# Caltrans LRS highway centerlines, simplified once for the dashboard inset:
# https://gisdata.dot.ca.gov/arcgis/rest/services/CHhighway/SHN_Postmiles/MapServer/0
_ROADS = json.loads(Path(__file__).with_name("traffic_roads.json").read_text())
_ROUTES = {"I-280", "I-680", "I-880", "US-101", "SR-17", "SR-82",
           "SR-85", "SR-87", "SR-130", "SR-237"}
_GUIDES = (
    ("SAN JOSE", -121.886, 37.339, 7, 1),
)
_BG, _LINE, _GOLD, _VIOLET, _PALE = (
    CANVAS_RGB, (.35,.24,.41), (1.,.80,.39), (.74,.63,.93), (.82,.79,.91),
)


def _in_bounds(lon, lat):
    west, east, south, north = _BBOX
    return west <= lon <= east and south <= lat <= north


def _parse_traffic(raw):
    records = raw["data"]
    if not isinstance(records, list) or not records:
        raise ValueError("Caltrans returned no district records")
    reported_at, events = 0.0, []
    for row in records:
        try:
            rec = row["lcs"]
            record_time = float(rec["recordTimestamp"]["recordEpoch"])
            reported_at = max(reported_at, record_time)
            loc, closure = rec["location"], rec["closure"]
            begin, end = loc["begin"], loc["end"]
            lon, lat = float(begin["beginLongitude"]), float(begin["beginLatitude"])
            route = begin["beginRoute"]
            if not _in_bounds(lon, lat) or route not in _ROUTES:
                continue
            # "Code 1097" means the work is active, per the Caltrans LCS dictionary.
            # Planned closures must not look like observed traffic.
            if str(closure["code1097"]["isCode1097"]).lower() != "true":
                continue
            if str(closure["code1098"]["isCode1098"]).lower() == "true":
                continue
            if str(closure.get("code1022", {}).get("isCode1022")).lower() == "true":
                continue
            event_time = float(closure["closureTimestamp"]["closureEndEpoch"] or 0)
            if str(closure["closureTimestamp"].get("isClosureEndIndefinite")).lower() == "true":
                event_time = 0
            events.append((lon, lat, route, event_time))
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    if not reported_at > 0:
        raise ValueError("Caltrans data is missing a publication timestamp")
    return {"reported_at": reported_at, "events": events}


def refresh():
    """Poll from a background thread only; D4 publishes about every five minutes."""
    global _NEXT_FETCH, _traffic
    if time.monotonic() < _NEXT_FETCH or not _LOCK.acquire(blocking=False):
        return
    try:
        if time.monotonic() < _NEXT_FETCH:
            return
        _NEXT_FETCH = time.monotonic() + 60
        req = Request(_CALTRANS, headers={"User-Agent": "ChopShop/1.0 (personal dashboard)"})
        with urlopen(req, timeout=8) as response:
            body = response.read(8_000_001)
        if len(body) > 8_000_000:
            raise ValueError("Caltrans feed exceeds expected size")
        payload = _parse_traffic(json.loads(body))
        _traffic = payload
        _NEXT_FETCH = time.monotonic() + 300
        _CACHE.parent.mkdir(parents=True, exist_ok=True)
        temp = _CACHE.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, separators=(",", ":")))
        temp.replace(_CACHE)
    except (OSError, ValueError, KeyError, TypeError):
        pass  # Preserve the last verified feed; paint gives it a stale state.
    finally:
        _LOCK.release()


def _t(cr, x, y, value, size=8, color=_PALE, bold=False):
    cr.select_font_face("monospace", cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_source_rgb(*color)
    cr.set_font_size(size)
    cr.move_to(x,y)
    cr.show_text(value)


def _line(cr, points, color, weight=1):
    cr.set_source_rgb(*color)
    cr.set_line_width(weight)
    cr.move_to(*points[0])
    for p in points[1:]:
        cr.line_to(*p)
    cr.stroke()


def _rect(cr, x, y, w, h, color):
    cr.set_source_rgb(*color)
    cr.rectangle(x,y,w,h)
    cr.fill()


# Orthographic camera rays intersect a unit sphere at the pixel centers.
# Camera latitude is separate from the 23.5-degree on-screen axial tilt.
_GLOBE_N = 51
_GLOBE_R = 23
_CAMERA_LAT = math.radians(21)
_CS, _SN = math.cos(_CAMERA_LAT), math.sin(_CAMERA_LAT)
_AXIAL_TILT = math.radians(23.5)
_ROLL_C, _ROLL_S = math.cos(_AXIAL_TILT), math.sin(_AXIAL_TILT)
_SUN_STEP = 20  # seconds; Earth moves only ~0.08 degrees in that time
_RAYS = []
for _y in range(_GLOBE_N):
    for _x in range(_GLOBE_N):
        _sx, _sy = (_x-25)/_GLOBE_R, (25-_y)/_GLOBE_R
        _r2 = _sx*_sx+_sy*_sy
        if _r2 > 1:
            continue
        _dep = math.sqrt(1-_r2)
        _u = _sx*_ROLL_C - _sy*_ROLL_S
        _v = _sx*_ROLL_S + _sy*_ROLL_C
        _lat = math.degrees(math.asin(max(-1.,min(1.,_v*_CS + _dep*_SN))))
        _lon = math.degrees(math.atan2(_u, _dep*_CS - _v*_SN))
        _RAYS.append((_x,_y,_lat,_lon,_u,_v,_dep))


def _project(lon, lat, turn):
    """Forward projection, shared by both city markers and the Sun."""
    lon, lat = map(math.radians, (lon-turn, lat))
    along = math.cos(lat)*math.cos(lon)
    u = math.cos(lat)*math.sin(lon)
    v = math.sin(lat)*_CS - along*_SN
    depth = math.sin(lat)*_SN + along*_CS
    return u, v, depth


def _marker_position(lon, lat, turn):
    u, v, depth = _project(lon, lat, turn)
    sx, sy = u*_ROLL_C + v*_ROLL_S, -u*_ROLL_S + v*_ROLL_C
    return round(25+_GLOBE_R*sx), round(25-_GLOBE_R*sy), depth


@lru_cache(maxsize=4)
def _subsolar(epoch):
    """Approximate geographic longitude and latitude of direct overhead Sun.
    NOAA Global Monitoring Lab: https://gml.noaa.gov/grad/solcalc/solareqns.PDF
    """
    dt = datetime.fromtimestamp(epoch, timezone.utc)
    days = 366 if calendar.isleap(dt.year) else 365
    minutes = dt.hour*60 + dt.minute + dt.second/60
    g = math.tau/days * (dt.timetuple().tm_yday-1 + (minutes/60-12)/24)
    eq = 229.18*(.000075 + .001868*math.cos(g) - .032077*math.sin(g)
                 - .014615*math.cos(2*g) - .040849*math.sin(2*g))
    decl = (.006918 - .399912*math.cos(g) + .070257*math.sin(g)
            - .006758*math.cos(2*g) + .000907*math.sin(2*g)
            - .002697*math.cos(3*g) + .00148*math.sin(3*g))
    lon = (360 - (minutes+eq)/4) % 360 - 180
    return lon, math.degrees(decl)


def _bengaluru_pair(cr, turn):
    gx,gy,dep = _marker_position(*_BENGALURU, turn)
    if dep <= .07:
        return
    # A compact fork connects both symbols to one geographically accurate
    # pixel. Hide the pair as a unit when the glyphs can't fit on Earth's face.
    if any((gx+dx-25)**2+(gy+dy-25)**2 > _GLOBE_R**2
           for dx in (-7,6) for dy in (-7,1)):
        return
    dark = (.07,.12,.20)
    _rect(cr,gx,gy-2,1,3,dark)
    _rect(cr,gx-4,gy-2,9,1,dark)
    stem = (.70,.73,.81)
    _rect(cr,gx-4,gy-2,9,1,stem)
    _rect(cr,gx,gy-1,1,1,stem)
    _rect(cr,gx,gy,1,1,_BL_ANCHOR)

    # Diamond: a distinct tapered silhouette and solid lime center.
    for dy in range(-2,3):
        half = 2 - abs(dy)
        _rect(cr,gx-4-half,gy-4+dy,2*half+1,1,_BL_GREEN)
    # Square: a straight edge and an inset to distinguish it without color.
    _rect(cr,gx+3,gy-5,3,3,_BL_BLUE)
    _rect(cr,gx+4,gy-4,1,1,dark)

@lru_cache(maxsize=8)
def _globe_tex(turn, pulse, sun_epoch):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32,_GLOBE_N,_GLOBE_N)
    cr = cairo.Context(surf)
    sun_u,sun_v,sun_d = _project(*_subsolar(sun_epoch), turn)
    for x,y,lat,lon,u,v,depth in _RAYS:
        earth_lon = lon + turn
        i = min(179,max(0,int(lat+90))) * 360 + int((earth_lon+180) % 360)
        # A ray toward the Sun escapes iff the surface faces it; otherwise
        # the sphere itself blocks that ray. At zero we're on the terminator.
        hit_sun = u*sun_u + v*sun_v + depth*sun_d
        # A narrow painterly twilight band, not an atmospheric simulation.
        t = max(0.,min(1., (hit_sun+.10)/.21))
        twilight = t*t*(3.-2.*t)
        light = twilight*(.71+.29*max(0.,hit_sun))
        shade = round(light*12)/12
        if depth < .19:
            color = (.12+.33*shade,.10+.41*shade,.27+.52*shade)
        elif (lat < -66 or lat > 77) and _LAND[i]:
            color = (.16+.58*shade,.16+.64*shade,.27+.65*shade)
        elif _LAND[i]:
            dry = .059*shade*math.sin(math.radians(earth_lon*2+lat*6)) if 15 < abs(lat) < 38 else 0
            color = (.13+.44*shade+dry,.125+.485*shade,.22+.26*shade-dry)
        else:
            color = (.047+.13*shade,.048+.292*shade,.142+.508*shade)
        _rect(cr,x,y,1,1,color)
    gx,gy,dep = _marker_position(*_CITY, turn)
    if dep > .07:
        d = 1 if pulse else 2
        _rect(cr,gx-d,gy,2*d+1,1,(.65,.38,.20))
        _rect(cr,gx,gy-d,1,2*d+1,(.65,.38,.20))
        _rect(cr,gx,gy,1,1,(1,.88,.49))
    _bengaluru_pair(cr, turn)
    return surf


_SLOW_SPIN = .8
_FAST_SPIN = 4.0

def _marker_spin(turn):
    # Project the two city anchors onto the camera axis. A readable,
    # front-facing marker holds the former speed; limb markers don't.
    nearest = max(math.sin(math.radians(lat))*_SN
        + math.cos(math.radians(lat))*math.cos(math.radians(lon-turn))*_CS
        for lon,lat in (_CITY,_BENGALURU))
    u = max(0., min(1., (.92-nearest)/(.92-.36)))
    ease = u*u*(3.-2.*u)
    return _SLOW_SPIN + (_FAST_SPIN-_SLOW_SPIN)*ease

# Integrate time per degree, then invert it. The phase stays independent
# of the paint cadence and wraps continuously at a full revolution.
_ANGLE_TIMES = [0.]
for _i in range(360):
    _dt = 1. / _marker_spin(_CITY[0]+_i+.5)
    _ANGLE_TIMES.append(_ANGLE_TIMES[-1]+_dt)

def _spin_angle(elapsed):
    phase = max(0., elapsed) % _ANGLE_TIMES[-1]
    i = min(359, bisect_right(_ANGLE_TIMES,phase)-1)
    frac = (phase-_ANGLE_TIMES[i])/(_ANGLE_TIMES[i+1]-_ANGLE_TIMES[i])
    return _CITY[0]+i+frac

_START = time.monotonic()


def opening_state(now):
    return max(0.,time.monotonic()-_START), _traffic, now.timestamp()


def _draw_globe(cr, left, top, size, now, start=None, amount=1.):
    elapsed = max(0.,time.monotonic()-_START)
    if start is not None:
        # Blend phase rather than transparent globe images. Continents travel
        # as one solid sphere, crossing the date line without a jump.
        elapsed=start+(elapsed-start)*amount
    sun_epoch = int(now.timestamp() if isinstance(now,datetime) else time.time())
    sun_epoch -= sun_epoch % _SUN_STEP
    frame = _globe_tex(round(_spin_angle(elapsed))%360, int(elapsed*2)%2, sun_epoch)
    cr.save()
    cr.translate(left,top)
    cr.scale(size/_GLOBE_N,size/_GLOBE_N)
    cr.set_source_surface(frame)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()


@lru_cache(maxsize=8)
def _traffic_tex(points, stale, shared_sky=False):
    # Display local highways as a geographic sketch, never turn-by-turn directions.
    # Render at an intentionally low resolution, then scale nearest-neighbor.
    mw,mh = 79,46
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32,mw,mh)
    p = cairo.Context(surf)
    p.set_antialias(cairo.ANTIALIAS_NONE)
    p.set_source_rgba(.112,.083,.155,.36 if shared_sky else 1.)
    p.paint()
    west,east,south,north = _BBOX
    def px(lon,lat):
        return round(1+(lon-west)/(east-west)*(mw-3)),round(1+(north-lat)/(north-south)*(mh-3))
    for route,paths in _ROADS.items():
        if route == "101":
            continue
        ink=(.42,.32,.56) if route in {"280","680","880","85","87","237"} else (.25,.20,.36)
        for road in paths:
            _line(p,[px(*q) for q in road],ink,1)
    for road in _ROADS["101"]:
        _line(p,[px(*q) for q in road],(.54,.43,.73),2)
        _line(p,[px(*q) for q in road],(.83,.70,.95),1)
    mx,my=px(*_CITY)
    _rect(p,mx-1,my-1,3,3,_GOLD)
    marker = (.61,.35,.32) if stale else (1.,.37,.31)
    for a,b,_ in points:
        tx,ty = px(a,b)
        _rect(p,tx-2,ty-2,5,5,(.30,.11,.14))
        _rect(p,tx-1,ty-1,3,3,marker)
    return surf, mw, mh, mx, my


def _points(snapshot,epoch):
    return tuple(sorted({(lon,lat,route) for lon,lat,route,until in snapshot.get("events", [])
                         if not until or epoch <= until}))


def _map_texture(snapshot,epoch,shared_sky):
    points=_points(snapshot,epoch)
    age=epoch-snapshot.get("reported_at",0)
    return _traffic_tex(points, age>1200 or age<-600, shared_sky),len(points)


def _draw_traffic(cr, x, y, w, h, epoch, shared_sky=False, previous=None, amount=1.):
    snapshot=_traffic
    (surf,mw,mh,mx,my), count=_map_texture(snapshot,epoch,shared_sky)
    earlier=None
    if previous is not None:
        older, then=previous
        (earlier, *unused), _=_map_texture(older,then,shared_sky)
    cr.save()
    cr.translate(x,y)
    cr.scale(w/mw,h/mh)
    mix(cr,earlier,surf,0,0,amount)
    cr.restore()
    return (previous[0] if previous is not None and amount<.5 else snapshot), count, x+w*mx/mw, y+h*my/mh


def paint(cr, x, y, width, height, now, *, shared_sky=False, opening=None, amount=1., caption_live=False):
    """Draw a responsive, non-interactive map pair; expects positive px bounds."""
    if width < 145 or height < 70:
        return
    epoch = now.timestamp() if isinstance(now,datetime) else time.time()
    cr.save()
    cr.rectangle(x,y,width,height)
    cr.clip()
    if not shared_sky:
        _rect(cr,x,y,width,height,_BG)
    small = min(10,max(7,width*.026))
    leftw = round(width*.40)
    rx = x+leftw+9
    rw = width-leftw-10
    inner_top = min(13,max(0,(height-200)/3))
    y += inner_top
    # Use the freed heading space while keeping the globe square.
    side = min(leftw+5, max(31,height-27))
    gx = x+(leftw-side)/2
    gy = y+5
    _draw_globe(cr,gx,gy,side,now,opening[0] if opening else None,amount)
    # Reserve just one line of ink above the corridor raster. Its footer
    # is gone, so the map gains height down to the pane's bottom trim.
    map_y = y+8
    th = max(31,height-inner_top-13)
    snap,_num,mx,my = _draw_traffic(cr,rx,map_y,rw,th,epoch,shared_sky,
                                    opening[1:] if opening else None,amount)
    if rw > 132:
        _t(cr,max(rx+4,mx-48),my-3,"M. HILL",small-1,_GOLD)
        west,east,south,north=_BBOX
        for name,lon,lat,dx,dy in _GUIDES:
            lx=rx+(lon-west)/(east-west)*rw
            ly=map_y+(north-lat)/(north-south)*th
            tx=lx+dx-(54 if dx<0 else 0)
            _t(cr,max(rx+4,tx),ly+dy,name,small-1,_VIOLET)
    reported_at = (_traffic if caption_live else snap).get("reported_at",0)
    age = epoch - reported_at
    color = _GOLD if reported_at and not -600<=age<=1200 else _VIOLET
    if rw >= 220:
        label = "Caltrans D4 • " + updated(reported_at)
    else:
        label = updated(reported_at)
    _t(cr,rx,map_y-2,label,small-1,color)
    cr.restore()
