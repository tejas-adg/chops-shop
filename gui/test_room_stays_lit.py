"""Regression checks for the v1.0.9 desktop handoff and bounded local state."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workbench_snapshot import Snapshot
from afterglow_audio import PCM_BYTES, SpectrumAnalysis, ZERO
from metar_core import format_station

try:
    import cairo
    import gi
    gi.require_version("Gtk", "4.0")
    os.environ.setdefault("CHOP_CORE", str(Path(__file__).resolve().parents[1] / "core"))
    import app
    from live_handoff import glyph_key
    from shop_hello import Opening
except ImportError:
    cairo = None


class ReleaseTest(unittest.TestCase):
    def test_snapshot_is_bounded_and_only_restored_after_boot(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"visible.json"
            rows=tuple((i, f"Sample row {i}", False, i) for i in range(60))
            current=Snapshot(56,p,"boot-a")
            current.save(rows)
            self.assertEqual(current.load(), ())
            self.assertEqual(Snapshot(56,p,"boot-b").load(), rows[-56:])
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            current.save(rows[:2])
            self.assertEqual(Snapshot(56,p,"boot-b").load(), rows[:2])

    def test_metar_display_id_and_hour_rollover(self):
        item={"obs":0,"cat":"VFR","speed":3,"direc":100,"vis":"10"}
        self.assertEqual(format_station("KSJC",item,3599)[:5],("SJC","VFR","100/03","10","59M"))
        self.assertEqual(format_station("KSJC",item,3600)[4],"01H")
        self.assertEqual(format_station("KSJC",item,5400)[1],"OLD")

    def test_audio_silence(self):
        self.assertEqual(SpectrumAnalysis().analyze(bytes(PCM_BYTES)), ZERO)

    @unittest.skipIf(cairo is None,"requires the system GTK and Cairo bindings")
    def test_workbench_ink_has_no_brightness_or_font_jump(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"CHOP_OFFLINE":"1"}), patch.object(app,"BASE",Path(d)):
            Path(d,"status.log").write_text("Fixed sample lettering 01234\n",encoding="utf-8")
            shop=app.Shop()
            shop.paint_stars=lambda *_: None
            shop.paint_corner=lambda *_args,**_kwargs: None
            seed={}
            planes=shop.shutdown_planes(seed)
            g=[g for g in planes[2] if g.text=="Fixed sample lettering 01234"]
            self.assertEqual(len(g),1)
            def pixels(amount):
                surface=cairo.ImageSurface(cairo.FORMAT_RGB24,app.COL*app.CW,app.ROW*app.CH)
                cr=cairo.Context(surface)
                if amount is None:
                    cue=Opening(0).frame(Opening.duration)
                    shop.paint_opening(cr,surface.get_width(),surface.get_height(),cue,planes)
                else:
                    shop.paint(cr,surface.get_width(),surface.get_height(),handoff=seed,amount=amount)
                surface.flush()
                data=surface.get_data()
                stride=surface.get_stride()
                y=int(glyph_key(g[0])[1])
                return b"".join(bytes(data[row*stride:row*stride+500*4]) for row in range(y-14,y+2))
            baseline=pixels(1.)
            # Direct and cached Cairo ink can distribute subpixel color
            # differently; perceived total brightness must match.
            def luma(raw):
                return sum(722*b+7152*g+2126*r for b,g,r in zip(raw[0::4],raw[1::4],raw[2::4]))
            self.assertAlmostEqual(luma(pixels(None))/len(baseline),luma(baseline)/len(baseline),delta=150)
            for p in (0.,.13,.4,.75,.99):
                self.assertEqual(pixels(p),baseline)


    @unittest.skipIf(cairo is None,"requires the system GTK and Cairo bindings")
    def test_live_star_pixels_are_visible_through_the_wall_edge(self):
        from pixel_corner_art import W, H, SKY_FADE_ROWS, render
        from types import SimpleNamespace
        import sys
        import shared_stars
        wall=render({},0.,include_dog=False)
        wall.flush()
        channel=3 if sys.byteorder=="little" else 0
        alpha=[wall.get_data()[y*wall.get_stride()+channel] for y in range(H)]
        self.assertEqual(alpha[:2],[0,0])
        self.assertGreater(alpha[4],0)
        self.assertLess(alpha[4],128)
        self.assertEqual(alpha[SKY_FADE_ROWS-1:],[255]*(H-SKY_FADE_ROWS+1))
        self.assertEqual(alpha,sorted(alpha))

        width,height=app.COL*app.CW,app.ROW*app.CH
        top=height-H*3
        shop=object.__new__(app.Shop)
        import pixel_corner_art
        shop.pixel_corner=True
        shop.corner_art=pixel_corner_art
        now=app.dt.datetime.now(app.dt.timezone.utc)
        def with_stars(stars_on):
            pic=cairo.ImageSurface(cairo.FORMAT_RGB24,width,height)
            ctx=cairo.Context(pic)
            ctx.set_source_rgb(*app.CANVAS_RGB)
            ctx.paint()
            star=cairo.ImageSurface(cairo.FORMAT_ARGB32,width//3+1,height//3+1)
            if stars_on:
                glow=cairo.Context(star);glow.set_source_rgb(1.,1.,1.)
                for row in (0,5,SKY_FADE_ROWS-3,SKY_FADE_ROWS+1):
                    glow.rectangle(4,(top+row*3+1)//3,1,1)
                glow.fill()
            with patch.object(shared_stars,"_frame",return_value=star):
                shop.paint_stars(ctx,now)
            ctx.translate(0,top);ctx.scale(3,3)
            ctx.set_source_surface(wall)
            ctx.get_source().set_filter(cairo.FILTER_NEAREST)
            ctx.paint();pic.flush()
            return pic
        a,b=with_stars(False),with_stars(True)
        def diff(row):
            # Sample the center of one of the mocked sky's native pixels.
            y=(top+row*3+1)//3*3+1
            ix=y*a.get_stride()+13*4
            return max(int(p)-int(q) for p,q in zip(b.get_data()[ix:ix+3],a.get_data()[ix:ix+3]))
        self.assertGreater(diff(0),diff(5))
        self.assertGreater(diff(5),diff(SKY_FADE_ROWS-3))
        self.assertGreater(diff(SKY_FADE_ROWS-3),0)
        self.assertEqual(diff(SKY_FADE_ROWS+1),0)
