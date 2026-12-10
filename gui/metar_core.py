
"""NOAA Aviation Weather Center observations; ambient display, not flight planning."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Keep official ICAO station IDs for NOAA queries and the cache.
IATA = {
    'KSJC': 'SJC', 'KSEA': 'SEA', 'KSFO': 'SFO', 'KPDX': 'PDX',
    'KLAX': 'LAX', 'KBOI': 'BOI', 'KLAS': 'LAS', 'KSLC': 'SLC',
    'KPHX': 'PHX', 'KDEN': 'DEN',
}
STATIONS = tuple(IATA)
URL = 'https://aviationweather.gov/api/data/metar?' + urlencode({'ids': ','.join(STATIONS), 'format': 'json', 'hours': 3})
CACHE = Path(os.environ.get('XDG_CACHE_HOME', str(Path.home()/'.cache'))) / 'chop-shop-gui' / 'metar-v1.json'
COLORS = {'VFR':'#a8df9f','MVFR':'#92b5ff','IFR':'#ff8b91','LIFR':'#f1a1f7'}
MUTED = '#ad9bbc'

def normalize(raw, epoch):
    if not isinstance(raw, list):
        raise ValueError('Invalid METAR response')
    out = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        sid, obs = item.get('icaoId'), item.get('obsTime')
        if not isinstance(sid,str) or sid not in STATIONS or type(obs) is not int:
            continue
        if not epoch-6*3600 <= obs <= epoch+300 or obs <= out.get(sid,{}).get('obs', 0):
            continue
        cat, direc, speed, vis = (item.get(k) for k in ('fltCat','wdir','wspd','visib'))
        out[sid] = dict(obs=obs,
            cat=cat if isinstance(cat,str) and cat in COLORS else None,
            direc=direc if direc=='VRB' or type(direc) is int and 0<=direc<=360 else None,
            speed=speed if type(speed) is int and 0<=speed<=199 else None,
            vis=str(vis) if re.fullmatch(r'\d{1,2}(?:\.\d{1,2}|\+)?',str(vis)) else None)
    return out

def _load():
    try:
        if CACHE.stat().st_size>20000: return {}
        raw=json.loads(CACHE.read_text())
        return normalize([dict(icaoId=k,obsTime=v['obs'],fltCat=v['cat'],wdir=v['direc'],
                               wspd=v['speed'],visib=v['vis']) for k,v in raw.items()],time.time())
    except (OSError,KeyError,TypeError,AttributeError,ValueError):
        return {}

_data=_load()
_status='CACHE' if _data else 'WAIT'
_next=0

def refresh():
    global _data,_status,_next
    if time.monotonic()<_next: return
    _next=time.monotonic()+300
    try:
        with urlopen(Request(URL,headers={'User-Agent':'Chops-Shop/1 personal-weather','Accept':'application/json'}),timeout=7) as req:
            buf=req.read(262145)
        if len(buf)>262144: raise ValueError('Oversized METAR response')
        data=normalize(json.loads(buf),time.time())
        if not data: raise ValueError('No current METAR reports')
    except (OSError,ValueError,TypeError):
        _status='CACHE' if _data else 'OFFLINE'
        return
    _data=data
    _status='LIVE'
    tmp=None
    try:
        CACHE.parent.mkdir(exist_ok=True,parents=True)
        with tempfile.NamedTemporaryFile(dir=CACHE.parent,prefix='.metar-',mode='w',delete=False,encoding='utf-8') as f:
            tmp=Path(f.name)
            json.dump(data,f,separators=(',',':'))
        os.replace(tmp,CACHE)
    except OSError:
        pass
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)

def format_station(sid, item, now):
    airport = IATA[sid]
    if not item:
        return airport, '----', '---/--', '--', '---', MUTED
    age=max(0,(int(now)-item['obs'])//60)
    hours=age//60
    age_text=f'{age:02d}M' if not hours else f'{hours:02d}H' if hours < 100 else '99+'
    cat=item['cat']
    wind = ('CALM' if item['speed']==0 else
            f"{item['direc']:03d}/{item['speed']:02d}" if type(item['direc']) is int and item['speed'] is not None else
            f"{item['direc'] or '---':>3}/{item['speed']:02d}" if item['speed'] is not None else '---/--')
    vis=item['vis'] or '--'
    if age>=90:
        return airport,'OLD',wind,vis,age_text,MUTED
    return airport,cat or '----',wind,vis,age_text,COLORS.get(cat,MUTED)


def frame(now):
    snapshot=_data
    return [format_station(sid,snapshot.get(sid),now.timestamp()) for sid in STATIONS],_status
