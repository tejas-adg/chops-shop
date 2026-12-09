#!/usr/bin/env python3
"""Per-row color on ChopPi's physical Workbench; tmux retains its ANSI fallback."""
import mmap
import json
from pathlib import Path
import subprocess
import time

WIDTH, HEIGHT, STRIDE = 1920, 1080, 3840
COLS, ROWS, TOP = 153, 66, 16
FB = Path("/sys/class/graphics/fb0")
VT = Path("/sys/class/tty/tty0/active")
FALLBACK = {0xffea, 65295, 60636, 65074, 64855, 65514, 56479}
GOLD, PEACH, ROSE, VIOLET = (255, 243, 99), (255, 189, 144), (246, 151, 201), (209, 139, 255)


def rgb565(rgb):
    r, g, b = rgb
    return round(r * 31 / 255) << 11 | round(g * 63 / 255) << 5 | round(b * 31 / 255)


def gradient():
    stops = (GOLD, PEACH, ROSE, VIOLET)
    result = []
    for i in range(ROWS):
        # Reach violet once, then travel toward gold again rather than jumping.
        turn = 39
        p = i / turn if i <= turn else 1 - (i-turn) / (ROWS-1-turn)
        t = p * (len(stops)-1)
        j = min(int(t), len(stops)-2)
        rgb = [a + (b-a)*(t-j) for a,b in zip(stops[j],stops[j+1])]
        color = rgb565(rgb)
        if result and color == result[-1]:
            candidates = [color+32, color-32, color+1, color-1]
            color = min((c for c in candidates if 0<c<65536 and c!=result[-1]),
                        key=lambda c: sum((a-b)**2 for a,b in zip(rgb, (
                            (c>>11)*255/31, ((c>>5)&63)*255/63, (c&31)*255/31))))
        result.append(color)
    assert all(a!=b for a,b in zip(result,result[1:]))
    return result


def tmux(*args):
    return subprocess.check_output(("/usr/bin/tmux", "-L", "chop-lab", *args),
                                   text=True, stderr=subprocess.DEVNULL, timeout=1).splitlines()


def permitted():
    if VT.read_text().strip() != "tty8":
        return False
    client = tmux("list-clients", "-F", "#{client_tty}|#{client_session}|#{window_name}|#{client_width}|#{client_height}")
    if "/dev/tty8|lab|CHOP-LAB|240|67" not in client:
        return False
    panes = tmux("list-panes", "-t", "lab:0", "-F",
                 "#{pane_title}|#{pane_left}|#{pane_top}|#{pane_width}|#{pane_height}|#{pane_in_mode}|#{pane_dead}|#{window_zoomed_flag}|#{pane_start_command}")
    return any(line.startswith("WORKBENCH|0|1|153|66|0|0|0|")
               and "log-gradient.py" in line and "--console" in line for line in panes)


def main():
    inks = frozenset(gradient()) | FALLBACK
    plan = Path(__file__).with_name('.workbench-color-plan.json')
    expected = {"name":"vc4drmfb", "virtual_size":"1920,1080",
                "bits_per_pixel":"16", "stride":"3840", "pan":"0,0"}
    last = {}
    while True:
        try:
            if not permitted() or any((FB/k).read_text().strip() != v for k,v in expected.items()):
                last.clear()
                time.sleep(.6)
                continue
            state = json.loads(plan.read_text())
            targets = state["targets"]
            if state["size"] != [COLS, ROWS] or len(targets) != ROWS or any(
                    c is not None and c not in inks for c in targets):
                time.sleep(.3)
                continue
            with open("/dev/fb0","r+b",buffering=0) as fd, \
                    mmap.mmap(fd.fileno(), STRIDE*HEIGHT) as fb:
                view = memoryview(fb).cast("H")
                try:
                    for row,target in enumerate(targets):
                        if target is None:
                            continue
                        if VT.read_text().strip() != "tty8":
                            break
                        for y in range(TOP+row*16, TOP+(row+1)*16):
                            x = y*WIDTH
                            span = view[x:x+COLS*8]
                            try:
                                before = span.tobytes()
                                if (target,before) != last.get(y):
                                    for index,p in enumerate(span):
                                        if p != target and p in inks and span[index] == p:
                                            span[index] = target
                                    last[y] = (target,span.tobytes())
                            finally:
                                span.release()
                finally:
                    view.release()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            last.clear()
        time.sleep(.15)


if __name__ == "__main__":
    main()
