"""Regenerate the autonomous route fixture from the unmodified release only."""
import argparse
import hashlib
from pathlib import Path

import derive_release as gold


def first_us(t):
    tick = round(t * 1e6)
    while tick / 1e6 < t:
        tick += 1
    while tick > 0 and (tick - 1) / 1e6 >= t:
        tick -= 1
    return tick


def schedule(seed):
    s = gold.scene("scheduled", seed)
    h = hashlib.sha256()
    pixels = hashlib.sha256()

    def paint(at):
        age = at / 1e6
        frame = s.at(age)
        pixels.update(gold.a.render(frame, age).get_data())
        return frame

    t = 0.
    entries = []
    for i in range(32):
        us = first_us(t)
        if i:
            paint(us - 40000)
            h.update(gold.state(paint(us - 1)))
            assert s.routes_started == i
        h.update(gold.state(paint(us)))
        assert s.routes_started == i + 1 and s._start == t
        route = 900 if s.current_route == "nap" else gold.m.ROUTES.index(s.current_route)
        entries.append(f"{route}:{us}")
        for beat in s._queue:
            t += beat.duration
        paint(us + 40000)
    return seed, h.hexdigest(), *entries, pixels.hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    gold.load_release(args.release)
    with args.output.open("x", encoding="ascii") as f:
        print("#", gold.PIN, "seed, state SHA-256, 32 autonomous route:first_us pairs, BGRA SHA-256", file=f)
        for n in range(256):
            print(*schedule(n), sep="\t", file=f)
