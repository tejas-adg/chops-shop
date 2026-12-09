"""Reproducible checks for the isolated stage model; no graphical I/O."""
from collections import defaultdict
from collections import defaultdict
import math
import random
import unittest

import pixel_corner_motion as m

def builder():
    return m.RouteBuilder(m.HOME,1,m.INITIAL_PROPS,True,(89.,m.GROUND_BALL))

class StageTest(unittest.TestCase):
    def test_semantic_route_catalog(self):
        traces={}
        for route in m.ROUTES:
            b=builder()
            m.build_route(b,route,random.Random(11))
            signature=tuple(q.pose for q in b.beats)
            self.assertNotIn(signature,traces,(route,traces.get(signature)))
            traces[signature]=route
        self.assertEqual(len(traces),900)
        self.assertGreaterEqual(len(traces),math.ceil(m.OLD_SEMANTIC_ROUTES*4*16/3))
        self.assertGreaterEqual(len(traces),450)

    def test_default_reaches_every_route(self):
        seen=set()
        # Advance across the chosen routes without choosing a render frame rate.
        for seed in range(200):
            s=m.Scene(seed=seed)
            t=0.
            last=None
            for _ in range(110):
                s.at(t)
                route=s.current_route
                if isinstance(route,tuple):
                    self.assertNotEqual(last,route[1])
                    last=route[1]
                    seen.add(route)
                t=s._start+sum(b.duration for b in s._queue)+.00001
            if len(seen)==len(m.ROUTES):
                break
        self.assertEqual(seen,set(m.ROUTES))

    def test_connected_and_bounded(self):
        for route in m.ROUTES:
            b=builder()
            m.build_route(b,route,random.Random(21))
            for i,q in enumerate(b.beats):
                for j in range(21):
                    frame=q.frame(q.duration*j/20,0.)
                    self.assertTrue(m.LEFT<=frame.x<=m.RIGHT)
                    self.assertTrue(0<=frame.phase<1)
                    self.assertIn(frame.pose,m.POSES)
                    self.assertIn(frame.facing,(-1,1))
                    if frame.ball is not None:
                        self.assertTrue(0<=frame.ball[0]<=m.WIDTH, (route,frame))
                        self.assertTrue(0<=frame.ball[1]<=m.FLOOR, (route,frame))
                    for k,(low,high) in m.PROP_BOUNDS.items():
                        self.assertTrue(low<=frame.props[k]<=high)
                    self.assertFalse(frame.mouth_ball and frame.ball)
                if i:
                    last=b.beats[i-1]
                    self.assertAlmostEqual(last.x1,q.x0)
                    self.assertEqual(last.frame(last.duration,0).props,q.frame(0,0).props)
                    self.assertEqual(last.frame(last.duration,0).lamp_on,q.frame(0,0).lamp_on)
                self.assertLessEqual(1.5*abs(q.x1-q.x0)/q.duration,m.MAX_SPEED.get(q.pose,13.)+.00001)

    def test_sleep_splash_and_ball_continuity(self):
        s=m.Scene(seed=42,demo="nap")
        starts=s.at(0.)
        age=0.
        while not s.at(age).detail=="nap: sleeping":
            age+=.05
        t=s._start
        self.assertEqual(s.at(t+309.999).pose,"curl")
        self.assertEqual(s.at(t+310.001).detail,"nap: stirring")
        self.assertEqual(s.at(t+311.2).lamp_on,starts.lamp_on)
        s=m.Scene(seed=42,demo="splash")
        sampled=[s.at(i/60.) for i in range(60*27)]
        wet=[f for f in sampled if f.splash is not None]
        self.assertTrue(wet)
        self.assertEqual(wet[0].pose,"startled")
        self.assertEqual(wet[0].ball,(wet[0].props["bowl"],m.BOWL_WATER))
        self.assertTrue(any(f.pose=="dash" and f.detail=="ball: rescue run" for f in sampled))
        self.assertTrue(any(f.mouth_ball and f.pose=="carry" for f in sampled))
        self.assertTrue(any(f.pose=="shiver" for f in sampled))
        s=m.Scene(seed=42,demo=("direct","ball-leave","home"))
        s.at(0.)
        throw_end = next(q.frame(q.duration,0).ball for q in s._queue if q.detail=="ball: tracking flight")
        self.assertEqual(s._builder.ball,throw_end)

    def test_room_has_new_actions_and_durable_effects(self):
        s=m.Scene(seed=42,demo="room")
        t=0.
        visited=set()
        switched=closed=False
        while t<380 and s.routes_started<=9:
            f=s.at(t)
            if s.routes_started>9: break
            visited.add(s.current_route[1])
            if f.detail=="radio: listening":
                switched=True
                self.assertTrue(f.radio_on)
            if f.detail=="shade: watching":
                closed=True
                self.assertFalse(f.curtain_open)
            if switched: self.assertTrue(f.radio_on)
            if closed: self.assertFalse(f.curtain_open)
            t=s._start+s._queue[0].duration+.00001
        self.assertEqual(visited,set(m.ACTIVITIES[-9:]))
        self.assertTrue(switched and closed)

    def test_random_start_enters_diverse_safe_points(self):
        activities, positions, poses, headings, detail_phases = set(), set(), set(), set(), defaultdict(set)
        ambient_details = {detail for _, detail in m.AMBIENT_ENTRY_BEATS}
        stride_count = 0
        for seed in range(256):
            with self.subTest(seed=seed):
                scene=m.Scene(seed=seed,random_start=True)
                f=scene.at(0.)
                self.assertEqual(scene.routes_started,1)
                activities.add(scene.current_route[1])
                positions.add(round(f.x))
                poses.add(f.pose)
                headings.add(f.facing)
                detail_phases[f.detail].add(f.phase)
                self.assertEqual(f.props,m.INITIAL_PROPS)
                self.assertEqual(f.ball,(89.,m.GROUND_BALL))
                self.assertTrue(f.lamp_on and f.curtain_open)
                self.assertFalse(f.radio_on or f.mouth_ball)
                self.assertIsNone(f.splash)
                if f.pose in m.STRIDE:
                    stride_count+=1
                    next_f=scene.at(.01)
                    self.assertNotEqual(f.x,next_f.x)
                else:
                    self.assertIn(f.detail,ambient_details)
                self.assertGreater(-scene._start,0.)
        self.assertEqual(activities,{activity for activity,_ in m.AMBIENT_ENTRY_BEATS})
        self.assertGreater(len(positions),25)
        self.assertGreaterEqual(len(poses),8)
        self.assertEqual(headings,{-1,1})
        self.assertGreater(len(detail_phases["window: gazing"]),2)
        self.assertTrue(40<=stride_count<=90,stride_count)

    def test_random_start_continues_without_a_room_reset(self):
        for seed in range(30):
            with self.subTest(seed=seed):
                s=m.Scene(seed=seed,random_start=True)
                s.at(0.)
                for _ in range(20):
                    end=s._start+s._queue[0].duration
                    near=s.at(end-1.e-8)
                    following=s.at(end+1.e-8)
                    self.assertAlmostEqual(near.x,following.x,places=5)
                    self.assertEqual(near.props,following.props)
                    self.assertEqual(near.lamp_on,following.lamp_on)
                    self.assertEqual(near.curtain_open,following.curtain_open)
                    self.assertEqual(near.radio_on,following.radio_on)
                t=m.Scene(seed=seed,random_start=True)
                self.assertEqual(s.at(400.),t.at(400.))

    def test_random_start_does_not_override_scripted_demos(self):
        for demo in m.DEMO_ROUTES:
            s=m.Scene(seed=9,demo=demo,random_start=True)
            ref=m.Scene(seed=9,demo=demo)
            self.assertEqual([s.at(t) for t in (0.,12.,320.)],
                             [ref.at(t) for t in (0.,12.,320.)])

    def test_sparse_time_and_live_defaults_deterministic(self):
        s,t=m.Scene(seed=9),m.Scene(seed=9)
        ref=None
        for i in range(421):
            ref=s.at(i/1.)
        self.assertEqual(t.at(420),ref)
        with self.assertRaises(ValueError):
            t.at(419)
        with self.assertRaises(ValueError):
            t.at(float("nan"))

if __name__=="__main__":
    unittest.main()
