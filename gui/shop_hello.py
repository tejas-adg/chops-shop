"""The Shop's opening curtain: the closing scene played backwards.

Only time reverses. The live scene keeps advancing on its normal clock, so
Chop, the starfield and all instrument data remain independent of the wipe.
"""
import time

from shop_goodnight import CLOSE, MIN_RELEASE, Timing


class Opening:
    """Give the shared closing compositor a nominal, reversed timeline."""

    duration = MIN_RELEASE + CLOSE

    def __init__(self, started=None):
        self.started = time.monotonic() if started is None else started
        self.timing = Timing(self.started)
        # An immediate release models the shortest normal shutdown. Do not
        # inherit any actual shutdown handshake or delay from the OS.
        self.timing.release(self.started)

    def frame(self, now=None):
        """Return clamped opening elapsed seconds and virtual shutdown age."""
        now = time.monotonic() if now is None else now
        elapsed = max(0.0, min(self.duration, now - self.started))
        return elapsed, self.duration - elapsed

    def done(self, now=None):
        """Once done, draw the uncomposited dashboard directly."""
        return self.frame(now)[0] >= self.duration
