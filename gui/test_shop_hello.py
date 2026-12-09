"""Regression coverage for the v1.0.5 startup cues and spotlight."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import cairo

from pixel_corner_motion import Scene, ARRIVAL_DROP, ARRIVAL_TOUCH, ARRIVAL_END
from shop_hello import Opening


class OpeningTests(unittest.TestCase):
    def test_cue_order_and_zero_contrast_at_sweep(self):
        opening = Opening(started=0)
        self.assertEqual(opening.frame(-1), opening.frame(0))
        self.assertEqual(opening.frame(0).stars, 0)
        self.assertEqual(opening.frame(1.66).stars, 1)
        self.assertEqual(opening.frame(1.66).dim, 0)
        self.assertGreater(opening.frame(2.10).dim, .90)
        self.assertGreater(opening.frame(2.62).dim, opening.frame(3.02).dim)
        self.assertFalse(opening.frame(ARRIVAL_END).show_panels)
        self.assertEqual(opening.frame(opening.sweep_at).room, 1)
        self.assertEqual(opening.frame(opening.sweep_at).dim, 0)
        self.assertTrue(opening.frame(opening.sweep_at).show_panels)
        self.assertEqual(opening.frame(100).wipe_age, 0)
        self.assertTrue(opening.done(100))

    def test_fall_lands_in_the_selected_ambient_pose(self):
        for seed in range(300):
            scene = Scene(seed=seed, startup_arrival=True)
            ref = Scene(seed=seed, random_start=True)
            goal = ref.at(0)
            frames = [scene.at(t) for t in (0, ARRIVAL_DROP, 2.65, ARRIVAL_TOUCH, ARRIVAL_END-1e-6)]
            self.assertEqual([f.arrival for f in frames], ["offstage","drop","drop","land","land"])
            self.assertTrue(all(f.x==goal.x and f.props==goal.props for f in frames))
            self.assertTrue(0 < frames[2].fall_progress < 1)
            self.assertEqual(frames[3].fall_progress, 1)
            self.assertAlmostEqual(frames[-1].squash, 0)
            self.assertEqual(scene.at(ARRIVAL_END), goal)
            self.assertEqual(scene.at(ARRIVAL_END+.125), ref.at(.125))

    def test_power_event_can_interrupt_arrival(self):
        scene = Scene(seed=13, startup_arrival=True)
        self.assertEqual(scene.at(2.6).arrival, "drop")
        scene.skip_arrival()
        self.assertFalse(scene.at(2.6).arrival)

    def test_spotlight_tracks_real_pixels_and_background_recovers(self):
        os.environ.setdefault("CHOP_CORE", str(Path(__file__).resolve().parents[1]/"core"))
        with patch.dict(os.environ, {"CHOP_OFFLINE": "1"}):
            from app import Shop
            shop = Shop(random_corner_start=True)
            shop.pixel_corner = Scene(seed=13,startup_arrival=True)
            test_scene = Scene(seed=13,startup_arrival=True)
            planes = shop.shutdown_planes()
            opening = Opening(started=0)
            def render(t):
                surface = cairo.ImageSurface(cairo.FORMAT_RGB24,960,540)
                shop.paint_opening(cairo.Context(surface),960,540,opening.frame(t),planes)
                surface.flush()
                def pixel(x,y):
                    i=int(y)*surface.get_stride()+int(x)*4
                    buf=surface.get_data()
                    return tuple(buf[i+j] for j in ((2,1,0) if sys.byteorder=="little" else (1,2,3)))
                return pixel
            self.assertEqual(render(0)(950,20),(56,35,60))
            distant=[]
            for t in (2.62,2.87,3.02):
                f=test_scene.at(t)
                x=round(f.x)*1.5
                floor=525.5
                y=floor-round((floor/1.5+9)*(1-f.fall_progress))*1.5-18
                pixel=render(t)
                far=sum(pixel(950,y))
                self.assertGreater(sum(pixel(x+44,y)),far)
                distant.append(far)
            self.assertEqual(distant, sorted(set(distant)))


if __name__ == "__main__":
    unittest.main()
