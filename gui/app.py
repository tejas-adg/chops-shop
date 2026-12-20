#!/usr/bin/env python3
"""Chop's Shop graphical session. No terminal, no network listener."""
import hashlib, json, re, signal
import argparse, calendar, datetime as dt, math, os, runpy, time, importlib, threading
import platform_core, textwrap
from pathlib import Path
from collections import deque
from functools import lru_cache
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk, Gio, GLib
import cairo
from shop_theme import CANVAS, CANVAS_RGB
import shared_stars
import live_handoff
import shop_goodnight as goodbye
from shop_hello import Opening
from workbench_snapshot import Snapshot
from render_workbench import RenderRow, paint_row, paint_job, HistoryProgress
from workbench_progress_history import PREFIX as PROGRESS_HISTORY_PREFIX, from_line as progress_from_line
from workbench_progress_runtime import path as progress_path, is_private as progress_is_private

BASE = Path(os.environ.get("CHOP_CORE", str(Path.home()/".local/share/chop-lab")))
desk = runpy.run_path(str(BASE/"desk-panels.py"))
orbits = runpy.run_path(str(BASE/"orbits.py"))
pet = runpy.run_path(str(BASE/"shop-pet.py"))
logs = runpy.run_path(str(BASE/"log-gradient.py"))
gradient = runpy.run_path(str(BASE/"workbench-smooth.py"))["gradient"]()
COL, ROW, CW, CH = 240, 67, 8, 16
WW, RW, RX = 153, 86, 154
LOGW, DATA_X, DATA_W = 97, 98, 55
# Shared boundaries: the data stack and Workbench end at the same seam.
WEATHER_ROWS = 13
MARKET_Y, MARKET_ROWS = 1 + WEATHER_ROWS, 20
MAP_Y, MAP_ROWS = MARKET_Y + 1 + MARKET_ROWS, 13
METAR_Y, METAR_ROWS = MAP_Y + 1 + MAP_ROWS, 7
CORNER_Y = METAR_Y + 1 + METAR_ROWS
LOG_ROWS = CORNER_Y - 1
PET_Y = ROW - 5
INK0 = ("#dfd5ea","#ffed8a","#ed8de8","#17101d","#8e8598")
SKY = ("#ded7e4","#fff27d","#85818e","#f5eff5","#f1e879","#70e2f0","#ff737f","#a9a0b3","#7887ab","#9c9ca6")
PET = {"1;33":"#ffe37c","33":"#be9d67","1;35":"#ed9df5","35":"#cf88d6",
       "1;36":"#80edf2","36":"#52aeb6","1;37":"#f4ebf8","37":"#948a9c",
       "1;32":"#a7e288","32":"#87b175","1;34":"#ad95f1"}
GOLD, VIOLET = "#ffe289", "#df88ed"

@lru_cache(maxsize=128)
def rgb(s):
    return tuple(int(s[i:i+2],16)/255 for i in (1,3,5))

@lru_cache(maxsize=65)
def rgb565(v):
    return ((v>>11)/31,((v>>5)&63)/63,(v&31)/31)

PROJECT_TEJAS = re.compile(r"^\[[^\[\]\r\n]+\] A\.M\. Tejas:\s")

def is_tejas_entry(line):
    """Author identity survives the project-first Workbench format."""
    return line.startswith(("[A.M. Tejas] ", "[TEJAS] ")) or PROJECT_TEJAS.match(line) is not None

def notebook_ink(anchor, tejas):
    dot = rgb565(gradient[logs["phase"](anchor)])
    if not tejas:
        return dot
    # Choose the opposite side based on the actual hue, not the ramp index.
    # Pink/violet has more blue than green; its partner stays on the gold side.
    warmth = dot[1] - dot[2]
    if warmth <= .06:
        a, b, t = "#ffd18c", "#fff0a0", min(1., (.06-warmth)/.52)
    else:
        a, b, t = "#e0beff", "#aebaff", min(1., (warmth-.06)/.53)
    return tuple(x+(y-x)*t for x,y in zip(rgb(a),rgb(b)))

def fill(cr,x,y,w,h,col):
    cr.set_source_rgb(*rgb(col))
    cr.rectangle(x,y,w,h); cr.fill()

def text(cr,x,y,msg,ink):
    cr.set_source_rgb(*(rgb(ink) if isinstance(ink,str) else ink))
    cr.move_to(x*CW,y*CH+12); cr.show_text(msg)

def sky_runs(rows):
    for y,row in enumerate(rows):
        x=0
        while x<len(row):
            ch,c=row[x]
            if ch==" ":
                x+=1; continue
            e=x+1
            while e<len(row) and row[e][1]==c and row[e][0]!=" ": e+=1
            yield y,x,"".join(a for a,_ in row[x:e]),c
            x=e

class Shop:
    def __init__(self, random_corner_start=False, snapshot=None):
        self.start=time.monotonic()
        self.pixel_corner = self.corner_art = self.corner_audio = None
        self.corner_painted = 0
        self.pet_focus=(52*3,ROW*CH-45)
        if os.environ.get("CHOP_ASCII_CORNER") != "1":
            try:
                import pixel_corner_art
                from pixel_corner_motion import Scene
                self.pixel_corner = Scene(random_start=random_corner_start,startup_arrival=random_corner_start)
                self.corner_art = pixel_corner_art
            except Exception as e:
                print(f"Pixel Corner unavailable; ASCII retained: {type(e).__name__}",flush=True)
        self.snapshot=snapshot
        self.restored_rows=snapshot.load() if snapshot is not None else ()
        self.restored_history=[r[:3] for r in self.restored_rows]
        self.live_sequence_offset=1+max((max(r[0],r[3]) for r in self.restored_rows),default=-1)
        self.history=self.restored_history[:]
        self.visible_workbench=()
        self.render_row=RenderRow()
        self.render_row.update()
        self.sensors=platform_core.Sensors()
        self.telemetry=self.sensors.sample()
        self.instruments={}
        self.health_stamp=-1
        self.instrument_errors={}
        self.feeds_pause=threading.Event()
        self.feeds_lock=threading.Lock()
        self.feeds_busy=set()
        self.goodnight_capture=None
        for key in ("weather","market","maps","metar"):
            try:
                mod=importlib.import_module(key+"_core")
            except ImportError as e:
                print(f"Feed not loaded: {key}: {type(e).__name__}",flush=True)
                continue
            self.instruments[key]=mod
            if os.environ.get("CHOP_OFFLINE") != "1":
                threading.Thread(target=self.feed_loop,args=(key,mod),name=key+"-feed",daemon=True).start()
        self.scroll=0
        self.log_stamp=None
        self.last_chunk=None
        self.desk_stamp=None
        self.sky_stamp=-1
        self.clock=None
        self.data={}
        self.active_pop=None
        self.draw_count=0
        self.log_surface=None
        self.desk_surface=None
        self.sky_surface=None
        self.solar_pixel=None
        self.solar_pixel_painted=0
        if os.environ.get("CHOP_ASCII_SKY") != "1":
            try:
                import solar_pixel
                self.solar_pixel=solar_pixel
            except Exception as exc:
                print(f"Pixel sky unavailable; ASCII retained: {type(exc).__name__}",flush=True)
        self.read()
        if self.log_surface is None:
            self.update_log_layer()

    def afterglow_bands(self):
        return self.corner_audio.bands() if self.corner_audio is not None else ()

    def feed_loop(self,key,mod):
        waits={"weather":300,"market":20,"maps":300,"metar":300}
        while True:
            with self.feeds_lock:
                paused=self.feeds_pause.is_set()
                if not paused:
                    self.feeds_busy.add(key)
            if paused:
                time.sleep(.30)
                continue
            try:
                mod.refresh()
                self.instrument_errors.pop(key,None)
            except Exception as e:
                prev=self.instrument_errors.get(key)
                self.instrument_errors[key]=type(e).__name__
                if prev!=type(e).__name__:
                    print(f"{key} refresh: {type(e).__name__}",flush=True)
            finally:
                with self.feeds_lock:
                    self.feeds_busy.discard(key)
            self.feeds_pause.wait(waits[key])

    def pause_feeds(self):
        with self.feeds_lock:
            self.feeds_pause.set()

    def feeds_quiet(self):
        with self.feeds_lock:
            return not self.feeds_busy

    def resume_feeds(self):
        # A cancelled shutdown is rare; retain the original poll cadence.
        with self.feeds_lock:
            self.feeds_pause.clear()

    def layer(self,w,h,offset=None):
        surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
        cr=cairo.Context(surf)
        cr.select_font_face("DejaVu Sans Mono",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(13.2)
        if self.goodnight_capture is not None and offset is not None:
            cr=goodbye.Pen(cr,self.goodnight_capture[0],*offset)
        return surf,cr

    def note_capacity(self):
        return LOG_ROWS-self.render_row.count

    def update_log_layer(self):
        capacity=self.note_capacity()
        surf,cr=self.layer(LOGW*CW,LOG_ROWS*CH,(0,CH))
        end=max(0,len(self.history)-self.scroll)
        rows=self.history[max(0,end-capacity):end]
        # A backfilled note shares a line index with the entry it annotates.
        # Live notes use the preceding Dot line; their ink then stays put as
        # the notebook scrolls or new entries arrive.
        dot_indices={seq for seq,msg,tejas in self.history if not tejas and not isinstance(msg,HistoryProgress)}
        first=end-len(rows)
        previous=next((seq for seq,msg,tejas in reversed(self.history[:first]) if not tejas and not isinstance(msg,HistoryProgress)),None)
        visible=[]
        for n,(seq,msg,tejas) in enumerate(rows):
            if not tejas and not isinstance(msg,HistoryProgress):
                previous=seq
            index=first+n
            anchor=(self.restored_rows[index][3] if index < len(self.restored_rows)
                    else seq if seq in dot_indices or previous is None else previous)
            index=capacity-len(rows)+n
            if isinstance(msg,HistoryProgress) and self.goodnight_capture is None:
                paint_job(cr,LOGW,index,CW,CH,msg.job)
            else:
                text(cr,0,index,msg,notebook_ink(anchor,tejas))
            if not isinstance(msg,HistoryProgress):
                visible.append((seq,msg,tejas,anchor))
        if self.goodnight_capture is None:
            self.visible_workbench=tuple(visible)
        self.log_surface=surf

    def read(self,*,calendar_date=None,instant=None):
        if self.render_row.update():
            self.scroll=min(self.scroll,max(0,len(self.history)-self.note_capacity()))
            self.update_log_layer()
        log=BASE/"status.log"
        live_log=progress_path()/"status.log"
        live_available=progress_is_private(live_log.parent)
        extra_log=live_log if live_available and log.resolve()!=live_log.resolve() else None
        def file_stamp(file):
            try:
                st=file.stat()
                return (st.st_ino,st.st_mtime_ns,st.st_size)
            except OSError:
                return None
        try:
            notebook=BASE/"workbench-history.json"
            try:
                notebook_stamp=notebook.stat().st_mtime_ns
            except OSError:
                notebook_stamp=None
            stamp=(file_stamp(log),file_stamp(extra_log) if extra_log else None,notebook_stamp)
            if stamp!=self.log_stamp:
                raw=deque(maxlen=2000)
                next_line=0
                for source in (log,extra_log):
                    if source is None:
                        continue
                    trusted=live_available and source.resolve()==live_log.resolve()
                    try:
                        with source.open(encoding="utf-8",errors="replace") as f:
                            for line in f:
                                if line.strip():
                                    raw.append((next_line,line,trusted,source==log))
                                next_line+=1
                    except FileNotFoundError:
                        pass
                # Merge against the original line number AND content. A rotated
                # or replaced log must not get notes attached to unrelated rows.
                try:
                    notes=json.loads(notebook.read_text(encoding="utf-8"))
                    if not isinstance(notes,dict): notes={}
                except (OSError,ValueError):
                    notes={}
                hist=self.restored_history[:]
                def add(i,line,tejas):
                    for row in textwrap.wrap(line,LOGW-2,break_on_hyphens=False):
                        hist.extend((i+self.live_sequence_offset,part,tejas) for part in logs["wrapped"](row,LOGW-1))
                speaker="[A.M. Tejas] "
                for i,line,trusted,base in raw:
                    if trusted and line.startswith(PROGRESS_HISTORY_PREFIX):
                        event=progress_from_line(line)
                        if event is not None:
                            hist.append((i+self.live_sequence_offset,event,False))
                        continue
                    note=notes.get(str(i)) if base else None
                    digest=hashlib.sha256(line.rstrip("\n").encode()).hexdigest() if note else None
                    if (isinstance(note,list) and len(note)==2 and digest==note[0]
                            and isinstance(note[1],str)):
                        add(i,speaker+note[1],True)
                    if line.startswith("[TEJAS] "):
                        line=speaker+line[len("[TEJAS] "):]
                    add(i,line,is_tejas_entry(line))
                if self.scroll and self.history:
                    self.scroll=min(max(0,len(hist)-self.note_capacity()),self.scroll+max(0,len(hist)-len(self.history)))
                self.history=hist
                self.log_stamp=stamp
                self.update_log_layer()
        except OSError: pass
        now=instant or dt.datetime.now(dt.timezone.utc)
        today=now.astimezone(desk["PACIFIC"]).date()
        if int(now.timestamp())!=self.health_stamp:
            self.telemetry=self.sensors.sample()
            self.health_stamp=int(now.timestamp())
        calendar_day=calendar_date if calendar_date is not None else today
        mark=(int(now.timestamp()),calendar_day)
        if mark!=self.desk_stamp:
            points=[desk["reading"](18,RW),desk["month_screen"](12,RW,calendar_day,graphical=True)]
            if points!=self.last_chunk:
                surf,cr=self.layer(RW*CW,32*CH,(RX*CW,0))
                self.draw_desk(cr,points)
                self.desk_surface=surf
                self.last_chunk=points
            self.desk_stamp=mark
        stamp=int(now.timestamp()*3)
        if stamp!=self.sky_stamp:
            surf,cr=self.layer(RW*CW,34*CH,(RX*CW,33*CH))
            self.draw_solar(cr,now)
            self.sky_surface=surf
            self.sky_stamp=stamp
        self.clock=today

    def draw_desk(self,cr,points):
        for base,items in zip((1,20),points):
            for y,x,s,c in items:
                if base==20 and c in (3,5,6):
                    # Inset the fill inside the event ring so both read on the same date.
                    left, top = x*CW-3, (base+y)*CH
                    w, h = 22, CH
                    if c in (3,6):
                        inset=2 if c==6 else 0
                        fill(cr,left+inset,top+inset,w-2*inset,h-2*inset,GOLD)
                    if c in (5,6):
                        cr.set_source_rgb(*rgb(VIOLET))
                        cr.set_line_width(1)
                        cr.rectangle(left+.5,top+.5,w-1,h-1)
                        cr.stroke()
                    text(cr,x,base+y,s,INK0[3 if c in (3,6) else 0])
                else:
                    if c==3:
                        fill(cr,x*CW,(base+y)*CH,len(s)*CW,CH,GOLD)
                    text(cr,x,y+base,s,INK0[c])

    def draw_solar(self,cr,now):
        if self.solar_pixel is not None:
            cr.save()
            try:
                self.solar_pixel.paint(cr,orbits,now,RW*CW,34*CH,joined_header=True,shared_sky=True)
                self.solar_pixel_painted+=1
            except Exception as exc:
                print(f"Pixel sky fell back to ASCII: {type(exc).__name__}: {exc}",flush=True)
                self.solar_pixel=None
            finally:
                cr.restore()
        if self.solar_pixel is None:
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            for y,x,s,c in sky_runs(orbits["frame"](RW,34,now)): text(cr,x,y,s,SKY[c])

    def rule(self,cr,x,y,w,h,ink):
        # The shutdown cut collects physical separator rules separately.
        dest=self.goodnight_capture[1] if self.goodnight_capture else cr
        fill(dest,x,y,w,h,ink)

    def band(self,cr,col,row,width,label,ink=VIOLET):
        self.rule(cr,col*CW,row*CH+7,width*CW,1,ink)
        fill(cr,(col+1)*CW,row*CH,(len(label)+2)*CW,CH,CANVAS)
        text(cr,col+2,row,label,GOLD)

    def rows(self,cr,key,top,count,now):
        mod=self.instruments.get(key)
        try:
            grid=mod.rows(now) if mod else []
        except Exception as e:
            print(f"{key} format: {type(e).__name__}",flush=True) if key not in self.data else None
            self.data[key]=True
            grid=[]
        for idx,(line,color) in enumerate((grid or [("  Waiting for "+key+" data.","#a99bbc")])[:count]):
            clean="".join(ch if ch.isprintable() else " " for ch in str(line))
            text(cr,DATA_X+2,top+idx,clean[:DATA_W-3],color)

    def weather_panel(self,cr,top,count,now):
        mod=self.instruments.get("weather")
        if not mod or not hasattr(mod,"frame"):
            self.rows(cr,"weather",top,count,now)
            return
        try:
            grid,sprites=mod.frame(now)
            cr.save()
            try:
                cr.rectangle((DATA_X+1)*CW,top*CH,(DATA_W-2)*CW,count*CH)
                cr.clip()
                for idx,(line,color) in enumerate(grid[:count]):
                    text(cr,DATA_X+2,top+idx,line[:DATA_W-3],color)
                for row,col,pixel,key in sprites:
                    if row>=count:
                        continue
                    # Forecast's 13px sprite sits in the middle of its 3-cell slot.
                    x=(DATA_X+2+col)*CW+(2 if pixel==3 else (3*CW-13)//2)
                    y=(top+row)*CH+(4 if pixel==3 else 1)
                    for iy,pixels in enumerate(mod.PIXELS[key]):
                        for ix,pigment in enumerate(pixels):
                            if pigment != ".":
                                fill(cr,x+ix*pixel,y+iy*pixel,pixel,pixel,mod.PIXEL_COLORS[pigment])
            finally:
                cr.restore()
        except Exception as exc:
            if "weather_pixel" not in self.data:
                print(f"weather paint: {type(exc).__name__}",flush=True)
                self.data["weather_pixel"]=True
            self.rows(cr,"weather",top,count,now)

    def market_panel(self, cr, now, opening=None, amount=1., transition_ink=None):
        try:
            import market_pixel
            market_pixel.paint(cr, (DATA_X+1)*CW, (MARKET_Y+1)*CH, (DATA_W-2)*CW, MARKET_ROWS*CH, now, shared_sky=True,
                               shutdown_capture=self.goodnight_capture[0] if self.goodnight_capture else None,
                               opening=opening,amount=amount,transition_ink=transition_ink)
        except Exception as exc:
            if 'market-pixel' not in self.data:
                print(f'Market chart paint failed: {type(exc).__name__}', flush=True)
                self.data['market-pixel'] = True
            self.rows(cr, 'market', MARKET_Y+1, MARKET_ROWS, now)

    def metar_panel(self, cr, now):
        self.band(cr,DATA_X,METAR_Y,DATA_W,"AVIATION WX / WESTERN U.S.")
        mod=self.instruments.get("metar")
        if not mod:
            text(cr,DATA_X+2,METAR_Y+2,"Weather feed unavailable.","#ad9bbc")
            return
        records, source_state=mod.frame(now)
        cr.save()
        try:
            # Use the outer padding for a two-cell gutter between airport groups.
            group_x, group_width, group_gutter = DATA_X + .5, 26, 2
            pitch = group_width + group_gutter
            cr.rectangle((DATA_X+.25)*CW,(METAR_Y+1)*CH,(DATA_W-.5)*CW,METAR_ROWS*CH)
            cr.clip()
            # Anchor header and value pairs to the same character cells.
            airport_col, cat_col, wind_col, vis_col, age_col = 0, 4.5, 10, 17.5, 23
            for column in range(2):
                x=group_x+pitch*column
                for offset, label in ((airport_col,"IATA"), (cat_col,"CAT"),
                                      (wind_col,"WIND"), (vis_col,"VIS"), (age_col,"AGE")):
                    text(cr,x+offset,METAR_Y+1,label,"#ad9bbc")
            for ii,(airport,cat,wind,vis,age,ink) in enumerate(records):
                x=group_x+pitch*(ii%2)
                y=METAR_Y+2+ii//2
                if ii//2%2==0:
                    cr.set_source_rgba(*rgb("#332037"),.44)
                    cr.rectangle(x*CW,y*CH,group_width*CW,CH)
                    cr.fill()
                text(cr,x+airport_col,y,airport,"#f6eaff")
                text(cr,x+cat_col,y,cat,ink)
                detail_ink = "#ecdeef" if cat!="OLD" else "#ad9bbc"
                for offset, value in ((wind_col,wind), (vis_col,vis), (age_col,age)):
                    text(cr,x+offset,y,value,detail_ink)
            text(cr,DATA_X+1,METAR_Y+METAR_ROWS,f"NOAA AWC / {source_state}   Wind kt · vis mi   Not for flight", "#ad9bbc")
        finally:
            cr.restore()

    def top_instruments(self,cr):
        cpu,temp,rpm,fan,levels=self.telemetry
        def meter(value,ceil,n):
            a=max(0,min(n,round(value/ceil*n))) if value is not None else 0
            return "["+"="*a+"."*(n-a)+"]"
        labels=[
            ("CPU "+(f"{cpu:3.0f}%" if cpu is not None else "  --"),meter(cpu,100,8),"#ecd5ff"),
            ("TEMP "+(f"{temp:4.1f}°C" if temp is not None else "    --"),meter(temp,85,8),"#ffd78e"),
            ("FAN "+(f"{rpm:4d} RPM" if rpm is not None else "---- RPM")+" "+
             (f"L{fan}/{levels}" if fan is not None and levels is not None else "L-/-"),
             meter(fan,levels or 4,levels or 4),"#98e4ee")]
        widths=[len(a)+1+len(b) for a,b,_ in labels]
        group_width=sum(widths)+3*(len(widths)-1)
        # Share the top row with weather without entering the data column.
        title_end=3+len("WORKBENCH")
        x=(title_end+DATA_X-0.5-group_width)/2
        fill(cr,(x-2)*CW,0,(group_width+4)*CW,CH,CANVAS)
        for (label,bar,ink),w in zip(labels,widths):
            text(cr,x,0,label,ink)
            text(cr,x+len(label)+1,0,bar,ink)
            x+=w+3

    def paint_stars(self,cr,now):
        edge=CORNER_Y*CH
        if self.pixel_corner is not None:
            # Reuse the same moving stars behind the whole wall's soft edge.
            edge=max(edge,ROW*CH-(self.corner_art.H-self.corner_art.SKY_FADE_ROWS)*3)
        shared_stars.paint(cr,orbits["STARS"],COL*CW,ROW*CH,WW*CW,edge,now.timestamp()-946728000)

    def shutdown_planes(self, opening_seed=None):
        # Collect just the visible frame in memory. Never save calendar or
        # notebook contents, and never copy the full scrollback.
        w,h=COL*CW,ROW*CH
        art,actx=self.layer(w,h)
        rules,rctx=self.layer(w,h)
        glyphs=[]
        attrs=("log_surface","desk_surface","sky_surface","log_stamp",
               "desk_stamp","sky_stamp","last_chunk","sky_pre_stamp")
        attrs=tuple(name for name in attrs if hasattr(self,name))
        saved={name:getattr(self,name) for name in attrs}
        self.goodnight_capture=(glyphs,rctx)
        try:
            self.log_stamp=self.desk_stamp=self.sky_stamp=self.last_chunk=None
            if opening_seed is None:
                self.update_log_layer()
            else:
                # read() captures a fresh copy of the visible rows below.
                # Capturing first as well double-paints antialiased glyph edges
                # in the opening, making normal ink look dimmer at the handoff.
                self.log_surface=None
            instant=dt.datetime.now(dt.timezone.utc)
            self.read(calendar_date=live_handoff.OPENING_CALENDAR_DATE if opening_seed is not None else None, instant=instant)
            if opening_seed is not None:
                if self.log_surface is None:
                    self.update_log_layer()
                opening_seed["calendar"]=self.desk_surface
                opening_seed["now"]=instant
                opening_seed["glyphs"]=glyphs
                if self.instruments.get("maps"):
                    opening_seed["maps"]=self.instruments["maps"].opening_state(opening_seed["now"])
                try:
                    import market_pixel
                    opening_seed["market"]=market_pixel.opening_state(opening_seed["now"])
                except (ImportError,ValueError,TypeError,KeyError):
                    pass
            self.paint(actx,w,h,handoff=opening_seed,amount=0. if opening_seed is not None else 1.)
            art.flush(); rules.flush()
            return art,rules,tuple(glyphs)
        finally:
            self.goodnight_capture=None
            for name,value in saved.items():
                setattr(self,name,value)

    def paint_goodnight(self,cr,width,height,timing,planes,*,age=None):
        age=time.monotonic()-timing.started if age is None else age
        opacity=goodbye.scene_opacity(age)
        cr.set_source_rgb(*CANVAS_RGB)
        cr.paint()
        if opacity<=0:
            return timing.finished(age)
        if opacity<1:
            cr.push_group()
            cr.set_source_rgb(*CANVAS_RGB)
            cr.paint()
        if not planes:
            self.paint(cr,width,height)
        else:
            w,h=COL*CW,ROW*CH
            scale=min(width/w,height/h)
            xx=(width-w*scale)/2; yy=(height-h*scale)/2
            cr.save()
            cr.translate(xx,yy); cr.scale(scale,scale)
            self.paint_stars(cr,dt.datetime.now(dt.timezone.utc))
            art,rules,glyphs=planes
            goodbye.reveal(cr,rules,age,.08,.27,w,h)
            goodbye.reveal(cr,art,age,goodbye.ART_LAG,goodbye.ART_WINDOW,w,h)
            goodbye.draw_ink(cr,glyphs,age,w,h)
            cr.restore()
        self.paint_corner(cr,width,height,exit_age=age)
        # Apply the existing power acknowledgement to the whole first frame,
        # including the room, red LED, and gold pulse.
        if age<.60:
            cr.set_source_rgba(0,0,0,.15*(1-goodbye.ease((age-.12)/.48)))
            cr.paint()
        w,h=COL*CW,ROW*CH
        scale=min(width/w,height/h)
        xx=(width-w*scale)/2; yy=(height-h*scale)/2
        cx,cy=self.pet_focus
        goodbye.spotlight(cr,width,height,xx+cx*scale,yy+cy*scale,age)
        if opacity<1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(opacity)
        return False

    def paint_opening(self,cr,width,height,cue,planes):
        # The console and the first compositor frame use the same violet.
        cr.set_source_rgb(*CANVAS_RGB)
        cr.paint()
        w,h=COL*CW,ROW*CH
        scale=min(width/w,height/h)
        xx=(width-w*scale)/2
        yy=(height-h*scale)/2
        full_corner=cue.room>=1 and not cue.dim
        cr.save()
        cr.translate(xx,yy)
        cr.scale(scale,scale)
        if cue.stars>0:
            if cue.stars<1:
                cr.push_group()
            self.paint_stars(cr,dt.datetime.now(dt.timezone.utc))
            if cue.stars<1:
                cr.pop_group_to_source()
                cr.paint_with_alpha(cue.stars)
        if cue.show_panels:
            art,rules,glyphs=planes
            age=cue.wipe_age
            goodbye.reveal(cr,rules,age,.08,.27,w,h)
            goodbye.reveal(cr,art,age,goodbye.ART_LAG,goodbye.ART_WINDOW,w,h)
            goodbye.draw_ink(cr,glyphs,age,w,h)
        cr.restore()
        if full_corner:
            self.paint_corner(cr,width,height)
            return
        frame=None
        if self.pixel_corner is not None and cue.room>0:
            frame=self.pixel_corner.at(cue.elapsed)
            cr.save()
            cr.translate(xx, yy+(h-53*3)*scale)
            cr.scale(scale*3,scale*3)
            surf=self.corner_art.render(frame,cue.elapsed,include_dog=not frame.arrival,
                                        spectrum=self.afterglow_bands())
            cr.set_source_surface(surf,0,0)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint_with_alpha(cue.room)
            cr.restore()
        arriving=frame is not None and frame.arrival in ("drop","land")
        if arriving:
            top=yy+(h-53*3)*scale
            step=3*scale
            max_lift=top/step+self.corner_art.FLOOR+9
            lift=max_lift*(1-frame.fall_progress)
            cx=xx+round(frame.x)*step
            cy=top+(self.corner_art.FLOOR-round(lift)-12)*step
        if cue.dim>0:
            if arriving:
                # The opening light rides with the same snapped sprite
                # coordinates. Both ends of the gradient converge to zero
                # as the room light comes up; there is no halo to turn off.
                # Fade its edge in as the dog emerges from above the viewport.
                strength=goodbye.ease(min(1., max(0., (cy/scale+51)/75)))
                edge=cue.dim
                inner=edge*(1-.92*strength)
                glow=cairo.RadialGradient(cx,cy,0.,cx,cy,132*scale)
                for stop,blend in ((0.,0.),(.28,0.),(.47,.14),(.66,.50),(.85,.89),(1.,1.)):
                    glow.add_color_stop_rgba(stop,0,0,0,inner+(edge-inner)*blend)
                cr.set_source(glow)
            else:
                cr.set_source_rgba(0,0,0,cue.dim)
            cr.paint()
        if arriving:
            cr.save()
            cr.translate(xx,top)
            cr.scale(step,step)
            self.corner_art.draw_arriving_dog(cr,frame,cue.elapsed,lift)
            cr.restore()
            self.opening_drop_frames=getattr(self,"opening_drop_frames",0)+1

    def transition_desk(self,cr,glyphs,seed,amount):
        # Only the date/event accents blend; no calendar-sized text raster fades.
        if self.last_chunk is None:
            return
        x=RX*CW
        if seed.get("desk_source") is not self.desk_surface:
            seed["desk_source"]=self.desk_surface
            ink=[]
            surf,c=self.layer(RW*CW,32*CH)
            self.draw_desk(goodbye.Pen(c,ink,x,0),self.last_chunk)
            seed["desk_live"]=(surf,ink)
        surf,ink=seed["desk_live"]
        glyphs.extend(ink)
        live_handoff.mix(cr,seed.get("calendar"),surf,x,0,amount)

    def transition_solar(self,cr,glyphs,seed,now,amount):
        then=seed["now"]
        instant=then+(now-then)*amount
        stamp=int(instant.timestamp()*8)
        if seed.get("solar_stamp")!=stamp:
            ink=[]
            surf,c=self.layer(RW*CW,34*CH)
            self.draw_solar(goodbye.Pen(c,ink,RX*CW,33*CH),instant)
            seed["solar_stamp"]=stamp
            seed["solar_live"]=(surf,ink)
        surf,ink=seed["solar_live"]
        glyphs.extend(ink)
        cr.set_source_surface(surf,RX*CW,33*CH)
        cr.paint()

    def paint(self,cr,width,height,*,handoff=None,amount=1.):
        scale=min(width/(COL*CW),height/(ROW*CH))
        xx=(width-COL*CW*scale)/2; yy=(height-ROW*CH*scale)/2
        if not self.goodnight_capture:
            cr.set_source_rgb(*CANVAS_RGB); cr.paint()
        cr.save(); cr.translate(xx,yy); cr.scale(scale,scale)
        now=(handoff.get("now") if handoff is not None and self.goodnight_capture else None) or dt.datetime.now(dt.timezone.utc)
        if not self.goodnight_capture:
            self.paint_stars(cr,now)
        else:
            cr=goodbye.Pen(cr,self.goodnight_capture[0])
        transition=handoff is not None and not self.goodnight_capture and amount<1.
        live_ink=[]
        if transition:
            target=cr
            cr=live_handoff.ScenePen(cr,live_ink)
            # Use the usual notebook surface, including its exact typography and
            # pixel sampling. New notes still append normally during this cue.
            if self.log_surface is not None:
                cr.set_source_surface(self.log_surface,0,CH)
                cr.paint()
            self.transition_desk(cr, live_ink, handoff, amount)
            self.transition_solar(cr, live_ink, handoff, now, amount)
        else:
            for surf,x,y in ((self.log_surface,0,CH),(self.desk_surface,RX*CW,0),(self.sky_surface,RX*CW,33*CH)):
                if surf is not None:
                    cr.set_source_surface(surf,x,y); cr.paint()
        cr.select_font_face("DejaVu Sans Mono",0,0);cr.set_font_size(13.2)
        self.rule(cr,DATA_X*CW-4,8,1,CORNER_Y*CH-8,VIOLET)
        self.band(cr,DATA_X,0,DATA_W,"LOCAL WEATHER / MORGAN HILL")
        self.band(cr,DATA_X,MARKET_Y,DATA_W,"USD MARKET BOARD")
        self.band(cr,DATA_X,MAP_Y,DATA_W,"EARTH / LOCAL TRAFFIC")
        self.weather_panel(cr, 1, WEATHER_ROWS, now)
        self.market_panel(cr,now,handoff.get("market") if handoff else None,amount,
                          transition_ink=live_ink if transition else None)
        maps=self.instruments.get("maps")
        if maps:
            cr.save()
            cr.rectangle(DATA_X*CW,(MAP_Y+1)*CH,DATA_W*CW,MAP_ROWS*CH)
            cr.clip()
            try: maps.paint(cr,(DATA_X+1)*CW,(MAP_Y+1)*CH,(DATA_W-2)*CW,MAP_ROWS*CH,now,shared_sky=True,
                            opening=handoff.get("maps") if handoff else None,amount=amount,caption_live=transition)
            except Exception as e:
                if "maps" not in self.data:
                    print(f"map paint: {type(e).__name__}",flush=True)
                    self.data["maps"]=True
                text(cr,DATA_X+2,MAP_Y+2,"Map temporarily unavailable","#a99bbc")
            finally: cr.restore()
        else: text(cr,DATA_X+2,MAP_Y+2,"Waiting for map data.","#a99bbc")
        self.metar_panel(cr, now)
        self.rule(cr,RX*CW-4,8,1,19*CH,GOLD)
        self.rule(cr,RX*CW-4,19*CH,1,48*CH,VIOLET)
        for col,row,label,ink in (
            (0,0,"WORKBENCH"+("  ↑" if self.scroll else ""),VIOLET),
            (RX,0,"Reminders for later",GOLD),(RX,19,"CALENDAR",VIOLET),
            (RX,32,"SOLAR INSTRUMENT",VIOLET)
        ):
            right=DATA_X if col==0 else COL
            self.rule(cr,col*CW,row*CH+7,(right-col)*CW,1,ink)
            fill(cr,(col+2)*CW,row*CH,(len(label)+2)*CW,CH,CANVAS)
            text(cr,col+3,row,label,GOLD)
        self.top_instruments(cr)
        if transition:
            # Opening notebook glyphs belong to the opening wipe alone. Don't
            # draw them over the regular notebook surface during the handoff.
            if "instrument_ink" not in handoff:
                def is_notebook_line(g):
                    x,y=live_handoff.glyph_key(g)
                    return 0<=x<LOGW*CW and CH<=y<CORNER_Y*CH
                handoff["instrument_ink"]=tuple(g for g in handoff["glyphs"] if not is_notebook_line(g))
            live_handoff.ink(target,handoff["instrument_ink"],live_ink,amount)
        if not self.goodnight_capture:
            progress_cr=target if transition else cr
            paint_row(progress_cr,LOGW,CORNER_Y-1,CW,CH,self.render_row.line)
            first=CORNER_Y-bool(self.render_row.line)-len(self.render_row.jobs)
            for i,job in enumerate(self.render_row.jobs):
                paint_job(progress_cr,LOGW,first+i,CW,CH,job)
        cr.restore()
        if self.goodnight_capture:
            return
        self.draw_count+=1
        if self.draw_count == 3:
            print("CHOP_GUI_READY: three graphical frames painted",flush=True)

    def paint_corner(self,cr,width,height,local=False,*,exit_age=None):
        # Its own GTK layer runs at 25 Hz without making the instruments
        # refresh or redrawing their surfaces at the pet's animation rate.
        if width <= 0 or height <= 0:
            return
        scale=min(width/(COL*CW),height/(ROW*CH))
        xx=(width-COL*CW*scale)/2
        yy=(height-ROW*CH*scale)/2
        if local:
            scale=min(width/(WW*CW),height/((ROW-CORNER_Y)*CH))
            xx=0
            yy=height-ROW*CH*scale
        age=max(0.,time.monotonic()-self.start)
        cr.save()
        try:
            cr.translate(xx,yy)
            cr.scale(scale,scale)
            cr.rectangle(0,CORNER_Y*CH,WW*CW,(ROW-CORNER_Y)*CH)
            cr.clip()
            if self.pixel_corner is not None:
                try:
                    frame=self.pixel_corner.at(age)
                    floor=getattr(self.corner_art,"FLOOR",46)
                    self.pet_focus=(round(frame.x)*3,ROW*CH-(53-floor+11)*3)
                    surface=self.corner_art.render(frame,age,spectrum=self.afterglow_bands(),
                                                   exit_age=exit_age)
                    if (surface.get_width(),surface.get_height()) != (408,53):
                        raise ValueError("Unexpected native Corner dimensions")
                    cr.save()
                    try:
                        cr.translate(0,ROW*CH-surface.get_height()*3)
                        cr.scale(3,3)
                        cr.set_source_surface(surface)
                        cr.get_source().set_filter(cairo.FILTER_NEAREST)
                        cr.paint()
                    finally:
                        cr.restore()
                    self.corner_painted += 1
                    if self.corner_painted == 3:
                        print("PIXEL_CORNER_READY: three graphical frames painted",flush=True)
                    return
                except Exception as e:
                    print(f"Pixel Corner fell back to ASCII: {type(e).__name__}: {e}",flush=True)
                    self.pixel_corner = None
            for (y,x),(ch,c) in pet["scene"](age,WW).items():
                text(cr,x,PET_Y+y,ch,PET.get(c,"#e6c5ec"))
        finally:
            cr.restore()

    def event_day(self,col,row):
        if col<0 or col>=28 or not 2<=row<12:
            return None
        weeks=calendar.Calendar(6).monthdayscalendar(self.clock.year,self.clock.month)
        step=2 if 2+len(weeks)*2<=12 else 1
        wi=(row-2)//step
        if wi>=len(weeks) or (row-2)%step!=0: return None
        d=weeks[wi][col//4]
        return self.clock.replace(day=d) if d else None

    def details(self,day):
        return [title+("\n"+kind if kind else "") for d,title,kind in desk["events"]() if d==day]

class App(Gtk.Application):
    def __init__(self,smoke=False,preview=False,shutdown_smoke=False,startup_smoke=False):
        super().__init__(application_id="local.chopshop.Home",flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.smoke=smoke
        self.preview=preview
        self.shutdown_smoke=shutdown_smoke
        self.startup_smoke=startup_smoke
        self.opening_pending=startup_smoke or (
            not (smoke or preview or shutdown_smoke) and os.environ.get("CHOP_SKIP_OPENING") != "1"
        )
        self.opening=None
        self.opening_planes=None
        self.opening_frames=0
        self.opening_seed=None
        self.live_handoff=None
        snapshot=None
        if os.environ.get("CHOP_ENABLE_SHUTDOWN_ANIMATION") == "1" and not (smoke or preview or shutdown_smoke or startup_smoke):
            try:
                snapshot=Snapshot(LOG_ROWS)
            except OSError:
                pass
        self.shop=Shop(random_corner_start=self.opening_pending, snapshot=snapshot)
        if (self.shop.pixel_corner is not None and os.environ.get("CHOP_AFTERGLOW_AUDIO") == "1"
                and not (smoke or preview or shutdown_smoke or startup_smoke)):
            try:
                from afterglow_audio import OutputSpectrum
                self.shop.corner_audio=OutputSpectrum()
                self.shop.corner_audio.start()
            except (ImportError, OSError):
                self.shop.corner_audio=None
        self.power=None
        self.manual_preview=False
        self.goodnight=None
        self.goodnight_planes=None
        self.final_frames=0

    def do_shutdown(self):
        if self.shop.corner_audio is not None:
            self.shop.corner_audio.close()
        Gtk.Application.do_shutdown(self)

    def do_activate(self):
        w=Gtk.ApplicationWindow(application=self,title="Chop’s Shop")
        w.set_default_size(1600,900); w.set_decorated(False)
        if os.environ.get('CHOP_POINTER_DISABLED') == '1':
            w.set_cursor_from_name('none')
        pad=Gtk.DrawingArea(); pad.set_focusable(True)
        pad.set_draw_func(self.draw_pad)
        corner=Gtk.DrawingArea()
        corner.set_can_target(False)
        corner.set_halign(Gtk.Align.START)
        corner.set_valign(Gtk.Align.END)
        corner.set_draw_func(lambda a,cr,x,y:self.shop.paint_corner(cr,x,y,local=True))
        self.corner_geometry=None
        layers=Gtk.Overlay()
        layers.set_child(pad)
        layers.add_overlay(corner)
        layers.set_clip_overlay(corner,True)
        w.set_child(layers)
        self.pad=pad
        self.corner=corner
        click=Gtk.GestureClick.new()
        click.connect("pressed",self.clicked)
        pad.add_controller(click)
        scroll=Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        scroll.connect("scroll",self.scrolled)
        pad.add_controller(scroll)
        key=Gtk.EventControllerKey.new()
        key.connect("key-pressed",self.key)
        pad.add_controller(key)
        if self.opening_pending:
            self.corner.set_visible(False)
        w.fullscreen(); w.present();pad.grab_focus()
        if self.opening_pending:
            GLib.idle_add(self.begin_opening)
        GLib.timeout_add(120,self.update)
        GLib.timeout_add(40 if self.shop.pixel_corner is not None else 120,self.update_corner)
        if self.smoke:
            GLib.timeout_add(1500,self.verify)
        elif self.preview or self.shutdown_smoke:
            GLib.timeout_add(850,self.start_preview)
        elif not self.startup_smoke:
            if os.environ.get("CHOP_ENABLE_SHUTDOWN_ANIMATION") == "1":
                from shop_power import PowerLifecycle
                self.power=PowerLifecycle(self.begin_power_goodnight,self.release_goodnight,
                                          self.shop.feeds_quiet,self.cancel_goodnight)
            if hasattr(GLib, "unix_signal_add") and hasattr(signal, "SIGUSR1"):
                GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGUSR1,self.preview_on_screen)

    def begin_opening(self):
        if not self.opening_pending:
            return False
        self.opening_pending=False
        try:
            self.opening_seed={}
            self.opening_planes=self.shop.shutdown_planes(self.opening_seed)
        except Exception as exc:
            # The Shop must still be usable if a painter fails to separate.
            self.corner.set_visible(True)
            self.pad.queue_draw()
            print(f"OPENING_CAPTURE_FAILED: {type(exc).__name__}",flush=True)
            if self.startup_smoke:
                self.quit()
            return False
        self.shop.start=time.monotonic()
        self.opening=Opening(started=self.shop.start)
        print("SHOP_OPENING_STARTED",flush=True)
        self.pad.queue_draw()
        GLib.timeout_add(40,self.tick_opening,self.opening)
        return False

    def clear_opening(self):
        self.opening_pending=False
        self.opening=None
        self.opening_planes=None
        self.opening_seed=None
        self.live_handoff=None

    def tick_opening(self,serial):
        if self.opening is not serial:
            return False
        if not serial.done(time.monotonic()):
            self.pad.queue_draw()
            return True
        if self.startup_smoke:
            assert self.opening_frames>25 and len(self.opening_planes[2])>30
            assert self.shop.pixel_corner is not None and self.shop.corner_painted>25
            assert self.shop.opening_drop_frames>12
        seed=self.opening_seed
        self.clear_opening()
        if seed:
            self.live_handoff=(time.monotonic(),seed)
            print("LIVE_HANDOFF_STARTED",flush=True)
            GLib.timeout_add(40,self.tick_live_handoff,self.live_handoff)
        self.corner.set_visible(True)
        self.update_corner()
        self.pad.queue_draw()
        return False

    def tick_live_handoff(self, serial):
        if self.live_handoff is not serial:
            return False
        self.pad.queue_draw()
        if time.monotonic()-serial[0]<live_handoff.DURATION:
            return True
        self.live_handoff=None
        print("LIVE_HANDOFF_DONE",flush=True)
        if self.startup_smoke:
            GLib.timeout_add(350,self.verify_opening)
        return False

    def verify_opening(self):
        assert self.shop.draw_count>0 and self.corner.get_mapped()
        print("OPENING_SMOKE_OK: violet, stars, live arrival, reversed content planes, normal dashboard",flush=True)
        self.quit()
        return False

    def preview_on_screen(self):
        if self.goodnight is None and self.opening is None and not self.opening_pending:
            self.manual_preview=True
            print("GOODNIGHT_REHEARSAL_STARTED",flush=True)
            self.start_preview()
        return True

    def begin_power_goodnight(self):
        # Freeze precisely what was on screen. Disk flush must not delay the
        # first dimmed frame; the existing shutdown animation gives it time.
        rows=self.shop.visible_workbench
        snapshot=self.shop.snapshot
        if self.manual_preview:
            self.cancel_goodnight()
            self.manual_preview=False
        self.begin_goodnight()
        if snapshot is not None:
            def save():
                try:
                    snapshot.save(rows)
                    print(f"WORKBENCH_SAVED: {len(rows)} visible rows",flush=True)
                except (OSError, ValueError) as exc:
                    print(f"WORKBENCH_SAVE_FAILED: {type(exc).__name__}",flush=True)
            threading.Thread(target=save,name="workbench-save",daemon=True).start()

    def start_preview(self):
        self.begin_goodnight()
        serial=self.goodnight
        def release_if_current():
            if self.goodnight is serial:
                self.release_goodnight()
            return False
        GLib.timeout_add(3650,release_if_current)
        return False

    def begin_goodnight(self):
        if self.goodnight is not None:
            return False
        if self.opening is not None or self.opening_pending:
            if self.shop.pixel_corner is not None:
                self.shop.pixel_corner.skip_arrival()
        self.clear_opening()
        if self.shop.active_pop:
            self.shop.active_pop.popdown()
        self.shop.pause_feeds()
        self.goodnight=goodbye.Timing(time.monotonic())
        self.goodnight_planes=None
        self.final_frames=0
        self.corner.set_visible(False)
        self.pad.queue_draw()
        GLib.timeout_add(45,self.capture_goodnight,self.goodnight)
        GLib.timeout_add(40,self.tick_goodnight,self.goodnight)
        return False

    def capture_goodnight(self,serial):
        if self.goodnight is not serial:
            return False
        try:
            self.goodnight_planes=self.shop.shutdown_planes()
        except (ValueError,OSError,cairo.Error) as exc:
            # Keep the iris available even if an optional paint layer failed.
            print(f"GOODNIGHT_CAPTURE_FAILED: {type(exc).__name__}",flush=True)
        return False

    def release_goodnight(self):
        if self.goodnight is not None:
            self.goodnight.release(time.monotonic())
        return False

    def cancel_goodnight(self):
        if self.goodnight is not None:
            self.goodnight=None
            self.goodnight_planes=None
            self.shop.resume_feeds()
            self.corner.set_visible(True)
            self.pad.queue_draw()
        return False

    def tick_goodnight(self,serial):
        if self.goodnight is not serial:
            return False
        self.pad.queue_draw()
        return True

    def draw_pad(self,area,cr,w,h):
        if w <= 0 or h <= 0:
            return
        if self.opening_pending:
            cr.set_source_rgb(*CANVAS_RGB)
            cr.paint()
            return
        if self.opening is not None:
            cue=self.opening.frame(time.monotonic())
            self.shop.paint_opening(cr,w,h,cue,self.opening_planes)
            self.opening_frames+=1
            return
        if self.goodnight is None:
            if self.live_handoff is None:
                self.shop.paint(cr,w,h)
            else:
                started,seed=self.live_handoff
                self.shop.paint(cr,w,h,handoff=seed,amount=live_handoff.progress(time.monotonic()-started))
            return
        if not self.shop.paint_goodnight(cr,w,h,self.goodnight,self.goodnight_planes):
            return
        self.final_frames+=1
        if self.final_frames == 2:
            # Dispatch outside the draw so the violet GTK frame can commit.
            GLib.timeout_add(20,self.finish_goodnight,self.goodnight)

    def finish_goodnight(self,serial):
        if self.goodnight is not serial:
            return False
        if self.shutdown_smoke:
            assert self.goodnight_planes and len(self.goodnight_planes[2])>30
            art,rules,_glyphs=self.goodnight_planes
            assert any(memoryview(art.get_data())[3::4]), "Empty art plane"
            assert any(memoryview(rules.get_data())[3::4]), "Empty separator plane"
            if self.shop.pixel_corner is not None:
                assert self.shop.corner_painted>3
            assert self.shop.feeds_quiet()
            print("GOODNIGHT_SMOKE_OK: captured text/art/rules, live pet, GTK violet frame",flush=True)
            self.quit()
        elif self.preview or self.manual_preview:
            self.manual_preview=False
            self.cancel_goodnight()
            print("GOODNIGHT_REHEARSAL_DONE",flush=True)
        elif self.power is not None:
            self.power.final_frame()
        return False

    def update(self):
        if self.goodnight is None and self.opening is None and not self.opening_pending and (self.smoke or self.pad.get_mapped()):
            try: self.shop.read()
            except (ValueError,OSError): pass
            self.pad.queue_draw()
        return True

    def update_corner(self):
        if self.corner.get_mapped():
            w,h=self.pad.get_width(),self.pad.get_height()
            scale=min(w/(COL*CW),h/(ROW*CH))
            geom=(round((w-COL*CW*scale)/2),round((h-ROW*CH*scale)/2),
                  round(WW*CW*scale),round((ROW-CORNER_Y)*CH*scale))
            if geom != self.corner_geometry and min(geom[2:])>0:
                x,b,cw,ch=geom
                self.corner.set_margin_start(x)
                self.corner.set_margin_bottom(b)
                self.corner.set_content_width(cw)
                self.corner.set_content_height(ch)
                self.corner_geometry=geom
            self.corner.queue_draw()
        return True

    def point(self,x,y):
        w,h=self.pad.get_width(),self.pad.get_height()
        k=min(w/(COL*CW),h/(ROW*CH))
        if k<=0:return -1,-1
        return math.floor((x-(w-COL*CW*k)/2)/(k*CW)),math.floor((y-(h-ROW*CH*k)/2)/(k*CH))

    def scrolled(self,controller,dx,dy):
        if self.goodnight is not None or self.opening is not None or self.opening_pending:
            return True
        event=controller.get_current_event()
        if event:
            try:
                ok,x,y=event.get_position()
                if ok:
                    col,row=self.point(x,y)
                    if not (0<=col<LOGW and 1<=row<CORNER_Y): return False
            except (AttributeError,TypeError,ValueError): pass
        limit=max(0,len(self.shop.history)-LOG_ROWS)
        self.shop.scroll=min(limit,max(0,self.shop.scroll+(4 if dy<0 else -4)))
        self.shop.update_log_layer(); self.pad.queue_draw()
        return True

    def key(self,ctl,keyval,keycode,state):
        if self.goodnight is not None or self.opening is not None or self.opening_pending:
            return True
        if keyval in (Gdk.KEY_Home,Gdk.KEY_End):
            self.shop.scroll=0; self.shop.update_log_layer();self.pad.queue_draw()
            return True
        return False

    def pop(self,title,body,x,y):
        if self.shop.active_pop: self.shop.active_pop.popdown()
        p=Gtk.Popover()
        p.set_parent(self.pad)
        rect=Gdk.Rectangle();rect.x=int(x);rect.y=int(y);rect.width=8;rect.height=12
        p.set_pointing_to(rect)
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9)
        for setter in (box.set_margin_top,box.set_margin_bottom,box.set_margin_start,box.set_margin_end):setter(15)
        h=Gtk.Label(label=title,xalign=0);h.add_css_class("title-4")
        d=Gtk.Label(label=body,xalign=0);d.set_wrap(True);d.set_max_width_chars(49)
        box.append(h);box.append(d);p.set_child(box)
        def close(pop):
            if self.shop.active_pop is pop:self.shop.active_pop=None
            pop.unparent()
        p.connect("closed",close)
        self.shop.active_pop=p;p.popup()

    def clicked(self,gest,n,x,y):
        if self.goodnight is not None or self.opening is not None or self.opening_pending:
            return
        col,row=self.point(x,y)
        if col<LOGW and row==0:
            self.shop.scroll=0;self.shop.update_log_layer();self.pad.queue_draw()
        if RX<=col and 20<=row<32:
            day=self.shop.event_day(col-RX-2,row-20)
            if day:self.pop(day.strftime("%A, %B %d"),"\n\n".join(self.shop.details(day)) or "No events on the calendar.",x,y)
        elif RX<=col and row==32:
            self.pop("Solar Instrument","Live top-down inner orbits, Earth and Moon zoom, and the wider solar system. Press Escape to dismiss.",x,y)
        elif 0<=col<WW and CORNER_Y<=row<ROW:
            self.pop("Chop’s Corner","This little shop runs in real time, even through a five-minute nap.",x,y)

    def verify(self):
        assert self.shop.draw_count>0 and self.shop.sky_surface and self.shop.desk_surface
        assert self.shop.log_surface and self.shop.event_day(0,0) is None
        assert not self.corner.get_can_target()
        assert self.pad.get_parent().pick(30,self.pad.get_height()-20,Gtk.PickFlags.DEFAULT) == self.pad
        if os.environ.get("CHOP_EXPECT_PIXEL_SKY") == "1":
            assert self.shop.solar_pixel is not None and self.shop.solar_pixel_painted >= 2
        if os.environ.get("CHOP_EXPECT_PIXEL_CORNER") == "1":
            assert self.shop.pixel_corner is not None and self.shop.corner_painted >= 3 and self.corner.get_height() < self.pad.get_height()*.2
        self.pop("Input check","Graphical popup",145,110)
        assert self.shop.active_pop is not None
        self.shop.active_pop.popdown()
        print("GUI_SMOKE_OK: graphical paint, live source layers, popover",flush=True)
        self.quit()
        return False

if __name__=="__main__":
    p=argparse.ArgumentParser()
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--smoke",action="store_true")
    mode.add_argument("--preview-shutdown",action="store_true",
                      help="Preview the sequence without requesting system power")
    mode.add_argument("--shutdown-smoke",action="store_true",
                      help="Verify the shutdown sequence in an isolated graphical session")
    mode.add_argument("--startup-smoke",action="store_true",help="Verify the GUI opening without a reboot")
    mode.add_argument("--check-render",type=Path)
    args=p.parse_args()
    if args.shutdown_smoke or args.startup_smoke:
        os.environ["CHOP_OFFLINE"]="1"
    if args.check_render:
        s=Shop();image=cairo.ImageSurface(cairo.FORMAT_RGB24,1920,1080)
        cr=cairo.Context(image)
        s.paint(cr,1920,1080)
        s.paint_corner(cr,1920,1080)
        image.write_to_png(str(args.check_render))
        if s.pixel_corner is not None:
            assert s.corner_painted == 1
            print("PIXEL_CORNER_HEADLESS_OK")
        if s.solar_pixel is not None:
            assert s.solar_pixel_painted >= 1
            print("PIXEL_SKY_HEADLESS_OK")
        print("RENDER_OK")
    else:
        raise SystemExit(App(args.smoke,args.preview_shutdown,args.shutdown_smoke,args.startup_smoke).run([]))
