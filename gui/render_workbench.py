"""Temporary render progress row. No notes or counters are stored here."""
import json, time, re, math
from pathlib import Path
from workbench_progress_runtime import path, is_private
STATUS=path()/'render-live.json'

class RenderRow:
    def __init__(self):
        self.next_check=0.0
        self.line=""
        self.jobs=()
    def update(self):
        now=time.monotonic()
        if now<self.next_check:
            return False
        self.next_check=now+1.0
        line=""
        try:
            if not is_private(STATUS.parent):
                raise FileNotFoundError()
            with STATUS.open("rb") as f:
                blob=f.read(512)
            obj=json.loads(blob)
            expiry=obj["expires"]
            value=obj["line"]
            if type(expiry) is int and time.time()<expiry<time.time()+130 and isinstance(value,str) and not value.endswith(" | DONE") and 0<len(value)<=92 and all(32<=ord(c)<127 for c in value):
                line=value
        except (OSError,ValueError,TypeError,KeyError):
            pass
        jobs=read_jobs(4-bool(line))
        changed=line!=self.line or jobs!=self.jobs
        self.line=line
        self.jobs=jobs
        return changed

    @property
    def count(self):
        return bool(self.line) + len(self.jobs)



# Both colors are anchored to the row. Only the fill mask moves.
TRACK=(.135,.080,.157)
PLUM=(.365,.195,.540)
GOLD=(.975,.810,.472)
TEXT_GOLD=(1.,.90,.65)
TEXT_VIOLET=(.84,.68,.99)
TEXT_KEY=(.058,.022,.09)

COUNT=re.compile(r"([0-9,]+)\s*/\s*([0-9,]+)")

def fraction(line):
    match=COUNT.search(line)
    if not match:
        return 0.
    done,total=(int(v.replace(',','')) for v in match.groups())
    return min(1.,done/total) if total else 0.

def gradient(a,b,stops):
    import cairo
    pat=cairo.LinearGradient(a,0.,b,0.)
    for at, rgb in stops:
        pat.add_color_stop_rgb(at,*rgb)
    return pat

def paint_row(cr, columns, row, cw, ch, line):
    import cairo
    if not line:
        return
    cr.save()
    try:
        w=columns*cw
        y=row*ch
        cr.rectangle(0,y,w,ch)
        cr.clip()
        cr.set_source_rgb(*TRACK)
        cr.paint()
        filled=max(0,round((w-2)*fraction(line)))
        if filled:
            cr.set_source(gradient(1,w-1,((0.,PLUM),(1.,GOLD))))
            cr.rectangle(1,y+1,filled,ch-2)
            cr.fill()
        cr.set_source_rgba(.82,.62,.87,.84)
        cr.set_dash([1.,3.])
        cr.set_line_width(1.)
        cr.rectangle(.5,y+.5,w-1,ch-1)
        cr.stroke()
        cr.select_font_face("DejaVu Sans Mono",0,0)
        cr.set_font_size(12.)

        cr.rectangle(1,y+1,w-2,ch-2)
        cr.clip()
        ext = cr.text_extents(line)
        # Center the visible glyph bounds without moving either color ramp.
        cr.move_to((w - ext.width) / 2.0 - ext.x_bearing,y+11.9)
        cr.text_path(line)
        # A fixed dark keyline keeps the light ink legible over yellow.
        cr.set_dash([])
        cr.set_line_width(1.7)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_source_rgb(*TEXT_KEY)
        cr.stroke_preserve()
        cr.set_source(gradient(1,w-1,((0.,TEXT_GOLD),(1.,TEXT_VIOLET))))
        cr.fill()
    finally:
        cr.restore()

SAFE_KEY=re.compile(r"[a-z0-9][a-z0-9-]{0,45}")
PHASES={"waiting","running","joining","done","failed"}
def valid_label(value,limit):
    return isinstance(value,str) and 0<len(value)<=limit and all(32<=ord(c)<127 for c in value)

def validate_job(obj):
    if not isinstance(obj,dict) or not valid_label(obj.get("title"),54) or obj.get("phase") not in PHASES:
        raise ValueError("bad job")
    workers=obj.get("workers")
    if not isinstance(workers,list) or not 1<=len(workers)<=6:
        raise ValueError("bad workers")
    out=[]
    for part in workers:
        label,progress=part["label"],part["percent"]
        if not valid_label(label,12) or (progress is not None and (type(progress) not in (float,int) or not math.isfinite(progress) or not 0<=progress<=100)):
            raise ValueError("bad segment")
        out.append((label,progress))
    return obj["title"],obj["phase"],tuple(out)

def read_jobs(limit):
    jobs=[]
    if not is_private(STATUS.parent):
        return ()
    now=time.time()
    try:
        paths=sorted(STATUS.parent.glob("progress-*.json"))
    except OSError:
        return ()
    for path in paths:
        try:
            with path.open("rb") as f:
                raw=f.read(2049)
            if len(raw)>2048:
                continue
            obj=json.loads(raw)
            expiry=obj["expires"]
            if type(expiry) is int and now<expiry<now+130 and obj.get("phase")!="done":
                jobs.append(validate_job(obj))
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            pass
        if len(jobs)>=limit:
            break
    return tuple(jobs)

def paint_job(cr, columns, row, cw, ch, job):
    import cairo
    title,phase,workers=job
    w,y=columns*cw,row*ch
    cr.save()
    try:
        cr.rectangle(0,y,w,ch)
        cr.clip()
        cr.set_source_rgb(*TRACK)
        cr.paint()
        cr.select_font_face("DejaVu Sans Mono",0,0)
        cr.set_font_size(12.)
        status={"waiting":"  WAITING","joining":"  JOINING","done":"  DONE","failed":"  FAILED"}.get(phase,"")
        if len(workers)==1:
            label,pct=workers[0]
            literal=(" --%" if pct is None else f" {pct:5.1f}%")
            pieces=((0,w,title+"  |  "+label+literal+status,pct),)
        else:
            head=min(260,max(170,int(w*.29)))
            title=title+status
            while len(title)>4 and cr.text_extents(title).width>head-12:
                title=title[:-4]+"..."
            pieces=[(0,head,title,None)]
            tail=w-head
            for i,(label,pct) in enumerate(workers):
                left=head+round(i*tail/len(workers))
                right=head+round((i+1)*tail/len(workers))
                literal=" --%" if pct is None else f" {pct:5.1f}%"
                while len(label)>1 and cr.text_extents(label+literal).width>right-left-8:
                    label=label[:-1]
                pieces.append((left,right,label+literal,pct))
        for left,right,label,pct in pieces:
            cr.save()
            cr.rectangle(left+1,y+1,max(0,right-left-2),ch-2)
            cr.clip()
            filled=round((right-left-2)*(pct or 0)/100)
            if filled:
                cr.set_source(gradient(left+1,right-1,((0,PLUM),(1,GOLD))))
                cr.rectangle(left+1,y+1,filled,ch-2)
                cr.fill()
            ext=cr.text_extents(label)
            cr.move_to((left+right-ext.width)/2-ext.x_bearing,y+11.9)
            cr.text_path(label)
            cr.set_dash([])
            cr.set_line_width(1.7)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.set_source_rgb(*TEXT_KEY)
            cr.stroke_preserve()
            cr.set_source(gradient(left+1,right-1,((0,TEXT_GOLD),(1,TEXT_VIOLET))))
            cr.fill()
            cr.restore()
        cr.set_source_rgba(.82,.62,.87,.84)
        cr.set_dash([1.,3.])
        cr.set_line_width(1.)
        cr.rectangle(.5,y+.5,w-1,ch-1)
        for left,*_ in pieces[1:]:
            cr.move_to(left+.5,y+2)
            cr.line_to(left+.5,y+ch-2)
        cr.stroke()
    finally:
        cr.restore()

class HistoryProgress(str):
    """A typed Workbench row; its text is the animation/accessibility fallback."""
    def __new__(cls,job):
        title,phase,workers=job
        plain=title+" | "+phase.upper()+" | "+" / ".join(f"{l} {p:g}%" if p is not None else l for l,p in workers)
        obj=super().__new__(cls,plain)
        obj.job=job
        return obj
