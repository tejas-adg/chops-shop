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
    def test_corner_fade_is_limited_to_the_top_wall_band(self):
        import sys
        from pixel_corner_art import W, H, TOP_WALL_BAND, render
        surface=render({},0.,include_dog=False)
        self.assertEqual(TOP_WALL_BAND,3)
        surface.flush()
        data=surface.get_data()
        stride=surface.get_stride()
        channel=3 if sys.byteorder=="little" else 0
        for y,a in enumerate((0,128,255)):
            self.assertEqual(set(data[y*stride+channel:y*stride+W*4:4]),{a})
        for y in range(TOP_WALL_BAND,H):
            self.assertEqual(set(data[y*stride+channel:y*stride+W*4:4]),{255})
        bgra=bytes(data[TOP_WALL_BAND*stride:TOP_WALL_BAND*stride+4])
        rgb=bgra[2::-1] if sys.byteorder=="little" else bgra[1:]
        self.assertEqual(rgb, bytes.fromhex("302039"))
