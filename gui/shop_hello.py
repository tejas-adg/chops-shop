"""Chop's startup cue sheet. The closing compositor remains independent."""
from dataclasses import dataclass
import time

import shop_goodnight as closing
from pixel_corner_motion import ARRIVAL_DROP, ARRIVAL_END


def ease_window(age, start, end):
    return closing.ease((age-start)/(end-start))


@dataclass(frozen=True)
class Cue:
    elapsed: float
    stars: float
    dim: float
    room: float
    wipe_age: float
    show_panels: bool


class Opening:
    """Start on console violet, then stars, a dip, and a new entrance."""
    sweep_at = ARRIVAL_END + .53
    sweep_span = closing.WAVE + closing.ART_LAG + closing.ART_WINDOW
    duration = sweep_at + sweep_span

    def __init__(self, started=None):
        self.started = time.monotonic() if started is None else started

    def frame(self, now=None):
        now = time.monotonic() if now is None else now
        age = max(0., min(self.duration, now-self.started))
        stars = ease_window(age, .18, 1.65)
        dim = .91*ease_window(age, 1.68, 2.06)*(1-ease_window(age, ARRIVAL_DROP, self.sweep_at))
        room = ease_window(age, 1.73, 3.10)
        wipe = self.sweep_span-max(0., age-self.sweep_at)
        return Cue(age, stars, dim, room, wipe, age >= self.sweep_at)

    def done(self, now=None):
        return self.frame(now).elapsed >= self.duration
