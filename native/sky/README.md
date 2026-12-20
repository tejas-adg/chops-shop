# Two Skies, One Room

**v2.X.1 (preview)** · A native Wayland background for Chop’s Shop

Start with the familiar violet sky, or give someone a whole moving sky in a
message. Try `sky1-1729-160-145`. At half a second a dot glows at pixel
`(508, 209)`. At two seconds it has drifted three pixels left and grown a
cross. Those coordinates start at the top left of a 1920×1080 output at 1×.

This preview draws the sky alone. The clear lower-left space belongs to
Chop’s Corner. Application windows stay above the background and keep their
own focus. The existing `run-shop` launcher still starts the full v1 app.
The preview label is separate from the `sky1` world format and the
[v1.1.2 release](https://github.com/tejas-adg/chops-shop/releases/tag/v1.1.2).

## Build and test

Use a C++17 compiler, a C compiler, CMake 3.16+, pkg-config, GTK 4 with
Wayland, GTK4 Layer Shell, GLib/GIO, Cairo, Wayland client headers,
`wayland-scanner` and the Wayland protocols. On Ubuntu 26.04 the build
packages are `build-essential cmake pkgconf libgtk-4-dev libgtk4-layer-shell-dev libglib2.0-dev libcairo2-dev libwayland-dev libwayland-bin wayland-protocols`.
The nested demo also uses `labwc` and `wlr-randr`. The native build,
tests and runtime need no Python.

From the repository root, run these commands in one terminal as a regular
user. The install goes into a fresh temporary directory. The four CTest
suites run without a display, external fixtures or a network connection.

```sh
export SKY_BUILD="$(mktemp -d)"
cmake -S native/sky -B "$SKY_BUILD" -DCMAKE_BUILD_TYPE=Release
cmake --build "$SKY_BUILD" --parallel 2
(cd "$SKY_BUILD" && ctest --output-on-failure)
cmake --install "$SKY_BUILD" --prefix "$SKY_BUILD/install"
export PATH="$SKY_BUILD/install/bin:$PATH"
```

The tests check layout, color, animation, resets, restart behavior and
versioned codes. Pixel checks use tightly packed RGB channels. Classic
expectations come from the [v1 painter](../../gui/shared_stars.py) with the
[original catalog](../../core/orbits.py). The custom examples pin the
offscreen output of `sky1`. Compare with the same size, scale, clock,
renderer and math library. The reference build used Cairo 1.18.4 on x86-64.

## Open a sky

Inside GNOME on Wayland, try one line at a time. Press Ctrl+C in the
terminal between runs. The helper starts upstream labwc on a private
socket with a temporary profile. It checks the nested output at 1920×1080,
1× and leaves the outer desktop alone. It expects a single `WL-1` output.
The tested combination used labwc 0.9.3, wlr-randr 0.4.1, GSK Cairo and GLES2.

```sh
native/sky/preview-nested
native/sky/preview-nested --world sky1-1729-160-145
```

On an existing labwc session, use `chops-shop-sky` directly with the same
options. A live view needs a Wayland compositor supporting Layer Shell.

| World | Code to pass to `--world` |
| --- | --- |
| Classic, also the no-option default | `sky1-classic-514929` |
| Custom with the usual spread | `sky1-1729-100-100` |
| Quiet | `sky1-1729-60-40` |
| Lively | `sky1-1729-160-145` |
| The [tile study](https://github.com/tejas-adg/chops-shop/wiki/v2-Progress-Two-Skies-One-Room#could-a-custom-seed-find-the-original) example | `sky1-3856205626158340977-100-100` |

## Share a world or one twinkle

A live custom launch prints its code. For a surprise without opening a
window, run `chops-shop-sky --seed random --print-world`.
The first two commands below print the classic and lively codes. The next
two write opaque 1920×1080 PNGs at the same logical instant.
Use new filenames for another run.

```sh
chops-shop-sky --print-world
chops-shop-sky --seed 1729 --density 160 --variation 145 --print-world
chops-shop-sky --dev-time-us 2000000 --dev-png "$SKY_BUILD/classic.png"
chops-shop-sky --world sky1-1729-160-145 --dev-time-us 2000000 --dev-png "$SKY_BUILD/lively.png"
```

Copy the whole code as text. A custom code has the form
`sky1-SEED-DENSITY-VARIATION`. Use unsigned decimal digits with no leading
zeroes except zero itself. Choose a complete code or supply separate options.

- `--seed` accepts 0 through 18446744073709551615 or `random` to choose once.
- `--density` is an integer percentage from 0 through 200. Zero clears the
  sky, 100 places 976 stars before clipping and 200 doubles that count.
- `--variation` uses the same range. Zero holds the stars in place at a
  common size and pulse rate with individual phases. Higher settings
  spread out sizes and rhythms. Sway amplitude stops growing at 100.

Any of those flags selects a custom world. Missing values default to seed
514929 and 100 for each percentage. Even `--seed 514929` is custom.
`--dev-seed N` selects a classic layout with an unsigned 32-bit seed.

A code carries the arrangement and motion. Each live process follows UTC.
To share a specific instant, send the time separately. `--dev-time-us`
accepts nonnegative integer microseconds since 2000-01-01 12:00 UTC. The
painter samples six ticks per second. A 120 ms timer requests live redraws.
`--dev-size 1280x720` with `--dev-png` fits and centers the same field.
Matching pixels across different devices or graphics stacks are unverified.

## Step through a preview

Run `native/sky/preview-nested --dev-control` on a compositor that supplies
monotonic Wayland presentation feedback. Wait for `ready`, then enter one
line at a time and wait for each reply.

```text
reset sky1-1729-160-145
frame 500000
frame 2000000
share
reset sky2-1729-160-145
share
reset classic
quit
```

The two `share` replies should agree. An unsupported revision is rejected
without changing the active sky or time. A plain `reset` replays the current
world from zero. `reset classic` returns to the default. Frame and reset
replies include the applied time, tick and presentation feedback. A direct
PNG receipt only confirms a file write.
