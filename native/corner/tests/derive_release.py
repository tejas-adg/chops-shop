"""Regenerate the public v1.1.2 regression fixtures outside the native build.

Regenerate observations only from a clean, detached checkout of the specified
original release. The release modules used here have no GUI or service entry.
The executable under test does not participate in making these expectations.
"""
import argparse
import hashlib
import math
from pathlib import Path
import struct
import subprocess
import sys

PIN = "d4b4484f47388b460ee87ba40f85cd5dd4a414e6"
sys.dont_write_bytecode = True


def load_release(root):
    global m, a
    rev = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", root, "status", "--short", "--ignored", "--", "gui"])
    if rev != PIN or dirty:
        raise SystemExit("Expected the clean v1.1.2 GUI checkout")
    sys.path.insert(0, str(root.resolve() / "gui"))
    import pixel_corner_motion as m
    import pixel_corner_art as a
    if sys.byteorder != "little":
        raise SystemExit("This fixture generator reads native little-endian premultiplied BGRA")


def scene(label, seed):
    demo = None
    if label in m.DEMO_ROUTES:
        demo = label
    elif label not in ("scheduled", "ambient"):
        demo = tuple(m.ROUTES[int(token)] for token in label.split(","))
    return m.Scene(seed=seed, demo=demo, random_start=label == "ambient")


def catalog():
    for i in range(len(m.ROUTES)):
        yield f"r{i:03d}", str(i), 42, 1
    for demo in m.DEMO_ROUTES:
        yield demo, demo, 42, len(scene(demo, 42)._forced)
    repeat = "30,48,60,42,102,108,78,84,54,24,42,102,108,30,48,60"
    yield "revisits", repeat, 42, 16
    for seed in (0, 42, 1729, 4294967295):
        yield f"natural-{seed}", "scheduled", seed, 20
    seen = set()
    for seed in range(512):
        frame = scene("ambient", seed).at(0)
        key = (frame.pose, frame.facing, frame.detail) if frame.pose in m.STRIDE else frame.detail
        if key not in seen:
            seen.add(key)
            yield f"ambient-{seed}", "ambient", seed, 1


def timeline(label, seed, count):
    s = scene(label, seed)
    s.at(0)
    records = []
    for i in range(count):
        t = s._start
        for beat in s._queue:
            records.append((t, beat, s.current_route))
            t += beat.duration
        if i + 1 < count:
            s.at(t + .000001)
    return records, math.ceil((t + .24) * 1e6)


def probes(beats, until):
    times = {until}
    for t, beat, _ in beats:
        points = [t, t + beat.duration, t + beat.duration * .5]
        if beat.lamp_set is not None:
            points.append(t + beat.duration * .54)
        if beat.radio_set is not None or beat.curtain_set is not None:
            points.append(t + beat.duration * .60)
        if beat.splash_for:
            points.append(t + beat.splash_for)
        if beat.detail == "ball: tracking flight":
            points.extend(t - .34 + (.34 + beat.duration) * p for p in (.53, .59, .75, .88))
        for point in points:
            us = round(point * 1e6)
            times.update(n for n in (us - 1, us, us + 1) if 0 <= n <= until)
    return sorted(us for us in times if us % 40000)


def state(frame):
    nums = [frame.x, frame.phase, frame.props["bowl"], frame.props["lamp"], frame.props["plant"],
            *(frame.ball or (-1., -1.)), -1. if frame.splash is None else frame.splash,
            frame.fall_progress, frame.squash]
    flags = [frame.facing + 1, frame.lamp_on, frame.mouth_ball, frame.radio_on, frame.curtain_open]
    return (struct.pack("<10d5B", *nums, *flags)
            + frame.pose.encode() + b"\0" + frame.detail.encode() + b"\0")


def digest(case, extra):
    name, label, seed, count = case
    beats, until = timeline(label, seed, count)
    times = probes(beats, until) if extra else range(0, until + 1, 40000)
    motion, pixels = hashlib.sha256(), hashlib.sha256()
    s = scene(label, seed)
    for us in times:
        age = us / 1e6
        frame = s.at(age)
        motion.update(state(frame))
        pixels.update(a.render(frame, age).get_data())
    return (name, label, seed, len(times), motion.hexdigest(), pixels.hexdigest(),
            *(times if extra else ()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--probes", action="store_true")
    args = parser.parse_args()
    load_release(args.release)
    with args.output.open("x", encoding="ascii") as out:
        if not args.probes:
            print("# v1.1.2", PIN, "40 ms per sample. ID, test case, seed, count, state SHA-256, Cairo BGRA SHA-256", file=out)
        for case in catalog():
            print(*digest(case, args.probes), sep="\t", file=out)
    print(hashlib.sha256(args.output.read_bytes()).hexdigest(), args.output.name)


if __name__ == "__main__":
    main()
