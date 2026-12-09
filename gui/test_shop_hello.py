"""Regression checks for the nominal, exact reverse of the closing curtain."""
import unittest

import cairo

import shop_goodnight as goodbye
from shop_hello import Opening


class OpeningTests(unittest.TestCase):
    def setUp(self):
        self.opening = Opening(started=100.0)

    def age(self, elapsed):
        return self.opening.frame(self.opening.started + elapsed)[1]

    def test_time_reverses_and_clamps(self):
        self.assertEqual(self.opening.duration, goodbye.MIN_RELEASE + goodbye.CLOSE)
        self.assertEqual(self.opening.frame(99.0), (0.0, self.opening.duration))
        self.assertEqual(self.opening.frame(101.0)[0], 1.0)
        self.assertAlmostEqual(self.age(1.0), goodbye.MIN_RELEASE)
        self.assertEqual(self.opening.frame(200.0), (self.opening.duration, 0.0))
        self.assertTrue(self.opening.done(200.0))
        self.assertFalse(self.opening.done(101.0))

    def test_iris_uncloses_holds_then_opens(self):
        timing = self.opening.timing
        reveal = self.opening.duration - goodbye.IRIS_HOLD
        end = self.opening.duration - goodbye.IRIS_BEGIN
        full, hold = 1000.0, 96.0
        radius = lambda elapsed: goodbye.iris_radius(self.age(elapsed), timing, full, hold)
        self.assertTrue(timing.dark(self.age(0.0)))
        self.assertAlmostEqual(radius(0.0), 0.0)
        self.assertGreater(radius(.5), 0.0)
        self.assertLess(radius(.5), hold)
        self.assertAlmostEqual(radius(goodbye.CLOSE + .01), hold)
        self.assertAlmostEqual(radius(reveal - .01), hold)
        self.assertGreater(radius((reveal + end) / 2), hold)
        self.assertAlmostEqual(radius(end + .01), full)

    def test_art_ink_rules_reverse_in_that_order(self):
        duration = self.opening.duration
        starts = (
            duration - goodbye.WAVE - goodbye.ART_LAG - goodbye.ART_WINDOW,
            duration - goodbye.WAVE - goodbye.INK_LAG - goodbye.INK_WINDOW,
            duration - goodbye.WAVE - .08 - .27,  # the compositor’s rule mask
        )
        self.assertLess(starts[0], starts[1])  # art before glyphs
        self.assertLess(starts[1], starts[2])  # glyphs before rules
        self.assertGreater(starts[0], duration - goodbye.IRIS_BEGIN)

    def test_art_first_peeks_through_at_lower_left(self):
        w, h = 128, 64
        art = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(art)
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        goodbye.reveal(
            cairo.Context(frame), art, self.age(6.0),
            goodbye.ART_LAG, goodbye.ART_WINDOW, w, h,
        )
        frame.flush()
        data = frame.get_data()
        def pixel(x, y):
            # Compare all channels, independent of native ARGB32 endianness.
            offset = y * frame.get_stride() + x * 4
            return sum(data[offset:offset + 4])
        self.assertGreater(pixel(2, h - 3), 0)
        self.assertEqual(pixel(w - 3, 2), 0)


if __name__ == "__main__":
    unittest.main()
