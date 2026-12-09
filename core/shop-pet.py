"""Small ASCII dog with original pose frames, no separate tmux pane."""
import math

RIGHT = (
    ("         __", "  .     /o )_", "   \\___/  .__)", "   /     /", "  /_/\\_\\_\\"),
    ("         __", "   .    /o )_", "  /\\___/  .__)", "    \\     /", "    /_\\_/_/"),
    ("         __", "  ,     /o )_", "   \\___/  .__)", "   /     /", "  _\\_ /_/"),
)
SIT = (
    ("     /\\___/\\", "    ( >   < )", "    (  .w.  )", "  ~ /|     |\\", "   (_|_____|_)"),
    ("     /\\___/\\", "    ( o   o )", "    (  .w.  )", "  ~ /|     |\\", "   (_|_____|_)"),
    ("     /\\___/\\", "    (  o  o )", "    (  .w.  )", " ~  /|     |\\", "   (_|_____|_)"),
    ("     /\\___/\\", "    ( -   - )", "    (  .w.  )", "    /|     |\\ ~", "   (_|_____|_)"),
)
MIRROR = str.maketrans("/\\()<>", "\\/)(><")
FLOOR = 5

def pose(age, cols):
    """Return column and current ASCII frame. Sit, walk out, look up, walk home."""
    span = max(0, min(cols - 19, round(cols*.53)))
    travel = max(4, span / 8)
    cycle = 15 + travel * 2 + 5
    pos = age % cycle
    if pos < 15:
        k = 3 if pos % 4.2 < .18 and pos > 1 else (0 if 5 < pos < 6.4 else 1)
        return 2, SIT[k]
    pos -= 15
    if pos < travel:
        return 2 + round(span*pos/travel), RIGHT[int(pos*6)%3]
    pos -= travel
    if pos < 5:
        return 2 + span, SIT[2 if pos < 3.2 else 3]
    pos -= 5
    right = RIGHT[int(pos*6)%3]
    width = max(map(len, right))
    return 2 + round(span*(1-pos/travel)), tuple(s.ljust(width)[::-1].translate(MIRROR) for s in right)

# Each lap is deterministic once its seed is chosen: no per-frame randomness.
import random
from functools import lru_cache
LAP = 46.0
SEED = random.randrange(1 << 30)
SNIFF = ("   ,", "    \\___", "    /   \\__/o", "     /   / ._)", "    /_\\_/\\_\\")
TOSS = ("          __", "         / o)^", "   .____/   /", "    \\     /", "    /_\\__/_\\")
STARTLED = ("     /\\___/\\  !", "    ( O   O )", "    (   o   )", "  ^ /|     |\\", "   (_|_____|_)")
STRETCH = ("  .             __", "   \\__         /o )_", "    / \\_______/  .__)", "   /_/       /", "            /_\\_")
BOWLS = ("( ~~~ )","( -~- )","( ~-~ )")
SPLASH = (
    ("    .   .", "  .  \\|/  .", "    ( * )"),
    (" .    .    .", "    \\   /", "  ( -~- )"),
    ("      .      ", "  .     .", "  ( ~-~ )"),
)
BALL = ("(o)", "(@)", "(*)", "(@)")

def mirror(art):
    width = max(map(len, art))
    return tuple(s.ljust(width)[::-1].translate(MIRROR) for s in art)

@lru_cache(maxsize=32)
def intentions(lap, cols, bowl_at=None):
    rng = random.Random(SEED ^ (lap * 0x9e3779b1))
    bowl = bowl_at if bowl_at is not None else min(cols-13, round(cols*.63))
    # One rare splash in each block of eight; early laps are dry.
    special = (2 if lap < 8 else 1 + random.Random(SEED + lap//8).randrange(7))
    wet = lap % 8 == special
    landing = bowl+3 if wet else round(bowl*rng.uniform(.54,.91))
    return wet, landing, wet or rng.random() < .67, rng.uniform(3.5,5.7), rng.uniform(.7,1.4)

def flight(t, start, end, wet, dur):
    """A short ballistic arc, smaller rebounds and a decelerating roll."""
    u = max(0., min(1., t/dur))
    if wet:
        # Enters the water on the first downward crossing of its surface.
        row = 2 - round(2.3*4*u*(1-u)) + round(u*u)
        return round(start+(end-start)*u), max(0,min(3,row))
    move = 1-(1-u)**1.65
    if u < .47:
        v=u/.47
        row = 2 + 2*v - 3.6*4*v*(1-v)
    elif u < .72:
        v=(u-.47)/.25
        row=4-2.4*4*v*(1-v)
    elif u < .88:
        v=(u-.72)/.16
        row=4-1.25*4*v*(1-v)
    else:
        row=4
    return round(start+(end-start)*move), max(0,round(row))

def play(age, cols, bowl_at=None, prev_bowl=None):
    lap, t = int(age//LAP), age%LAP
    wet, target, fetch, idle, inspect = intentions(lap,cols,bowl_at)
    if lap:
        prev_wet, prev_goal, prev_fetch, *_ = intentions(lap-1,cols,bowl_at if prev_bowl is None else prev_bowl)
        start_ball = 16 if prev_fetch else prev_goal
    else:
        start_ball = min(47,round(cols*.34))
    launch_x = max(2,start_ball-13)
    facing = 1 if target >= start_ball else -1
    def walk(x, age, flip=False, fast=False):
        art=RIGHT[int(age*(13 if fast else 7))%len(RIGHT)]
        return round(x), mirror(art) if flip else art
    def between(a,b,u):
        u=max(0,min(1,u))
        return a+(b-a)*(u*u*(3-2*u))
    half = max(2,round(launch_x*.56))
    leg1 = max(.3,(half-2)/10)
    leg2 = max(.3,(launch_x-half)/10)
    arrive = idle+leg1+inspect+leg2
    release = arrive+1.1
    duration = (1.35 if wet else .98+abs(target-start_ball)*.023)
    land = release+duration
    # If tossing back toward home, flip in the little wind-up, and step to the other side.
    throw_x = launch_x if facing==1 else min(cols-17,start_ball+2)
    fetch_x = max(2,target-13)
    chase_start = land + (.62 if wet else .48+inspect*.3)
    chase_end = chase_start+max(.45, abs(throw_x-fetch_x)/(23 if wet else 8))
    carry_start = chase_end+(.6 if wet else 1.2)
    home = carry_start+max(.55,(fetch_x-2)/9)
    splash = t-land if wet and land <= t < land+2 else None
    ball=(start_ball,4,0)
    if t < idle:
        x, art = 2, (STRETCH if 1.9<t<2.65 else SIT[int(t*.9)%len(SIT)])
    elif t < idle+leg1:
        x, art = walk(between(2,half,(t-idle)/leg1),t)
    elif t < idle+leg1+inspect:
        x, art = half, (SIT[2] if lap%2 else SNIFF)
    elif t < arrive:
        x, art = walk(between(half,launch_x,(t-(idle+leg1+inspect))/leg2),t)
    elif t < release:
        x, art = round(between(launch_x,throw_x,(t-arrive)/1.1)), SNIFF if t<arrive+.5 else TOSS
        if facing<0: art=mirror(art)
        if t>arrive+.50:
            ball = (start_ball, 2 if t>arrive+.82 else 3, 1)
    elif t < land:
        x, art = throw_x, TOSS if t<release+.24 else SIT[2]
        if facing<0: art=mirror(art)
        bx, by = flight(t-release,start_ball,target,wet,duration)
        ball = bx, by, int((t-release)*13)%4
    else:
        ball = (target,3 if wet else 4,0)
        if t < chase_start:
            x,art=throw_x,STARTLED if wet else SIT[2]
        elif t < chase_end:
            x,art=walk(between(throw_x,fetch_x,(t-chase_start)/(chase_end-chase_start)),t,
                       fetch_x<throw_x,wet)
        elif t < carry_start:
            x,art=fetch_x,SNIFF
        elif t < home:
            x,art=walk(between(fetch_x,2,(t-carry_start)/(home-carry_start)),t,True)
            if fetch:
                # Ball follows the mouth on the return trip.
                ball=(max(1,x-1),2,0)
        else:
            x,art=2,SIT[3 if (t-home)%5<.28 else 1]
            if fetch:
                if t < home+.62:
                    ball = (4+round(12*(t-home)/.62),2+round(2*(t-home)/.62),int(t*11)%4)
                else:
                    ball=(16,4,0)
    return x,art,ball,splash



PATROL = 51.0
PAIR = 2*LAP
NAP = 310.0
AWAKE = 2*(PATROL+PAIR)
PET_SWITCH = ("           __", "          /o )_/", "   ._____/  .__)", "    \\    /", "    /_\\_/_")
CURL = ("", "", "    _.--.__", "  .'  - -  'o_", " (_/__________)")
NUDGE = ("        __", "       /o |", "   \\__/   '--)", "   /    /", "  /_\\__/_\\")
PUSH = ("         __", "       _/o )_", "  .___/    /_)>", "   /      /", "  /_/\\___/_/")

def sleep_clock(age):
    """Freeze the play clock for a real five-minute nap after two patrols."""
    period=AWAKE+NAP+4
    run,local=divmod(age,period)
    nap=local-AWAKE if local>=AWAKE else None
    return int(run)*AWAKE+min(local,AWAKE-.00001),nap

def schedule(awake):
    block,t=int(awake//(PATROL+PAIR)), awake%(PATROL+PAIR)
    return block,t,block*PAIR+max(0,t-PATROL)

def ease(u):
    u=max(0,min(1,u))
    return u*u*(3-2*u)

def sweep(left,right,t,a,b):
    return round(left+(right-left)*ease((t-a)/(b-a)))

def furniture(block,t,cols):
    base=(min(cols-13,round(cols*.63)),cols-30,cols-10)
    # Two placements alternate without snapping at the end of a patrol.
    shift=(-5,4,-4)
    timings=((7.2,9.9),(16.6,19.4),(27,30.0))
    before,after = (base,tuple(x+d for x,d in zip(base,shift))) if block%2==0 else (
        tuple(x+d for x,d in zip(base,shift)),base)
    return tuple(sweep(x,y,t,a,b) for x,y,(a,b) in zip(before,after,timings))

def leg(t,a,b,lo,hi):
    x=sweep(a,b,t,lo,hi)
    art=RIGHT[int(t*8)%len(RIGHT)]
    return x,mirror(art) if b<a else art

def neighborhood(block,t,cols):
    bowl,lamp,plant=furniture(block,t,cols)
    old=furniture(block,0,cols)
    new=furniture(block,PATROL,cols)
    edge=cols-15
    if t<.8: return 2,SIT[1],"idle"
    if t<6.9: return (*leg(t,2,old[0]-13,.8,6.9),"walk")
    if t<7.2: return old[0]-13,SNIFF,"sip"
    if t<9.9: return bowl-13,NUDGE if int(t*4)%2 else SNIFF,"move bowl"
    if t<11.0: return new[0]-13,SNIFF,"sip"
    if t<15.4: return (*leg(t,new[0]-13,old[1]-12,11.0,15.4),"walk")
    if t<16.6: return old[1]-12,PET_SWITCH,"switch"
    if t<19.4: return lamp-12,PUSH if int(t*4)%2 else PET_SWITCH,"move lamp"
    if t<20.3: return new[1]-12,SIT[2],"inspect lamp"
    if t<24.3: return (*leg(t,new[1]-12,old[2]-13,20.3,24.3),"walk")
    if t<27: return old[2]-13,SNIFF if int(t*3)%2 else STRETCH,"sniff flower"
    if t<30: return plant-13,NUDGE if int(t*4)%2 else SNIFF,"move plant"
    if t<31: return new[2]-13,SNIFF,"sniff flower"
    if t<33.4: return (*leg(t,new[2]-13,edge,31,33.4),"walk")
    if t<35: return edge,SIT[2],"look back"
    if t<46: return (*leg(t,edge,19,35,46),"walk")
    if t<47: return 19,CURL,"bed check"
    if t<49.7: return (*leg(t,19,2,47,49.7),"walk")
    return 2,SIT[1],"idle"

def nap_pose(nap):
    if nap<2: return (*leg(nap,2,19,0,2),"walk")
    if nap>=NAP+2: return (*leg(nap,19,2,NAP+2,NAP+4),"walk")
    puff=("    z","     z","      Z","")[int(nap/1.35)%4]
    breathing=("  .'  - -  'o_" if int(nap/1.8)%2 else "  .'  - -   o_")
    return 19,(puff,"",CURL[2],breathing,CURL[4]),"nap"

def window(age):
    stars=(".","*","."," ")[int(age/2.4)%4]
    cloud=(" .--.","  .--.","   .-.")[int(age/8)%3]
    return ("+------------+", "| "+stars+"    |  (  |", ("|"+cloud).ljust(7)+"|  . |",
            "|------|-----|", "+============+")



def flies(age, plant, sniffing):
    # Give each fly a separate little air lane so all three read at a glance.
    for ix,(offset,speed) in enumerate(((-6,2.2),(-2,3.1),(3,2.7))):
        a=age*speed+ix*2.17
        x=plant+offset+round((2 if sniffing else 1)*math.sin(a))
        y=round((.5 if sniffing else 1)+.65*math.cos(a+ix))
        yield x,max(0,y),("," if int(age*7+ix)%2 else ".")



def scene(age, cols):
    """Draw props, then an opaque dog silhouette; only its outer margin is clear."""
    action=""
    lamp_on=True
    if cols < 62:
        x, art=pose(age,cols)
        ball,splash=None,None
    elif cols>=110:
        awake,nap=sleep_clock(age)
        block,t,game_age=schedule(awake)
        bowl,lamp,plant=furniture(block,t,cols)
        lamp_on=(block + (t>=16.1))%2 == 0
        old_bowl=furniture(block,0,cols)[0]
        if nap is not None:
            x,art,action=nap_pose(nap)
            _,_,ball,_=play(max(0,game_age-.00001),cols,bowl)
            splash=None
        elif t < PATROL:
            x,art,action=neighborhood(block,t,cols)
            _,_,ball,_=play(max(0,game_age-.00001),cols,old_bowl)
            splash=None
        else:
            previous=old_bowl if t<PATROL+LAP else bowl
            x,art,ball,splash=play(game_age,cols,bowl,previous)
    else:
        bowl=min(cols-13,round(cols*.63))
        x,art,ball,splash=play(age,cols)
    cells = {}

    def paint(col, top, rows, colors, solid=False):
        for dy, row in enumerate(rows):
            color=colors[dy%len(colors)]
            left=len(row)-len(row.lstrip())
            right=len(row.rstrip())
            for dx, char in enumerate(row):
                xx, yy = col+dx, top+dy
                if not (0 <= xx < cols-1 and 0 <= yy < FLOOR):
                    continue
                if char != " ":
                    cells[yy,xx]=(char,color)
                elif solid and left <= dx < right:
                    cells.pop((yy,xx),None)

    if cols>=110:
        paint(0,0,window(age),("1;34","1;36","36","1;34","1;34"))
    if cols >= 62:
        paint(18,2,("  .----------."," / .--------. \\","(_/__________\\_)"),("1;35","1;35","1;33"))
        water=BOWLS[int(age*5)%3] if action in ("sip","move bowl") else BOWLS[0]
        paint(bowl,3,(water," \\___/"),("1;36","36"))
        if splash is not None:
            for yy in range(3):
                for xx in range(bowl,bowl+7):
                    if yy+1 < 4: cells.pop((yy+1,xx),None)
            paint(bowl-2,1,SPLASH[min(2,int(splash*2))],("1;36","1;36","36"))
        if cols>=110:
            glint=(".","*","."," ")[int(age/1.25)%4] if lamp_on else " "
            lamp_inks=("1;33","1;33","1;33","35","35") if lamp_on else ("37","37","37","35","35")
            pull="  '-o-: " if action=="switch" and 15.7<=t<16.3 else "  '-o-'"
            paint(lamp,0,("  .---.   "+glint," /_____\\",pull,"    |","  __|__"),lamp_inks)
            leaf=(" \\|/","  |/"," \\| ")[int(age*(2.7 if action in ("sniff flower","move plant") else .85))%3]
            paint(plant,1,("  (@)",leaf," [ ]"," \\_/"),("1;35","1;32","33","33"))
            for fx,fy,glyph in flies(age,plant,action in ("sniff flower","move plant")):
                if (fy,fx) not in cells:
                    paint(fx,fy,(glyph,),("1;36",))
    if ball:
        bx,by,spin=ball
        paint(bx-1,by,(BALL[spin],),("1;35",))
    paint(x,0,art,("1;35","1;37","1;33","1;37","1;35"),solid=True)
    return cells



def draw(old, new, height):
    """Only update changed cells in the stage."""
    old, new = old or {}, new or {}
    csi = "\x1b["
    out = []
    for y, x in sorted(old.keys() | new.keys()):
        char, color = new.get((y,x), (" ","0"))
        if old.get((y,x)) != new.get((y,x)):
            out.append(f"{csi}{height-FLOOR+y+1};{x+1}H{csi}{color}m{char}")
    return "".join(out) + (csi + "0m" if out else "")
