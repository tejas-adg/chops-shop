"""Presentation regressions for the v1.0.1 native panel."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

try:
    import cairo
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk
except (ImportError, ValueError):
    cairo = None
else:
    os.environ.setdefault("CHOP_CORE", str(Path(__file__).resolve().parents[1]/"core"))
    import app
    import market_core
    import market_pixel


@unittest.skipIf(cairo is None, "requires the GTK 4 and Cairo system bindings")
class PresentationTest(unittest.TestCase):
    def test_workbench_author_markers(self):
        for line in ("[Shop] A.M. Tejas: Hello", "[A.M. Tejas] Hello", "[TEJAS] Hello"):
            self.assertTrue(app.is_tejas_entry(line), line)
        for line in ("[Shop] Chop Dot: A.M. Tejas: Hello", "[Shop] A.M. Tejas:ish", "A.M. Tejas: Hello"):
            self.assertFalse(app.is_tejas_entry(line), line)

    def test_author_palette_separates_all_phases(self):
        for phase in range(65):
            dot = app.notebook_ink(phase, False)
            tejas = app.notebook_ink(phase, True)
            self.assertEqual(dot, app.rgb565(app.gradient[phase]))
            if dot[1]-dot[2] <= .06:
                self.assertGreater(tejas[1]-tejas[2], .20)
            else:
                self.assertGreater(tejas[2]-tejas[1], .23)

    def test_annotation_keeps_anchor_at_scroll_boundary(self):
        shop = object.__new__(app.Shop)
        shop.render_row = app.RenderRow()
        shop.goodnight_capture = None
        shop.restored_rows = ()
        shop.history = [(0,"Earlier",False),(39,"Annotation",True),
                        (39,"Paired",False),(40,"Reply",True)]
        colors=[]
        def seen(_ctx,_x,_y,text,ink):
            if text=="Annotation":
                colors.append(ink)
        with patch.object(app,"text",side_effect=seen):
            for scroll in (0,2):
                shop.scroll=scroll
                shop.update_log_layer()
        self.assertEqual(colors,[app.notebook_ink(39,True)]*2)

    def test_ticker_label_fits_or_yields_quote_space(self):
        ctx=cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32,1,1))
        symbol,label,value="^DJI","Dow Jones Industrial Average","$12,345.67 stale 11:00Z"
        with patch.object(market_pixel,"_txt") as draw:
            market_pixel._ticker_name(ctx,symbol,label,value,15,470)
            self.assertEqual(draw.call_args.args[3],label)
            market_pixel._ticker_name(ctx,symbol,label,value,15,280)
            self.assertTrue(draw.call_args.args[3].endswith(chr(0x2026)))
            _,x,_,fitted,_,size=draw.call_args.args
            ctx.select_font_face("DejaVu Sans Mono",0,0)
            ctx.set_font_size(12)
            right=280-14-ctx.text_extents(value).x_advance
            ctx.set_font_size(size)
            self.assertLessEqual(x+ctx.text_extents(fitted).x_advance+10,right)
            market_pixel._ticker_name(ctx,symbol,label,value,15,250)
            self.assertEqual(draw.call_count,2)

    def test_provider_names_are_optional_and_cache_compatible(self):
        from datetime import datetime, timezone
        def packet(meta):
            return (0, datetime(2026,12,9,tzinfo=timezone.utc),
                    {"meta": {"regularMarketTime":1796774400,"regularMarketPrice":123.4,**meta}})
        with patch.object(market_core.YahooCharts,"chart",return_value=packet(
                {"shortName":"  Example\tIssuer  \x00", "longName":"Long"})):
            self.assertEqual(market_core.YahooCharts.ticker("EX")["name"],"Example Issuer")
        with patch.object(market_core.YahooCharts,"chart",return_value=packet({})):
            self.assertNotIn("name",market_core.YahooCharts.ticker("EX"))
        import json
        with tempfile.TemporaryDirectory() as d:
            cache=Path(d)/"cache.json"
            q={"price":123.4,"time":"2026-12-09T00:00:00+00:00","name":"Example Issuer"}
            cache.write_text(json.dumps({"version":1,"symbols":{"EX":{"source":"Yahoo Finance","quote":q}}}))
            with patch.object(market_core,"CACHE_FILE",cache), patch.object(
                    market_core,"_registry",return_value=[("EX",market_core.YahooCharts)]):
                self.assertEqual(market_core._load()["EX"]["quote"]["name"],"Example Issuer")


if __name__=="__main__":
    unittest.main()
