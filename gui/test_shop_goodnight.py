import unittest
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
        self.assertFalse(t.dark(1000))
        t.release(21)
        t.release(40)
        self.assertEqual(t.close_at(),s.MIN_RELEASE)
        self.assertAlmostEqual(t.close_at()-s.IRIS_HOLD,1.0)
        self.assertFalse(t.dark(24.34))
        self.assertTrue(t.dark(24.36))
        late=s.Timing(20)
        late.release(47)
        self.assertEqual(late.close_at(),27)

    def test_mask_and_iris_sample_real_cairo(self):
        w,h=240,134
        plane=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
        p=cairo.Context(plane); p.set_source_rgb(1,1,1); p.paint()
        image=cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
        cr=cairo.Context(image)
        s.reveal(cr,plane,.90,.08,.11,w,h)
        self.assertEqual(at(image,w-2,2),(0,0,0,0))
        self.assertEqual(at(image,2,h-2),(255,255,255,255))
        t=s.Timing(20)
        s.vignette(p,w,h,180,108,22.7,t)
        self.assertEqual(at(plane,180,108),(255,255,255,255))
        self.assertEqual(at(plane,5,5),(0,0,0,255))
        t.release(24)
        s.vignette(p,w,h,180,108,24.40,t)
        self.assertEqual(at(plane,180,108),(0,0,0,255))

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
