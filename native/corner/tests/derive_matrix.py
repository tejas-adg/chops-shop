"""Rebuild the three animation tables from the clean release and its observations.

The beat ordering, routes and times below are measured. Section boundaries,
names of effects and control status describe the reviewed v1.1.2 port. They are
annotations, not acceptance results. Always run the C++ checks as well.
"""
import argparse
import csv
from pathlib import Path

import derive_release as gold
from derive_schedule import first_us


EXITS = {"home": 2, "shake-off": 3, "back-away": 4, "zoomies": 5, "window-check": 4, "lounge": 4}
RETRY = "No queued interrupt. Test reset rebuilds the room."
TESTED = "implemented and tested"


def save(path, header, rows):
    with path.open("x", encoding="ascii", newline="") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(rows)
    print(path.name, len(rows))


def fixture(folder, name):
    lines = (folder / name).read_text(encoding="ascii").splitlines()
    assert lines[0].startswith("# " + gold.PIN)
    return (line.split("\t") for line in lines[1:])


def segment(kind, name, beats):
    for i, beat in enumerate(beats, 1):
        key = f"{kind} {name} {i:02} / {beat.pose}"
        if beat.detail:
            key += " / " + beat.detail
        yield key, beat, kind


def split(route, beats):
    if route == "nap":
        yield from segment("sleep", "nap", beats)
        return
    approach, action, exit_name = route
    start = next(i for i, beat in enumerate(beats, 1) if beat.detail == "arrival")
    end = len(beats) - 1 - EXITS[exit_name]
    assert start < end and beats[-1].detail == "interlude: quiet"
    yield from segment("approach", approach, beats[:start])
    yield from segment("activity", action, beats[start:end])
    yield from segment("exit", exit_name, beats[end:-1])
    yield "quiet / sit", beats[-1], "quiet"


def seconds(number):
    return f"{number:.9f}".rstrip("0").rstrip(".")


def duration(beat):
    detail = beat.detail
    if detail == "interlude: quiet":
        return "uniform 2.3..6"
    if detail == "ball: tracking flight":
        return "flight minus 0.34"
    minimum = {
        "ball: rescue run": .26, "approach: back step": .76, "exit: back away": 1.,
        "rug: tugging": 1.47, "mirror: double-take": .76,
    }.get(detail, 1.78 if beat.moving else .28)
    if beat.pose in gold.m.STRIDE or beat.moving or detail in ("mirror: double-take", "rug: tugging"):
        limit = gold.m.MAX_SPEED.get(beat.pose, 13.)
        return f"max({seconds(minimum)},1.5*distance/{seconds(limit)})"
    return seconds(beat.duration)


def effect(beat):
    changes = []
    if beat.moving:
        changes.append(f"slide {beat.moving[0]} and retain endpoint")
    if beat.lamp_set is not None:
        changes.append("toggle lamp at 54%")
    if beat.radio_set is not None:
        changes.append("toggle radio at 60%")
    if beat.curtain_set is not None:
        changes.append("toggle shade at 60%")
    if beat.splash_for:
        changes.append(f"splash {seconds(beat.splash_for)} s from +{seconds(beat.splash_offset)}")
    if beat.carry:
        changes.append("ball on muzzle")
    if beat.ball_motion:
        changes.append("free ball follows path")
    annotation = {
        "ball: setting down": "retain floor placement",
        "ball: left where it landed": "retain landing site",
        "interlude: quiet": "retain room between routes",
        "nap: sleeping": "breathing and floating Z",
    }.get(beat.detail)
    if annotation:
        changes.append(annotation)
    return ", ".join(changes) or "retain props"


def routes():
    edges, positions = {}, {}
    index, poses = [], set()

    def add(src, dst, guard, beat, start, end):
        event = "beat ends" if beat else "choose"
        length = duration(beat) if beat else "0"
        outcome = effect(beat) if beat else "plan complete route from current room"
        row = (event, src, dst, guard, length, outcome, RETRY, witness, TESTED, first_us(start), first_us(end))
        existing = edges.setdefault((src, dst), row)
        assert existing[:7] == row[:7], (src, dst)

    for number in range(901):
        witness = "nap" if number == 900 else f"r{number:03}"
        scene = gold.scene("nap" if number == 900 else str(number), 42)
        scene.at(0.)
        route = scene.current_route
        parts = list(split(route, list(scene._queue)))
        approach, action, exit_name = route if number != 900 else ("none", "nap", "none")
        assert len(parts) == len(scene._queue)
        elapsed = 0.
        choice = "nap is due or scripted" if number == 900 else "selected approach is " + approach
        add("scheduler", parts[0][0], choice, None, 0., 0.)
        for i, (name, beat, kind) in enumerate(parts, 1):
            positions[number, i] = name
            poses.add(beat.pose)
            dest = parts[i][0] if i < len(parts) else "scheduler"
            guard = "elapsed reaches source duration"
            if kind == "approach" and beat.detail == "arrival":
                guard += " and selected activity is " + action
            elif kind == "activity" and dest.startswith("exit "):
                guard += " and selected exit is " + exit_name
            add(name, dest, guard, beat, elapsed, elapsed + beat.duration)
            elapsed += beat.duration
        index.append([witness, approach, action, exit_name, len(parts), seconds(elapsed)])
    assert poses == gold.m.POSES and len(edges) == 467 and len(set(positions.values())) == 191
    return list(edges.values()), positions, index


# Lifecycle and test controls are outside the timed route graph.
CONTROLS = [
    ("start", "new room", "scheduler",
     "scheduled or selected script", "0",
     "initial props, x=43, facing right", RETRY, "r000", TESTED, "-", "-"),
    ("select", "new room", "ambient choice",
     "ambient or entrance with no script", "0",
     "retain one sampled pose", RETRY, "ambient-0", TESTED, "-", "-"),
    ("cue", "ambient choice", "offstage",
     "entrance selected", "0",
     "freeze selected pose", RETRY, "entrance", TESTED, "-", "-"),
    ("drop", "offstage", "drop",
     "elapsed reaches 2.13 s", "2.13",
     "room appears, enter above viewport", RETRY, "entrance", TESTED, "-", "-"),
    ("touch", "drop", "land",
     "elapsed reaches 3.15 s", "1.02",
     "feet touch down, shadow and squash", RETRY, "entrance", TESTED, "-", "-"),
    ("recover", "land", "retained beat",
     "elapsed reaches 3.77 s", "0.62",
     "resume from frozen position and phase", RETRY, "entrance", TESTED, "-", "-"),
    ("restore", "retained beat", "ordinary painting",
     "elapsed reaches 4.30 s", "0.53",
     "finish removing dim layer", RETRY, "entrance", TESTED, "-", "-"),
    ("skip", "entrance before ordinary play", "retained route",
     "initial route not yet advanced", "immediate",
     "discard entrance offset and sample absolute age", "Only before initial route starts", "entrance model", "model only, no input binding", "-", "-"),
    ("repeat time", "any stepped frame", "same frame",
     "same time, same display input", "0",
     "no advance", RETRY, "control replay", TESTED, "-", "-"),
    ("reset", "any stepped frame", "new room",
     "test request with valid seed and case", "0",
     "discard pose, queue and persistent props", RETRY, "control replay", TESTED, "-", "-"),
    ("invalid command", "any stepped frame", "same frame",
     "rewind or unavailable case", "0",
     "no presentation", "Send another valid command", "control replay", TESTED, "-", "-"),
    ("late paint", "active beat", "beat containing elapsed time",
     "crossed one or more boundaries", "elapsed delta",
     "consume omitted beats once", RETRY, "sparse scene test", TESTED, "-", "-"),
]


def entrances(folder, positions):
    joins = {}
    for seed, route, kind, pos, *_ in fixture(folder, "entries.tsv"):
        destination = positions[int(route), int(pos)]
        guard = ("eligible stride in one of five long outings, travel >=20" if kind == "stride"
                 else "selected ambient beat")
        joins.setdefault(destination, ("join", "ambient choice", destination, guard, "12..62% into beat",
                                       "retain remaining beats and room", RETRY, "ambient-" + seed, TESTED, "-", "-"))
    assert len(joins) == 24
    return [CONTROLS[0], *joins.values(), *CONTROLS[1:]]


def witnesses(folder, index):
    first, pairs = {}, {}
    for seed, _, *route_times, pixels in fixture(folder, "schedule.tsv"):
        assert len(route_times) == 32 and len(pixels) == 64
        previous = None
        for position, token in enumerate(route_times, 1):
            route, us = map(int, token.split(":"))
            activity = index[route][2]
            first.setdefault(route, [seed, position, us])
            if previous:
                pairs.setdefault((previous, activity), (seed, position, us))
            previous = activity
    assert len(first) == 901 and len(pairs) == 650
    successors = []
    for (src, dst), witness in sorted(pairs.items()):
        assert src != dst
        guard = "due after ordinary play" if dst == "nap" else "no nap due, previous awake activity differs"
        if dst == "ball-splash":
            guard += ", spill eligible after >330 s and random draw below .053"
        successors.append([src, dst, guard, *witness])
    return [row + first[i] for i, row in enumerate(index)], successors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    gold.load_release(args.release)
    edges, positions, index = routes()
    edges.extend(entrances(args.fixtures, positions))
    catalog, pairs = witnesses(args.fixtures, index)
    assert len(edges) == 503
    args.output.mkdir()
    save(args.output / "animation-state-matrix.tsv",
         "event source destination guard duration_s effect interruption_or_retry witness producer_status "
         "witness_start_us witness_end_us", edges)
    save(args.output / "routes.tsv",
         "fixture approach activity exit beats seed42_duration_s live_seed outing_1_based first_live_us", catalog)
    save(args.output / "successors.tsv", "from_activity to_activity guard live_seed outing_1_based first_live_us", pairs)


if __name__ == "__main__":
    main()
