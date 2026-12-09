#!/usr/bin/env python3
"""Chop Shop's two local, read-only dashboard views."""
import argparse, calendar, curses, datetime as dt, json, textwrap, time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parent
PACIFIC=ZoneInfo("America/Los_Angeles")
def clean(value):
    return "".join(c if c.isprintable() else " " for c in str(value))
def read_json(name):
    try:
        obj=json.loads((ROOT/name).read_text())
        return obj if isinstance(obj,list) else []
    except (OSError,ValueError):
        return []
def events():
    parsed=[]
    for e in read_json("calendar-events.json"):
        try:
            parsed.append((dt.date.fromisoformat(e["date"]),clean(e["title"]),clean(e.get("kind",""))))
        except (KeyError,TypeError,ValueError,AttributeError):
            pass
    return sorted(parsed)
def month_screen(h,w,today,*,graphical=False):
    output=[]
    def put(y,x,s,c=0):
        if 0<=y<h and x<w-1:
            output.append((y,x,s[:w-1-x],c))
    plans=events()
    evdays={d for d,_,_ in plans}
    weeks=calendar.Calendar(6).monthdayscalendar(today.year,today.month)
    step=2 if 2+len(weeks)*2<=h else 1
    has_agenda=w>=60
    grid_x=2 if has_agenda else max(1,(w-29)//2)
    put(0,grid_x,today.strftime("%B %Y").upper(),1)
    for i,name in enumerate(("SU","MO","TU","WE","TH","FR","SA")):
        put(1,grid_x+i*4,name,2)
    for wi,ws in enumerate(weeks):
        for col,day in enumerate(ws):
            if not day: continue
            d=today.replace(day=day)
            x,y=grid_x+col*4,2+step*wi
            if graphical:
                # 5: event outline; 6: event outline plus today's gold fill.
                c=(6 if d==today else 5) if d in evdays else (3 if d==today else 0)
                put(y,x,f"{day:2d}",c)
            else:
                put(y,x,f"{day:2d}",3 if d==today else (1 if d in evdays else 0))
                if d in evdays: put(y+step-1,x+(1 if step==2 else 2),"*" if step==2 else ".",2)
    if not has_agenda: return output
    x=36
    put(0,x,"NEXT EVENTS",1)
    for y in range(h): put(y,x-3,"|",2)
    upcoming=[e for e in plans if e[0]>=today]
    row=2
    for date,title,kind in upcoming[:(5 if graphical else 4)]:
        if row>=(h if graphical else h-2): break
        put(row,x,date.strftime("%m/%d"),1)
        put(row,x+7,title,0)
        if kind: put(row+1,x+7,kind,2)
        row+=2
    if not upcoming:
        put(2,x,"Nothing upcoming yet.",0)
        put(3,x,"Add an event when you have a date.",4)
    if not graphical:
        put(h-1,x,"* marker   |   gold highlight: today",4)
    return output
def reading(h,w):
    output=[]
    def put(y,x,s,c=0):
        if 0<=y<h and x<w-1:
            output.append((y,x,s[:w-1-x],c))
    put(1,2,"CHOP’S SHOP / REMINDERS FOR LATER",1)
    put(2,2,"Quiet notes worth a longer look. Chat updates continue as usual.",4)
    row=4
    for item in read_json("reading-notes.json")[:8]:
        if row>=h-3 or not isinstance(item,dict): break
        put(row,2,clean(item.get("label","NOTE")).upper(),2)
        row+=1
        put(row,2,clean(item.get("title","")),1)
        row+=1
        for line in textwrap.wrap(clean(item.get("body","")),max(10,w-5)):
            if row>=h-1: break
            put(row,2,line)
            row+=1
        row+=2
    return output
def show(scr,panel):
    try: curses.curs_set(0)
    except curses.error: pass
    colors=[0,curses.A_BOLD,curses.A_BOLD,curses.A_REVERSE,curses.A_DIM]
    if curses.has_colors():
        curses.start_color(); curses.use_default_colors()
        curses.init_pair(1,curses.COLOR_YELLOW,-1)
        curses.init_pair(2,curses.COLOR_MAGENTA,-1)
        curses.init_pair(3,curses.COLOR_BLACK,curses.COLOR_YELLOW)
        for i in (1,2,3):
            colors[i]=(curses.A_BOLD if i in (1,2) else 0)|curses.color_pair(i)
    last=None
    while True:
        h,w=scr.getmaxyx()
        today=dt.datetime.now(PACIFIC).date()
        frame=month_screen(h,w,today) if panel=='calendar' else reading(h,w)
        if (h,w,frame)!=last:
            scr.erase()
            for y,x,s,c in frame:
                try: scr.addstr(y,x,s,colors[c])
                except curses.error: pass
            scr.refresh()
            last=(h,w,frame)
        time.sleep(.8)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument("panel",choices=("calendar","reading"))
    p.add_argument("--snapshot",nargs=2,type=int,metavar=("COLS","ROWS"))
    p.add_argument("--date",type=dt.date.fromisoformat)
    args=p.parse_args()
    if not args.snapshot:
        curses.wrapper(show,args.panel)
    else:
        w,h=args.snapshot
        today=args.date or dt.datetime.now(PACIFIC).date()
        grid=[[' ']*w for _ in range(h)]
        for y,x,s,_ in month_screen(h,w,today) if args.panel=="calendar" else reading(h,w):
            grid[y][x:x+len(s)]=s
        print("\n".join("".join(row).rstrip() for row in grid))
