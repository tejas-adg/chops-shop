#!/usr/bin/env python3
"""Black-box test of the panel entry point. No desktop, input simulation or network."""
import argparse
import contextlib
import os
from pathlib import Path
import signal
import subprocess as sp
import tempfile
import time

from PIL import Image, ImageChops


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def until(probe, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = probe()
        if value:
            return value
        time.sleep(.10)
    raise RuntimeError(f"Timed out waiting for {probe.__name__}")


def run(env, *args):
    return sp.run(args, env=env, capture_output=True, text=True,
                  check=True, timeout=15).stdout


@contextlib.contextmanager
def process(log, env, *args, stop=signal.SIGTERM):
    with log.open("w") as stream:
        child = sp.Popen(args, stdin=sp.DEVNULL, stdout=stream, stderr=stream,
                         env=env, start_new_session=True)
        try:
            yield child
            require(child.poll() is None, f"Early exit, see {log}")
        finally:
            if child.poll() is None:
                child.send_signal(stop)
                try:
                    child.wait(timeout=15)
                except sp.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                    raise
            log_text = log.read_text(errors="replace")
            require("CRITICAL" not in log_text and "Gtk-WARNING" not in log_text,
                    f"GTK reported a problem in {log}")


def capture(env, dest):
    run(env, "grim", "-s", "1", str(dest))
    with Image.open(dest) as image:
        return image.convert("RGB")


def boundaries(columns):
    return [i for i, (a, b) in enumerate(zip([0] + columns, columns + [0])) if a != b]


def check_sections(reference, screen):
    require(reference.size == screen.size, "Wrong output size")
    diff = ImageChops.difference(reference, screen)
    columns, _ = diff.getprojection()
    edges = boundaries(columns)
    require(len(edges) == 6, f"Expected three isolated regions, got {edges}")
    boxes = []
    for x, end in zip(edges[::2], edges[1::2]):
        box = diff.crop((x, 0, end, screen.height)).getbbox()
        require(box and (box[1], box[3]) == (0, 36), f"Unexpected extent {box}")
        maximum = 300 if end == screen.width else 270
        require(70 <= end - x <= maximum, f"Unexpected section width {end-x}")
        boxes.append((x, box[1], end, box[3]))
    left, center, right = boxes
    require(left[0] == screen.width - right[2] == 0, "Sides must touch the screen")
    # Every scanline is checked against the separate wallpaper render. At both
    # outside corners the fill runs to the screen edge. The four inside lower
    # corners lose the same three pixels and then six pixels, in mirror pairs.
    for y in range(36):
        cut = 0 if y < 31 else 3 if y < 34 else 6
        expected = [0, left[2] - cut, center[0] + cut, center[2] - cut,
                    right[0] + cut, screen.width]
        changed, _ = diff.crop((0, y, screen.width, y + 1)).getprojection()
        require(boundaries(changed) == expected, f"Wrong edge contour on row {y}")

    # Exposed sides feather into the sky. The outside top corners are solid,
    # with no bright line or transparent seam along the top.
    plum = (40, 27, 48)
    for x in (0, screen.width - 1):
        require(screen.getpixel((x, 0)) == plum, "Outside corner is not flush")
    for start, _, end, _ in boxes:
        for x in range(start + 2, end - 2):
            require(screen.getpixel((x, 0)) == plum, "Unexpected top border")
        for y in (34, 35):
            x = (start + end) // 2
            require(sum(plum) < sum(screen.getpixel((x, y))) < sum(reference.getpixel((x, y))),
                    "Expected a soft lower edge")
    for x, step in ((left[2]-1, -1), (center[0], 1), (center[2]-1, -1), (right[0], 1)):
        edge = [sum(screen.getpixel((x + step*i, 0))) for i in range(3)]
        require(sum(reference.getpixel((x, 0))) > edge[0] > edge[1] > edge[2] == sum(plum),
                "Unexpected highlight or hard edge")
    # Locate the actual separator independently of the panel bounds. The star
    # spans nine double-width pixels with pink tips and a gold center.
    star = [x for x in range(center[0], center[2])
            if screen.getpixel((x, 18)) in ((199, 159, 200), (255, 207, 140))]
    require(len(star) == 18, f"Unexpected separator width: {star}")
    before, after = star[0] - center[0], center[2] - (star[-1] + 1)
    require(before == after, f"Unequal space around the star: {before}, {after}")
    require(star[0] + star[-1] + 1 == screen.width, "Clock star is off center")
    print(f"star centered at x={screen.width // 2}, {before} pixels on each side", flush=True)
    gaps = (center[0] - left[2], right[0] - center[2])
    # The network glyph keeps its outer position. Inspect the battery's
    # four lit cells and the dark fifth cell, then require a separate label.
    label_end = screen.width - 13 - 20 - 15  # padding, network, spacing
    gold, dim = (255, 207, 140), (129, 98, 132)
    fill = [x for x in range(right[0], label_end) if screen.getpixel((x, 18)) == gold]
    require(len(fill) == 8, "Missing or clipped battery fill")
    battery = fill[0] - 4
    for y in range(15, 21):
        cells = [screen.getpixel((x, y)) for x in range(battery + 4, battery + 14)]
        require(cells == [gold] * 8 + [dim] * 2, "Expected four of five cells")
    label_pixels = [x for x in range(battery + 20, label_end + 15)
                    if any(screen.getpixel((x, y)) != plum for y in range(6, 30))]
    require(len(label_pixels) >= 16 and label_pixels[0] >= battery + 25
            and label_pixels[-1] <= label_end, "Battery label missing or crowded")
    extra = label_end - battery + 15
    require(55 <= extra <= 80 and min(gaps[0], gaps[1] + extra) >= screen.width // 2 - 345
            and min(gaps) >= screen.width // 5, f"Section gaps too narrow: {gaps}")
    # Check all pixels outside the three sections, including both gaps and the room.
    for box in boxes:
        diff.paste((0, 0, 0), box)
    require(diff.getbbox() is None, "Wallpaper mismatch outside the sections")
    print(f"sections {boxes}, open gaps {gaps}, 0 RGB differences outside sections", flush=True)
    return boxes


def check_clock(env, out, first, center):
    minute = time.strftime("%I:%M %p")
    second = int(time.strftime("%S"))
    # One wait to the next minute. The held wallpaper and both side sections
    # must stay unchanged. Never alter the system clock or time zone.
    time.sleep(61 - second)
    later = capture(env, out / "minute.png")
    changed = ImageChops.difference(first, later).getbbox()
    require(changed and changed[0] >= center[0] - 40 and changed[2] <= center[2] + 40
            and changed[1] >= center[1] and changed[3] <= center[3],
            f"Unexpected clock update {changed}")
    print(f"local clock {minute} -> {time.strftime('%I:%M %p')}, changed {changed}", flush=True)


def verify(entry, out, check_minute, labels):
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="panel.", dir="/tmp") as tmp:
        root = Path(tmp)
        for name in ("home", "data", "cache", "config/labwc", "tmp"):
            (root / name).mkdir(parents=True)
        env = dict(PATH=os.environ["PATH"], LD_LIBRARY_PATH=os.getenv("LD_LIBRARY_PATH", ""),
                   HOME=str(root / "home"), LANG="C.UTF-8", XDG_RUNTIME_DIR=tmp,
                   XDG_DATA_HOME=str(root / "data"), XDG_CONFIG_HOME=str(root / "config"),
                   XDG_CACHE_HOME=str(root / "cache"), TMPDIR=str(root / "tmp"),
                   DBUS_SESSION_BUS_ADDRESS=f"unix:path={tmp}/no-session",
                   DBUS_SYSTEM_BUS_ADDRESS=f"unix:path={tmp}/no-system",
                   LABWC_UPDATE_ACTIVATION_ENV="0")
        config = root / "config/labwc"
        (config / "rc.xml").write_text(
            "<labwc_config><core><xwaylandPersistence>no</xwaylandPersistence></core></labwc_config>\n")

        def original(size):
            path = out / f"reference-{size}.png"
            run(env, "chops-shop-corner", "--dev-case", "splash", "--dev-corner-seed", "42",
                "--dev-time-us", "6280000", "--dev-size", size, "--dev-png", str(path))
            with Image.open(path) as image:
                return image.convert("RGB")

        reference = original("1920x1080")
        compact = original("1280x720")

        @contextlib.contextmanager
        def preview(tag, *args):
            headless = "--headless" in args
            output = "HEADLESS-1" if headless else "WL-1"
            source = env if headless else dict(env, WAYLAND_DISPLAY="wayland-0")
            log = out / f"{tag}.log"
            stop = signal.SIGTERM if args else signal.SIGINT
            with process(log, source, str(entry), *args, stop=stop) as p:
                def ready():
                    require(p.poll() is None, f"Preview exited, see {log}")
                    return "Private output at " in log.read_text(errors="replace")
                until(ready)
                sockets = list(root.glob("shop-panel.????????/shop-corner.????????/wayland-0"))
                require(len(sockets) == 1 and sockets[0].is_socket(), "No unique private socket")
                nested = dict(env, XDG_RUNTIME_DIR=str(sockets[0].parent), WAYLAND_DISPLAY="wayland-0")
                mode = run(nested, "wlr-randr")
                require(mode.startswith(output + " ") and "1920x1080 px (current)" in mode
                        and "Scale: 1.000000" in mode, mode)
                print(f"{tag}: {output} 1920x1080 scale 1", flush=True)

                def painted():
                    shot = capture(nested, out / f"{tag}.png")
                    # Wait for both independent processes. The lower strip is
                    # occupied by the room, the upper left by the tray.
                    if shot.size == (1920, 1080) and all(shot.getpixel((x, 0)) == (40, 27, 48) for x in (0, 960, 1919)):
                        if len(shot.crop((0, 940, 1224, 1080)).getcolors(65536) or []) > 12:
                            return shot
                yield nested, until(painted)
            require(p.returncode == 128 + stop, f"{tag} failed to stop cleanly ({p.returncode})")
            require(not list(root.glob("shop-panel.*")), f"{tag} left a private runtime behind")

        with preview("headless", "--headless", "--still") as (headless, shot):
            check_sections(reference, shot)
            if labels:
                print(run(dict(headless, GTK_A11Y="test", GDK_BACKEND="wayland"),
                          str(labels), "--labels").strip(), flush=True)
            # Change only the disposable output, leaving its dimensions unchanged.
            # Ensure the rate updates even without a geometry notification.
            previous = shot
            for mode, hz, name in (("1920x1080@59.94Hz", 59.94, "fractional"),
                                   ("1920x1080@60Hz", 60, "whole")):
                run(headless, "wlr-randr", "--output", "HEADLESS-1", "--custom-mode", mode)
                modes = run(headless, "wlr-randr")
                actual = next(line for line in modes.splitlines() if "(current)" in line)
                require(" Hz " in actual and abs(float(actual.split()[-3]) - hz) < .001, actual)

                def rate_changed():
                    frame = capture(headless, out / f"{name}.png")
                    changed = ImageChops.difference(frame, previous)
                    if changed.crop((1620, 0, 1920, 36)).getbbox():
                        return frame
                previous = until(rate_changed)
                print(f"advertised {actual.strip()}", flush=True)
                check_sections(reference, previous)

        parent = dict(env, WLR_BACKENDS="headless", WLR_HEADLESS_OUTPUTS="1", WLR_RENDERER="pixman")
        with process(out / "parent.log", parent, "labwc", "-C", str(config)):
            until(lambda: (root / "wayland-0").is_socket())
            outer = dict(env, WAYLAND_DISPLAY="wayland-0")
            run(outer, "wlr-randr", "--output", "HEADLESS-1", "--custom-mode",
                "1920x1080@60Hz", "--scale", "1")

            def resize(nested, name):
                run(nested, "wlr-randr", "--output", "WL-1", "--custom-mode",
                    "1280x720", "--scale", "1")

                def resized():
                    # The bar and the background present separately after a resize.
                    # Reject the intermediate frame with the old room clipped off.
                    small = capture(nested, out / name)
                    if small.size != compact.size:
                        return
                    if any(small.getpixel((x, 0)) != (40, 27, 48) for x in (0, 640, 1279)):
                        return
                    if len(small.crop((0, 630, 810, 715)).getcolors(65536) or []) > 12:
                        return small
                return until(resized)

            with preview("nested", "--still") as (nested, shot):
                left, center, right = check_sections(reference, shot)
                fixed = shot
                if check_minute:
                    check_clock(nested, out, shot, center)
                reduced = resize(nested, "nested-small.png")
                _, _, small_right = check_sections(compact, reduced)

            # No switches: exercise the same entry point used for a live preview.
            with preview("live") as (nested, shot):
                for x0, y0, x1, y1 in (left, right):
                    box = (x0+8, y0+2, x1-8, y1-3)
                    require(shot.crop(box).tobytes() == fixed.crop(box).tobytes(),
                            "A side section changed in live mode")
                def both_moved():
                    time.sleep(.45)
                    after = capture(nested, out / "live-next.png")
                    changes = ImageChops.difference(shot, after)
                    return (changes.crop((0, 52, 1920, 900)).getbbox()
                            and changes.crop((0, 940, 1224, 1080)).getbbox())
                until(both_moved)
                print("Live Sky and Corner both changed", flush=True)
                small = resize(nested, "resized.png")
                # Compare the display digits, away from the soft edges and
                # the independently changing network icon.
                def digits(image, zone):
                    return image.crop((zone[0]+39, 6, zone[0]+76, 30)).tobytes()
                require(digits(small, small_right) != digits(shot, right), "Stale display size")
                require(digits(small, small_right) == digits(reduced, small_right), "Inconsistent readout")
                print("Resized to 1280x720 with all sections and Corner", flush=True)
        require(not (root / "wayland-0").exists(), "Parent socket left behind")
        print("Private runtimes removed", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--entry", type=Path, default=Path(__file__).resolve().parents[1] / "preview-nested")
    cli.add_argument("--minute", action="store_true", help="Observe a real local minute boundary")
    cli.add_argument("--out", type=Path, help="New directory for screenshots and logs")
    cli.add_argument("--labels", type=Path, help="Optional native GTK accessibility check")
    args = cli.parse_args()
    if args.out:
        verify(args.entry.resolve(), args.out.resolve(), args.minute, args.labels)
    else:
        with tempfile.TemporaryDirectory() as directory:
            verify(args.entry.resolve(), Path(directory) / "captures", args.minute, args.labels)
