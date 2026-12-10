"""Chop's connected-timeline pixel-stage choreography, with no display or I/O.

All coordinates are in logical raster cells on a 408x53 stage. The dog x is its
center, the floor is y=46, a free ball's position is its center. A carried ball
belongs to the dog's mouth socket rather than being a second free sprite.
"""
from collections import deque
from dataclasses import dataclass, replace
from itertools import product
import math
import random
from typing import Callable, Optional

WIDTH, HEIGHT, FLOOR = 408, 53, 46
LEFT, RIGHT = 15., 393.
BED, COUCH, HOME = 50., 122., 43.
DISPLAY_LEFT = 332
INITIAL_PROPS = {"bowl": 235., "lamp": 303., "plant": 382.}
PROP_BOUNDS = {"bowl": (217., 258.), "lamp": (286., 318.), "plant": (372., 392.)}
BOWL_WATER, GROUND_BALL, MOUTH_Y, NOSE = 39., 44., 32., 14.
NAP_SECONDS = 310.
MAX_SPEED = {"walk": 32., "trot": 46., "dash": 73., "carry": 27., "nudge": 13.}
STRIDE = {"walk":18., "trot":20., "dash":24., "carry":18.}
POSES = frozenset("stand walk trot dash sit sniff sip nudge switch curl stretch startled toss carry playbow shake look scratch yawn shiver".split())
APPROACHES = ("direct", "nose-led", "warm-up", "detour", "cautious", "pounce")
ACTIVITIES = ("window-watch", "couch-settle", "bed-turn", "edge-scan",
              "bowl-drink", "bowl-drag", "bowl-paw", "lamp-switch", "lamp-move",
              "plant-scent", "plant-move", "plant-flies",
              "ball-fetch", "ball-leave", "ball-splash", "ball-rebound",
              "duck-squeak", "radio-tune", "shade-pull", "cushion-toss",
              "paper-catch", "rug-straighten", "treat-jar", "mote-chase", "mirror-double-take")
EXITS = ("home", "shake-off", "back-away", "zoomies", "window-check", "lounge")
ROUTES = tuple(product(APPROACHES, ACTIVITIES, EXITS))
# Old wide ASCII graph, audited from shop-pet.py:
# patrol + nap + (sniff or look stop) x (dry fetch, dry leave or wet fetch).
OLD_SEMANTIC_ROUTES = 8
SEMANTIC_ROUTE_COUNT = len(ROUTES)
DEMO_ROUTES = {
    "splash": ("direct", "ball-splash", "shake-off"),
    "patrol": ("direct", "edge-scan", "window-check"),
    "furniture": (("direct", "bowl-drag", "lounge"),
                  ("warm-up", "lamp-move", "home"),
                  ("nose-led", "plant-move", "window-check"),
                  ("direct", "lamp-switch", "home")),
    "nap": "nap",
    "room": tuple(("direct", action, "home") for action in ACTIVITIES[-9:]),
    "play": (("pounce", "ball-fetch", "lounge"),
             ("nose-led", "ball-leave", "home"),
             ("warm-up", "ball-rebound", "home")),
}

# First-frame entry points in the existing animation graph. These are ordinary
# ambient beats before prop toggles/moves or any airborne-object sequence.
AMBIENT_ENTRY_BEATS = (
    ("window-watch", "window: gazing"),
    ("couch-settle", "couch: resting awake"),
    ("bed-turn", "bed: stretching"),
    ("edge-scan", "edge: scanning"),
    ("bowl-drink", "bowl: drinking"),
    ("lamp-switch", "lamp: looking up"),
    ("plant-scent", "plant: scent"),
    ("plant-flies", "plant: tracking flies"),
    ("duck-squeak", "duck: inspecting"),
    ("radio-tune", "radio: checking shelf"),
    ("treat-jar", "treat: smell"),
    ("mote-chase", "mote: spotted"),
    ("mirror-double-take", "mirror: leaning in"),
)

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def smooth(u):
    u = clamp(u, 0., 1.)
    return u*u*(3.-2.*u)

def lerp(a, b, u):
    return a + (b-a)*u

def sign(x):
    return -1 if x < 0 else 1

# One-way startup edges graft onto an already selected valid ambient beat.
ARRIVAL_DROP = 2.13
ARRIVAL_TOUCH = 3.15
ARRIVAL_END = 3.77
ARRIVAL_EDGES = ("offstage", "drop", "land")


@dataclass(frozen=True)
class Frame:
    x: float
    facing: int
    pose: str
    phase: float
    props: dict
    lamp_on: bool
    ball: Optional[tuple]
    splash: Optional[float]
    detail: str = ""
    mouth_ball: bool = False
    radio_on: bool = False
    curtain_open: bool = True
    arrival: str = ""
    fall_progress: float = 1.
    squash: float = 0.

@dataclass(frozen=True)
class Beat:
    duration: float
    x0: float
    x1: float
    facing: int
    pose: str
    props: dict
    moving: Optional[tuple]
    lamp_on: bool
    lamp_set: Optional[bool]
    ball: Optional[tuple]
    ball_motion: Optional[Callable]
    detail: str
    carry: bool
    splash_for: float
    splash_offset: float
    radio_on: bool
    radio_set: Optional[bool]
    curtain_open: bool
    curtain_set: Optional[bool]

    def frame(self, elapsed, age):
        u = clamp(elapsed/self.duration, 0., 1.)
        x = lerp(self.x0, self.x1, smooth(u))
        if self.pose in STRIDE:
            phase = (self.facing*x/STRIDE[self.pose]) % 1.
        elif self.pose == "curl":
            phase = (elapsed/3.8) % 1.
        else:
            phase = (elapsed*(2.4 if self.pose in ("sip","shake","scratch") else 1./self.duration)) % 1.
        props = dict(self.props)
        if self.moving:
            prop, goal = self.moving
            props[prop] = lerp(props[prop], goal, smooth(u))
        lamp = self.lamp_on if self.lamp_set is None or u < .54 else self.lamp_set
        ball = self.ball_motion(elapsed) if self.ball_motion else self.ball
        return Frame(x,self.facing,self.pose,phase,props,lamp,
                     None if self.carry else ball,
                     self.splash_offset+elapsed if elapsed < self.splash_for else None,
                     self.detail,self.carry,
                     self.radio_on if self.radio_set is None or u<.6 else self.radio_set,
                     self.curtain_open if self.curtain_set is None or u<.6 else self.curtain_set)

class RouteBuilder:
    """Plan one connected route, copying durable state into each beat."""
    def __init__(self, x, facing, props, lamp_on, ball, mouth=False):
        self.x, self.facing, self.props = x, facing, dict(props)
        self.lamp_on, self.ball, self.mouth = lamp_on, ball, mouth
        self.radio_on, self.curtain_open = False, True
        self.beats = []

    def beat(self, pose, duration, *, to=None, facing=None, moving=None,
             lamp=None, motion=None, hold_ball=None, splash=0., splash_offset=0.,
             radio=None, curtain=None, detail=""):
        assert pose in POSES
        to = self.x if to is None else clamp(float(to), LEFT, RIGHT)
        if facing is None:
            facing = sign(to-self.x) if abs(to-self.x) > .001 else self.facing
        duration = max(.12, duration, 1.5*abs(to-self.x)/MAX_SPEED.get(pose,13.))
        assert hold_ball is not True or motion is None
        carry = self.mouth if hold_ball is None else hold_ball
        self.beats.append(Beat(duration,self.x,to,facing,pose,dict(self.props),
                               moving,self.lamp_on,lamp,self.ball,motion,detail,carry,splash,
                               splash_offset,self.radio_on,radio,self.curtain_open,curtain))
        self.x,self.facing,self.mouth = to,facing,carry
        if moving:
            self.props[moving[0]] = moving[1]
        if lamp is not None:
            self.lamp_on = lamp
        if radio is not None:
            self.radio_on = radio
        if curtain is not None:
            self.curtain_open = curtain
        if motion:
            self.ball = motion(duration)
        if carry:
            self.ball = None
        return self

    def move(self, dest, pose="walk", detail=""):
        return self.beat(pose,.28,to=dest,detail=detail)

    def hold(self, pose, duration, detail="", facing=None):
        return self.beat(pose,duration,detail=detail,facing=facing)

    def pick_up(self, facing=None):
        assert self.ball is not None
        start = self.ball
        facing = self.facing if facing is None else facing
        end = (self.x + facing*NOSE, MOUTH_Y)
        self.beat("sniff",.49,facing=facing,
                  motion=lambda t: (lerp(start[0],end[0],smooth(t/.49)),
                                    lerp(start[1],end[1],smooth(t/.49))),
                  detail="ball: lifting")
        self.beat("stand",.28,facing=facing,hold_ball=True,detail="ball: in mouth")

    def drop(self):
        start = (self.x + self.facing*NOSE, MOUTH_Y)
        end = (clamp(start[0]+self.facing*4, 4., WIDTH-4.), GROUND_BALL)
        self.beat("sniff",.43,hold_ball=False,
                  motion=lambda t: (lerp(start[0],end[0],clamp(t/.43,0.,1.)),
                                    lerp(start[1],end[1],clamp((t/.43)**2,0.,1.))),
                  detail="ball: setting down")

def aim(b, action, rng):
    if action.startswith("ball-"):
        bx = b.ball[0] if b.ball else 89.
        # Approach the side that keeps the whole dog in the stage.
        side = 1 if bx >= LEFT+NOSE else -1
        return clamp(bx-side*NOSE,LEFT,RIGHT), side
    if action.startswith("bowl-"):
        return b.props["bowl"]-NOSE, 1
    if action.startswith("lamp-"):
        return b.props["lamp"]-NOSE, 1
    if action.startswith("plant-"):
        return b.props["plant"]-NOSE, 1
    return {
        "window-watch": (26.,-1), "couch-settle": (COUCH,1),
        "bed-turn": (BED,1), "edge-scan": (RIGHT,1),
        "duck-squeak": (163.,1), "radio-tune": (DISPLAY_LEFT+4-NOSE,1), "shade-pull": (28.,-1),
        "cushion-toss": (128.,-1), "paper-catch": (183.,1), "rug-straighten": (83.,1),
        "treat-jar": (267.,1), "mote-chase": (270.,-1), "mirror-double-take": (249.,1),
    }[action]

def approach(b, mode, target, facing, rng):
    # Geometric differences accompany different pose sequences. All approach
    # types still work if the last route happened to end at this same target.
    initial = b.x
    d = sign(target-initial) if abs(target-initial)>1 else facing
    ahead = clamp(target-24*d, LEFT, RIGHT)
    mid = clamp(initial+(target-initial)*.49,LEFT,RIGHT)
    if mode == "direct":
        b.hold("stand",.44,"approach: direct",d).move(target)
    elif mode == "nose-led":
        b.move(mid).hold("sniff",.91,"approach: scent trail",d).hold("scratch",.56).move(target)
    elif mode == "warm-up":
        b.hold("stretch",1.12,"approach: warm-up",d).move(ahead,"trot").move(target)
    elif mode == "detour":
        side = -1 if initial>WIDTH/2 else 1
        detour = clamp(initial-side*28,LEFT,RIGHT)
        if abs(detour-initial)<12:
            detour=clamp(initial+side*36,LEFT,RIGHT)
        b.move(detour).hold("look",.8,"approach: detour",side).hold("sit",.48).move(target)
    elif mode == "cautious":
        retreat = clamp(ahead-12*d, LEFT, RIGHT)
        b.move(ahead).hold("look",.57,"approach: checking",d)
        b.beat("walk",.76,to=retreat,facing=d,detail="approach: back step")
        b.hold("stand",.4,facing=d).move(target)
    elif mode == "pounce":
        b.hold("playbow",.62,"approach: pounce",d).move(ahead,"dash")
        b.hold("shake",.53).move(target)
    b.hold("look",.26,"arrival",facing)

def relocate(b, prop, rng, pose, detail):
    old = b.props[prop]
    lo,hi = PROP_BOUNDS[prop]
    side = 1 if old < (lo+hi)/2 else -1
    goal = clamp(old + side*rng.uniform(8.,17.),lo,hi)
    if abs(goal-old)<5.:
        goal = hi-4 if abs(old-hi)>abs(old-lo) else lo+4
    delta=goal-old
    b.beat(pose,1.78, to=b.x+delta, facing=1, moving=(prop,goal),detail=detail)
    return goal

def arc(start, target, wet=False, bank=False):
    """An aimed surface landing with diminishing parabolic rebounds then roll."""
    sx,sy=start
    tx,ty=target
    dx=tx-sx
    duration=clamp(.92+abs(dx)*.012,1.05,3.15)
    def route(t):
        u=clamp(t/duration,0.,1.)
        if wet:
            return (lerp(sx,tx,u),lerp(sy,ty,u)-28.*u*(1.-u))
        if bank:
            # Reflect the lateral path at a boundary, independently of gravity.
            wall=403. if dx>=0 else 5.
            hit=.59
            xx=lerp(sx,wall,u/hit) if u<hit else lerp(wall,tx,1.-(1.-(u-hit)/(1.-hit))**1.65)
        else:
            xx=sx+dx*(1.-(1.-u)**1.42)
        if u<.53:
            v=u/.53
            yy=lerp(sy,GROUND_BALL,v)-52.*v*(1.-v)
        elif u<.75:
            v=(u-.53)/.22
            yy=GROUND_BALL-24.*v*(1.-v)
        elif u<.88:
            v=(u-.75)/.13
            yy=GROUND_BALL-12.*v*(1.-v)
        else:
            yy=GROUND_BALL
        return xx,yy
    return duration,route

def ball_game(b, kind, rng):
    original=b.ball[0]
    pickup_side=b.facing
    b.pick_up(pickup_side)
    bowl_x = b.props["bowl"]
    wet = kind=="ball-splash"
    if wet:
        destination=float(bowl_x)
    elif kind=="ball-rebound":
        destination=clamp(original+(70. if original<WIDTH/2 else -70.),78.,318.)
    else:
        distance=rng.uniform(33.,120.)
        direction=1 if original < 100 else -1 if original > 305 else rng.choice((-1,1))
        destination=clamp(original+direction*distance,55.,351.)
        if abs(destination-bowl_x)<14.:
            destination=bowl_x + 17.*sign(destination-bowl_x)
        if abs(destination-original)<23.:
            destination=original - direction*41.
    face=sign(destination-original)
    b.hold("playbow" if kind=="ball-rebound" else "stand",.45,"ball: aiming",face)
    mouth=(b.x+face*NOSE,MOUTH_Y)
    duration,path=arc(mouth,(destination,BOWL_WATER if wet else GROUND_BALL),
                      wet,kind=="ball-rebound")
    release=.34
    b.beat("toss",release,facing=face,motion=path,hold_ball=False,detail="ball: airborne")
    b.beat("look",duration-release,facing=face,motion=lambda t:path(release+t),
           detail="ball: tracking flight")
    chase_face=sign(destination-b.x)
    chase_x=clamp(destination-chase_face*NOSE,LEFT,RIGHT)
    if wet:
        b.beat("startled",.68,facing=chase_face,splash=.68,detail="ball: splash")
        b.beat("dash",.26,to=chase_x,facing=chase_face,splash=.67,splash_offset=.68,detail="ball: rescue run")
        b.hold("sniff",.43,"ball: looking into bowl",chase_face)
        b.pick_up(chase_face)
        b.hold("shiver",.54,"ball: dripping",chase_face)
    elif kind=="ball-leave":
        b.hold("sit",.8,"ball: waiting",chase_face).move(chase_x,"walk")
        b.hold("sniff",.78,"ball: left where it landed",chase_face)
        return
    else:
        b.hold("look",.46,"ball: bounced",chase_face)
        b.move(chase_x,"trot" if kind=="ball-rebound" else "walk")
        b.hold("sniff",.34,"ball: found",chase_face)
        b.pick_up(chase_face)
    b.move(73.,"carry","ball: bringing it home")
    b.hold("look",.35,"ball: choosing a spot",1)
    b.drop()

def interaction(b, action, rng):
    if action == "window-watch":
        b.hold("sit",.9,"window: gazing",-1).hold("look",1.15,"window: following a glint",-1)
        b.hold("yawn",.64,"window: quiet",-1)
    elif action == "couch-settle":
        b.hold("playbow",.52,"couch: testing cushion").move(COUCH+5)
        b.hold("curl",4.1,"couch: resting awake").hold("look",.49,"couch: up again")
    elif action == "bed-turn":
        b.hold("sniff",.6,"bed: checking").move(BED+8)
        b.hold("look",.40,"bed: turning",-1).move(BED)
        b.hold("stretch",1.04,"bed: stretching").hold("sit",.53,"bed: sitting")
    elif action == "edge-scan":
        b.hold("stand",.45,"edge: stopping",1).hold("look",1.07,"edge: scanning",-1)
        b.hold("sit",.63,"edge: keeping watch",-1)
    elif action == "bowl-drink":
        b.hold("sniff",.38,"bowl: checking").hold("sip",2.7,"bowl: drinking")
        b.hold("shiver",.68,"bowl: wet whiskers")
    elif action == "bowl-drag":
        b.hold("sip",.64,"bowl: drinking")
        relocate(b,"bowl",rng,"nudge","bowl: sliding")
        b.hold("look",.67,"bowl: water settling").hold("sip",1.15,"bowl: drinking")
    elif action == "bowl-paw":
        b.hold("sit",.55,"bowl: looking in")
        b.beat("switch",.61,splash=.61,detail="bowl: paw splash")
        b.hold("startled",.60,"bowl: wet paw").hold("shake",.66,"bowl: drying paw")
    elif action == "lamp-switch":
        b.hold("look",.60,"lamp: looking up")
        b.beat("switch",1.14,lamp=not b.lamp_on,detail="lamp: switching")
        b.hold("sit",1.0,"lamp: watching shade")
    elif action == "lamp-move":
        b.hold("sniff",.64,"lamp: inspecting base")
        relocate(b,"lamp",rng,"nudge","lamp: moving")
        b.hold("look",.8,"lamp: settled")
    elif action == "plant-scent":
        b.hold("sniff",1.5,"plant: scent")
        b.hold("stretch",.9,"plant: reaching").hold("sniff",.88,"plant: scent")
    elif action == "plant-move":
        b.hold("look",.55,"plant: checking pot")
        relocate(b,"plant",rng,"nudge","plant: moving")
        b.hold("sniff",1.63,"plant: scent")
    elif action == "plant-flies":
        b.hold("look",.84,"plant: tracking flies").hold("playbow",.64,"plant: following a fly")
        b.hold("startled",.66,"plant: fly dodged").hold("scratch",.96,"plant: itchy nose")
    elif action == "duck-squeak":
        b.hold("sniff",.68,"duck: inspecting")
        b.hold("playbow",.50,"duck: paw raised")
        b.hold("nudge",.78,"duck: squeak").hold("startled",.75,"duck: it squeaked")
        b.hold("look",.68,"duck: listening")
    elif action == "radio-tune":
        b.hold("look",.76,"radio: checking shelf")
        b.beat("switch",1.45,radio=not b.radio_on,detail="radio: tuning")
        b.hold("sit",2.05,"radio: listening")
        b.hold("look",.56,"radio: ear tilt")
    elif action == "shade-pull":
        b.hold("stretch",.65,"shade: reaching",-1)
        b.beat("switch",1.58,facing=-1,curtain=not b.curtain_open,detail="shade: pulling")
        b.hold("look",1.33,"shade: watching",-1)
    elif action == "cushion-toss":
        b.hold("sniff",.58,"cushion: inspecting",-1)
        b.hold("toss",1.12,"cushion: tossing",-1)
        b.hold("startled",.42,"cushion: dodge",1)
        b.move(COUCH+3,"walk").hold("curl",2.78,"cushion: settling")
    elif action == "paper-catch":
        b.hold("nudge",1.24,"paper: flutter",1)
        b.move(208.,"trot","paper: flutter")
        b.hold("playbow",.46,"paper: ready")
        b.hold("stand",.77,"paper: caught").hold("shake",.61,"paper: shook loose")
    elif action == "rug-straighten":
        b.hold("sniff",.69,"rug: curled corner")
        b.beat("nudge",1.47,to=75.,facing=1,detail="rug: tugging")
        b.hold("stretch",.91,"rug: settling").hold("sit",.63,"rug: satisfied")
    elif action == "treat-jar":
        b.hold("sniff",.91,"treat: smell")
        b.hold("switch",1.24,"treat: tipping")
        b.hold("sip",1.04,"treat: munching")
        b.hold("sit",.73,"treat: satisfied")
    elif action == "mote-chase":
        b.hold("look",.77,"mote: spotted",-1)
        b.hold("playbow",.57,"mote: stalking",-1)
        b.move(206.,"dash","mote: pursuit")
        b.hold("startled",.49,"mote: escaped",-1).hold("look",.60,"mote: escaped",-1)
    elif action == "mirror-double-take":
        b.hold("sniff",.35,"mirror: leaning in",1)
        b.hold("look",.74,"mirror: leaning in",1)
        b.beat("startled",.76,to=241.,facing=1,detail="mirror: double-take")
        b.hold("look",.54,"mirror: checking reflection",1)
        b.move(249.,"walk","mirror: approaching again")
        b.hold("playbow",.82,"mirror: greeting reflection",1)
        b.hold("shake",.54,"mirror: lost interest",-1)
    elif action.startswith("ball-"):
        ball_game(b,action,rng)

def leave(b, mode, rng):
    side=-1 if b.x>=WIDTH/2 else 1
    if mode=="home":
        b.move(HOME).hold("sit",.9,"exit: home")
    elif mode=="shake-off":
        b.hold("shake",.85,"exit: shake off").move(COUCH,"trot")
        b.hold("look",.68,"exit: look back")
    elif mode=="back-away":
        b.beat("walk",1.,to=b.x+side*20,facing=-side,detail="exit: back away")
        b.hold("look",.69,"exit: double take",-side).move(69.,"walk").hold("stand",.55)
    elif mode=="zoomies":
        b.hold("playbow",.6,"exit: ready to run",side)
        b.move(LEFT if side<0 else RIGHT,"dash","exit: zoomies")
        b.hold("look",.55,"exit: around the bend",-side).move(HOME).hold("sit",.56)
    elif mode=="window-check":
        b.hold("look",.42,"exit: noticed the window",-1)
        b.move(26.).hold("sit",.68,"exit: at the window",-1)
        b.hold("look",1.11,"exit: stargazing",-1)
    elif mode=="lounge":
        b.hold("scratch",.8,"exit: scratch").move(COUCH)
        b.hold("yawn",1.09,"exit: yawn").hold("curl",2.8,"exit: lounge awake")

def build_route(b, route, rng):
    a, act, e = route
    target,facing=aim(b,act,rng)
    approach(b,a,target,facing,rng)
    interaction(b,act,rng)
    leave(b,e,rng)
    # A quiet gap between stories. No whole-room reset.
    b.hold("sit",rng.uniform(2.3,6.),"interlude: quiet")

def build_nap(b):
    b.move(BED,detail="nap: heading to bed")
    b.hold("yawn",1.44,"nap: yawn").hold("stretch",.78,"nap: settling")
    b.hold("curl",NAP_SECONDS,"nap: sleeping")
    b.hold("look",1.37,"nap: stirring").hold("stretch",1.26,"nap: waking")
    b.move(HOME,detail="nap: up again")

class Scene:
    """Stateful choreography driven by monotonically nondecreasing elapsed seconds.

    Scene(seed=42, demo='splash'|'patrol'|'furniture'|'nap'|'play'|'room') forces only
    the opening route(s); a valid (approach, activity, exit) tuple does the
    same for any path. The same seed and age produce the same result even if
    an intermediate frame is skipped. No underlying time dilation.

    With random_start=True, the live stage enters once, partway into a safe
    ambient beat or patrol stride. Its remaining beats keep their own room
    state and timing. Explicit demos still start at their scripted beginning.
    """
    def __init__(self, seed=None, demo=None, *, random_start=False, startup_arrival=False):
        self.rng=random.Random(seed)
        self._queue=deque()
        self._builder=RouteBuilder(HOME,1,INITIAL_PROPS,True,(89.,GROUND_BALL))
        self._start=0.
        self._age=-1.
        self._next_nap=self.rng.uniform(175.,245.)
        self._last_splash=-1000.
        self._last_activity=""
        self.current_route=None
        self.routes_started=0
        self._forced=deque()
        if isinstance(demo,str):
            demo=DEMO_ROUTES[demo]
        if demo=="nap":
            self._forced.append(demo)
        elif isinstance(demo,tuple):
            if demo in ROUTES:
                self._forced.append(demo)
            elif all(x in ROUTES for x in demo):
                self._forced.extend(demo)
            else:
                raise ValueError("unknown route")
        self._arrival = startup_arrival and demo is None
        self._arrival_goal = None
        if (random_start or self._arrival) and demo is None:
            self._enter_live_route()
        if self._arrival:
            self._arrival_goal = self._queue[0].frame(-self._start, 0.)

    def skip_arrival(self):
        """Skip the startup-only prologue when an actual shutdown interrupts it."""
        if self._arrival_goal is not None and self._age < 0:
            self._arrival = False

    def _arrival_frame(self, age):
        goal = self._arrival_goal
        if age < ARRIVAL_DROP:
            return replace(goal, arrival="offstage", fall_progress=0.)
        if age < ARRIVAL_TOUCH:
            t=(age-ARRIVAL_DROP)/(ARRIVAL_TOUCH-ARRIVAL_DROP)
            return replace(goal, arrival="drop", fall_progress=t**1.7,
                           squash=-.07*math.sin(math.pi*t))
        t=(age-ARRIVAL_TOUCH)/(ARRIVAL_END-ARRIVAL_TOUCH)
        # A quick squash, small rebound, then the exact ambient pose.
        squash=.27*(1-t)**2*math.cos(2*math.pi*t)
        return replace(goal, arrival="land", squash=squash)

    def _enter_live_route(self):
        activity, detail = self.rng.choice(AMBIENT_ENTRY_BEATS)
        # About a quarter of starts find Chop already walking across the
        # stage. Use longer approaches so this reads as motion, not a twitch.
        start_in_stride = self.rng.random() < .25
        if start_in_stride:
            activity = self.rng.choice(("edge-scan", "bowl-drink", "lamp-switch",
                                        "plant-scent", "radio-tune"))
        self._forced.append((self.rng.choice(APPROACHES), activity,
                             self.rng.choice(EXITS)))
        self._new_route()

        # Retain the selected beat and its full suffix, not just its pose.
        # Every Beat already snapshots position, facing and all room state.
        # The negative origin makes at(0) sample inside the real beat without
        # advancing the Scene clock or inventing a second first-frame state.
        if start_in_stride:
            approach_beats = []
            for beat in self._queue:
                if beat.detail == "arrival":
                    break
                if beat.pose in STRIDE and abs(beat.x1-beat.x0) >= 20.:
                    approach_beats.append(beat)
            entry = self.rng.choice(approach_beats)
        else:
            entry = next(beat for beat in self._queue if beat.detail == detail)
        while self._queue[0] is not entry:
            self._queue.popleft()
        self._start = -entry.duration*self.rng.uniform(.12,.62)

    def _new_route(self):
        b=self._builder
        b.beats=[]
        if self._forced:
            route=self._forced.popleft()
        elif self._start >= self._next_nap:
            route="nap"
        else:
            # Regular runs mix errands and ball games. A spill is deliberately
            # rare, further protected by a real-time cooldown.
            if (self._last_activity != "ball-splash" and self._start-self._last_splash > 330
                    and self.rng.random() < .053):
                act="ball-splash"
            else:
                pool=[a for a in ACTIVITIES if a not in ("ball-splash",self._last_activity)]
                act=self.rng.choice(pool)
            route=(self.rng.choice(APPROACHES),act,self.rng.choice(EXITS))
        self.current_route=route
        self.routes_started+=1
        if route=="nap":
            build_nap(b)
            self._next_nap=self._start+sum(q.duration for q in b.beats)+self.rng.uniform(175.,245.)
        else:
            self._last_activity=route[1]
            if route[1]=="ball-splash":
                self._last_splash=self._start
            build_route(b,route,self.rng)
        self._queue.extend(b.beats)

    def at(self, age):
        age=float(age)
        if not math.isfinite(age) or age < 0:
            raise ValueError("age must be finite and nonnegative")
        if self._arrival:
            if age < ARRIVAL_END:
                if self._age >= 0:
                    raise ValueError("cannot rewind into the opening")
                return self._arrival_frame(age)
            age -= ARRIVAL_END
        if not math.isfinite(age) or age<0 or age<self._age:
            raise ValueError("age must be finite, nonnegative, and monotonic")
        self._age=age
        if not self._queue:
            self._new_route()
        while age >= self._start+self._queue[0].duration:
            self._start+=self._queue.popleft().duration
            if not self._queue:
                self._new_route()
        return self._queue[0].frame(age-self._start,age)
