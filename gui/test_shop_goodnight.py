import os
from pathlib import Path
import unittest
from unittest.mock import patch
import cairo
import shop_goodnight as s


def at(pic,x,y):
    pic.flush()
    p=y*pic.get_stride()+x*4
    return tuple(pic.get_data()[p:p+4])


class Goodnight(unittest.TestCase):
    def test_normalized_direction_and_local_lags(self):
        self.assertEqual(s.phase(1920,0,1920,1072),0)
        self.assertEqual(s.phase(0,1072,1920,1072),1)
        self.assertGreater(s.ART_LAG,s.INK_LAG+s.INK_WINDOW)
        self.assertLess(s.WAVE+s.ART_LAG+s.ART_WINDOW,s.IRIS_BEGIN)

    def test_delay_and_hold(self):
        t=s.Timing(20)
        self.assertFalse(t.finished(1000))
        t.release(21)
        t.release(40)
        self.assertEqual(t.released,21)
        self.assertFalse(t.finished(27.35))
        self.assertTrue(t.finished(27.60))
        late=s.Timing(20)
        late.release(47.8)
        self.assertFalse(late.finished(27.60))
        self.assertTrue(late.finished(27.81))
        self.assertEqual(s.scene_opacity(s.FADE_BEGIN),1)
        self.assertAlmostEqual(s.scene_opacity((s.FADE_BEGIN+s.FADE_END)/2),.5)
        self.assertEqual(s.scene_opacity(s.FADE_END),0)
        self.assertLess(s.FADE_END+s.VIOLET_HOLD,28)

    def test_mask_and_iris_sample_real_cairo(self):
        w,h=240,134
        plane=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
        p=cairo.Context(plane); p.set_source_rgb(1,1,1); p.paint()
        image=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
        cr=cairo.Context(image)
        s.reveal(cr,plane,.90,.08,.11,w,h)
        self.assertEqual(at(image,w-2,2),(0,0,0,0))
        self.assertEqual(at(image,2,h-2),(255,255,255,255))
        s.spotlight(p,w,h,180,108,22.7)
        self.assertEqual(at(plane,180,108),(255,255,255,255))
        self.assertTrue(20<at(plane,5,5)[0]<60)

    def test_violet_final_frame_and_ambient_recovery(self):
        os.environ.setdefault("CHOP_CORE", str(Path(__file__).resolve().parents[1]/"core"))
        with patch.dict(os.environ,{"CHOP_OFFLINE":"1"}):
            from app import Shop
            from shop_theme import CANVAS_RGB
            shop=Shop()
            timing=s.Timing(0)
            timing.release(1)
            w,h=240,134
            art=cairo.ImageSurface(cairo.FORMAT_ARGB32,1920,1072)
            planes=(art,art,())
            def corner(cr,width,height,*,exit_age=None):
                cr.set_source_rgb(1,.8,.3); cr.rectangle(174,102,12,12); cr.fill()
                shop.pet_focus=(1440,864)
            shop.paint_corner=corner
            def render(t):
                pic=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
                done=shop.paint_goodnight(cairo.Context(pic),w,h,timing,planes,age=t)
                return pic,done
            base=cairo.ImageSurface(cairo.FORMAT_ARGB32,1,1)
            c=cairo.Context(base); c.set_source_rgb(*CANVAS_RGB); c.paint()
            violet=at(base,0,0)
            hold,_=render(23.35)
            mid,_=render(25.35)
            near,_=render(26.9)
            self.assertLess(sum(at(hold,5,5)),sum(at(mid,5,5)))
            self.assertLess(sum(at(mid,5,5)),sum(at(near,5,5)))
            self.assertGreater(sum(at(hold,180,108)),sum(at(mid,180,108)))
            just,_=render(27.35)
            final,done=render(27.60)
            self.assertTrue(done)
            self.assertEqual(bytes(final.get_data()),bytes(just.get_data()))
            self.assertEqual(bytes(final.get_data()),bytes(violet)*(w*h))

    def test_glyph_recording_keeps_transform_and_writes_only_ink_plane(self):
        pic=cairo.ImageSurface(cairo.FORMAT_ARGB32,240,134)
        raw=cairo.Context(pic)
        glyphs=[]
        p=s.Pen(raw,glyphs,1,2)
        p.translate(5,10)
        p.set_source_rgb(1,0,0)
        p.set_font_size(20)
        p.move_to(20,20)
        p.show_text("Chop")
        self.assertFalse(any(bytes(pic.get_data())))
        self.assertEqual(glyphs[0].matrix.transform_point(20,20),(25,30))
        s.draw_ink(cairo.Context(pic),glyphs,0,240,134)
        self.assertTrue(any(bytes(pic.get_data())))
        old=bytes(pic.get_data())
        clear=cairo.ImageSurface(cairo.FORMAT_ARGB32,240,134)
        s.draw_ink(cairo.Context(clear),glyphs,10.0,240,134)
        self.assertNotEqual(bytes(clear.get_data()),old)


if __name__ == "__main__":
    unittest.main()
