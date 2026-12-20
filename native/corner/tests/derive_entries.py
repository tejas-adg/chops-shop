"""Enumerate legal ambient starts from the release and find a seed for each."""
import argparse
import hashlib
from pathlib import Path

import derive_release as gold
from derive_schedule import first_us


def eligible():
    # The same heading may occur in two different legs with different suffixes.
    m = gold.m
    quiet = dict(m.AMBIENT_ENTRY_BEATS)
    walks = {"edge-scan", "bowl-drink", "lamp-switch", "plant-scent", "radio-tune"}
    for i, (_, action, _) in enumerate(m.ROUTES):
        if action not in quiet:
            continue
        s = gold.scene(str(i), 0)
        s.at(0)
        queue = list(s._queue)
        start = next(j for j, beat in enumerate(queue) if beat.detail == quiet[action])
        yield (i, len(queue) - start), ("still", start)
        if action in walks:
            for j, beat in enumerate(queue):
                if beat.detail == "arrival":
                    break
                if beat.pose in m.STRIDE and abs(beat.x1 - beat.x0) >= 20.:
                    yield (i, len(queue) - j), ("stride", j)


def examples():
    m = gold.m
    pending = dict(eligible())
    for seed in range(50000):
        s = gold.scene("ambient", seed)
        route = m.ROUTES.index(s.current_route)
        key = (route, len(s._queue))
        if key not in pending:
            continue
        kind, start = pending.pop(key)
        yield seed, route, kind, start + 1, s
        if not pending:
            return
    raise RuntimeError(f"unrepresented ambient starts {sorted(pending)}")


def witness(seed, route, kind, index, scene):
    digest = hashlib.sha256()

    def sample(s, us):
        frame = s.at(us / 1e6)
        digest.update(gold.state(frame))
        digest.update(frame.arrival.encode() + b"\0")
        if not frame.arrival:
            digest.update(gold.a.render(frame, us / 1e6).get_data())

    end = first_us(scene._start + scene._queue[0].duration)
    for us in (0, end // 2, end - 1, end):
        sample(scene, us)
    s = gold.m.Scene(seed=seed, startup_arrival=True)
    for us in (2129999, 2130000, 2746000, 3149999, 3150000, 3420000, 3769999, 3770000):
        sample(s, us)
    for us in (1330000, 2650000, 3500000):
        s = gold.m.Scene(seed=seed, startup_arrival=True)
        sample(s, us)
        s.skip_arrival()
        sample(s, us)
    return seed, route, kind, index, end, digest.hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    gold.load_release(args.release)
    with args.output.open("x", encoding="ascii") as out:
        print("#", gold.PIN, "seed, route, mode, 1-based starting beat, first end us, state and pixel SHA-256", file=out)
        for case in examples():
            print(*witness(*case), sep="\t", file=out)
