#!/usr/bin/env python3
"""Paint recent Workbench messages as a vertical, Linux-console-safe gradient."""
import os
import argparse
from pathlib import Path
import re
import shutil
import sys
import time
import json
import runpy
from collections import deque
import unicodedata

CSI = "\x1b["
# Bright ANSI foregrounds survive tmux -> TERM=linux without muddying on black.
STOPS = ("1;33", "1;37", "1;35")
# Only use spare tty8 palette slots. None are used by the other dashboard panes.
CUSTOM = ((1, "ffe379"), (2, "ffc595"), (6, "f9aab9"),
          (10, "ec98e0"), (12, "d990ff"))
CONSOLE_STOPS = ("1;33", "31", "32", "36", "1;32", "1;34")
DEFAULT = Path("/sys/module/vt/parameters")


def palette(reset=False):
    defaults = None
    if reset:
        defaults = [list(map(int, (DEFAULT / f"default_{c}").read_text().strip().split(",")))
                    for c in ("red", "grn", "blu")]
    return "".join(f"\x1b]P{i:x}" + ("".join(f"{channel[i]:02x}" for channel in defaults)
                                      if reset else rgb) for i, rgb in CUSTOM)

ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def wrapped(raw, limit):
    line = "".join(ch for ch in ESCAPE.sub("", raw) if ch.isprintable() or ch == "\t").expandtabs(4)
    row, cells = [], 0
    for ch in line:
        size = 0 if unicodedata.combining(ch) else (2 if unicodedata.east_asian_width(ch) in "WF" else 1)
        if cells + size > limit and row:
            yield "".join(row)
            row, cells = [], 0
        row.append(ch)
        cells += size
    yield "".join(row)


def rows_for(lines, cols, height):
    rows = [(seq, row) for seq, line in lines for row in wrapped(line, max(2, cols - 1))]
    rows = rows[-height:]
    return [(None, "")] * (height-len(rows)) + rows


def phase(seq):
    return seq % 65


def frame(rows, old, console=False, pet_floor=0):
    stops = CONSOLE_STOPS if console else STOPS
    height = len(rows)
    chunks = [CSI + "0m"]
    start = 0
    if old and len(old) == height:
        if rows == old:
            return ""
        # Shift surviving cells intact, including their existing text attributes.
        for shift in range(1,height):
            if old[shift:] == rows[:-shift] and any(seq is not None for seq,_ in rows[:-shift]):
                chunks.append(f"{CSI}1;{height}r{CSI}{shift}S" + (f"{CSI}r" if pet_floor else ""))
                start = height-shift
                break
    for idx in range(start,height):
        seq,row = rows[idx]
        chunks.append(f"{CSI}{idx+1};1H{CSI}2K")
        if seq is not None and row and "NO_COLOR" not in os.environ:
            n = phase(seq)
            t = n/39 if n<=39 else 1-(n-39)/26
            chunks.append(f"{CSI}{stops[round(t*(len(stops)-1))]}m{row}{CSI}0m")
        else:
            chunks.append(row)
    return "".join(chunks)


def main(path, console=False):
    pet = runpy.run_path(str(Path(__file__).with_name("shop-pet.py")))
    born = time.monotonic()
    last_pet = None
    previous = None
    old_rows = None
    lines = []
    plan = path.with_name(".workbench-color-plan.json")
    colors = runpy.run_path(str(Path(__file__).with_name("workbench-smooth.py")))["gradient"]()
    while True:
        size = shutil.get_terminal_size((120, 36))
        try:
            st = path.stat()
            stamp = (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            stamp = None
        current = (stamp, size)
        floor = pet["FLOOR"] if size.lines >= 14 and size.columns >= 28 else 0
        if current != previous:
            if previous is None or stamp != previous[0] or size.lines != previous[1].lines:
                try:
                    with path.open(encoding="utf-8", errors="replace") as handle:
                        lines = list(deque(((seq, line.rstrip("\r\n")) for seq, line in enumerate(handle) if line.strip()), maxlen=size.lines))
                except FileNotFoundError:
                    lines = []
            rows = rows_for(lines,size.columns,size.lines - floor)
            if not previous or size != previous[1]:
                sys.stdout.write(CSI + "2J")
                last_pet = None
            sys.stdout.write(frame(rows, old_rows if previous and size==previous[1] else None, console, floor))
            sys.stdout.flush()
            if console:
                temp = plan.with_name(f"{plan.name}.{os.getpid()}.tmp")
                temp.write_text(json.dumps({"size":list(size), "targets":[
                    colors[phase(seq)] if seq is not None and row and "NO_COLOR" not in os.environ else None
                    for seq,row in rows] + [None]*floor}))
                temp.replace(plan)
            previous,old_rows = current,rows
        current_pet = pet["scene"](time.monotonic()-born, size.columns) if floor else None
        if current_pet != last_pet:
            sys.stdout.write(pet["draw"](last_pet,current_pet,size.lines))
            sys.stdout.flush()
            last_pet = current_pet
        time.sleep(.12)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("logfile", nargs="?", type=Path)
    cli.add_argument("--console", action="store_true")
    cli.add_argument("--palette", choices=("set", "reset"))
    opts = cli.parse_args()
    if opts.palette:
        sys.stdout.write(palette(reset=opts.palette == "reset"))
    elif opts.logfile:
        main(opts.logfile, opts.console)
    else:
        cli.error("provide a log file or --palette")
