# Chop Comes Home

**v2.X.3 (preview)** brings Chop’s Corner to labwc. Start the preview to see Chop midway through an outing under the violet sky. The bowl, lamp, radio, plant, shade and ball remember what happened as he moves from one activity to the next.

The C++17 client paints the room and the [native Sky](../sky/README.md) together with GTK 4 and Cairo. GTK4 Layer Shell places them on the background. Upstream labwc runs separately. Both the classic twinkle and custom `sky1` worlds work.

This is a visual preview. It adds no mouse actions, focus controls, popup, audio playback or power management. The [v1 launcher](../../run-shop) and the released version stay unchanged. **v2.X.3** is a preview label. The Sky source is included in this checkout, so no extra branch or download is required.

## Build, test and run

Use a C++17 compiler, a C compiler, CMake 3.16 or later, pkg-config, GTK 4 with Wayland, GTK4 Layer Shell, GLib and GIO, Cairo, Wayland client headers, `wayland-scanner` and Wayland protocols. The nested preview uses Bash, upstream labwc and wlr-randr. The build, native tests and preview run without Python.

On Ubuntu 26.04 the relevant packages are `build-essential cmake pkgconf libgtk-4-dev libgtk4-layer-shell-dev libglib2.0-dev libcairo2-dev libwayland-dev libwayland-bin wayland-protocols labwc wlr-randr`.

Run these commands from the repository root as a regular user. The build and install stay in a temporary directory. The default tests need no running desktop or network.

```sh
export CORNER_BUILD="$(mktemp -d)"
cmake -S native/corner -B "$CORNER_BUILD/build" -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX="$CORNER_BUILD/local"
cmake --build "$CORNER_BUILD/build" --parallel 2
(cd "$CORNER_BUILD/build" && ctest --output-on-failure)
cmake --install "$CORNER_BUILD/build"
export PATH="$CORNER_BUILD/local/bin:$PATH"
```

From the same terminal in a Wayland desktop, run the following command to open the classic violet preview.

```sh
native/corner/preview-nested
```

The launcher starts a separate labwc process with a temporary profile and private socket. It requests 1920 × 1080 at scale 1. Press Ctrl+C in the terminal to close the preview and remove its temporary profile.

Try these alternatives one at a time. The first uses a custom Sky. The others replay a ball rescue, two lamp visits in the same room, and the optional entrance.

```sh
native/corner/preview-nested --world sky1-1729-160-145
native/corner/preview-nested --dev-case splash --dev-corner-seed 42
native/corner/preview-nested --dev-case 42,42 --dev-corner-seed 42
native/corner/preview-nested --dev-case arrival --dev-corner-seed 13
```

### Why the nested window stays opaque

The launcher sets `WLR_SCENE_DISABLE_DIRECT_SCANOUT=1` only for the nested Wayland compositor. This keeps the host from reading a shared app buffer as GTK clears it for reuse. The [Chop Comes Home chapter](https://github.com/tejas-adg/chops-shop/wiki/v2-Progress-Chop-Comes-Home) describes the wallpaper flashes, the comparison and the limits of the timing evidence. Busy VMs can still miss animation frames.

On an existing labwc desktop, running `chops-shop-corner` directly creates the background there. It leaves that compositor’s settings alone. For a private, display-free run, pass `--headless` as the launcher’s first argument and use a writable `XDG_RUNTIME_DIR`. That path also leaves the nested-window workaround off.

## Check the nested compositor

The optional `corner-presentation` test starts the regular launcher under a private headless labwc. It checks the output mode, the scope of the buffer workaround and presentation replies for a repeated time, resets and transitions. It runs without a connection to your desktop or a screen recorder. It requires Bash, labwc and wlr-randr.

```sh
cmake -S native/corner -B "$CORNER_BUILD/build" -DCORNER_COMPOSITOR_TEST=ON
cmake --build "$CORNER_BUILD/build" --parallel 2
(cd "$CORNER_BUILD/build" && ctest --output-on-failure -R '^corner-presentation$')
```

The normal launcher lets wlroots select a renderer. On a software-only parent without a DRM device, use `WLR_RENDERER=pixman` for the nested preview. GTK uses Cairo by default. For the full offscreen raster suite and optional regeneration of fixtures from v1.1.2, see the [animation state matrix](ANIMATION.md#regression-commands).

## Reproduce a frame

```sh
chops-shop-corner --dev-case splash --dev-corner-seed 42 \
  --dev-time-us 6280000 --dev-png "$CORNER_BUILD/splash.png"
```

This is an offscreen 1920 × 1080 PNG. An existing output file is never replaced. `--dev-size WxH` is available for export. `--world` uses the existing `sky1` format. With no world argument the classic seed is 514929. A Corner seed is independent of the Sky seed.

## Test controls

Start `native/corner/preview-nested --headless --dev-control` on a dedicated test runtime. Wait for `ready`, then send one command at a time. Each accepted paint replies after presentation feedback. Wait for that reply before sending the next line.

| Command | Result |
| --- | --- |
| `reset splash 42` | A fresh room at elapsed zero with an observed reset ID |
| `frame 6280000` | The ball in the water and Chop reacting |
| `frame 11280000` | Carrying the retrieved ball |
| `frame 24000000` | Quiet after the rescue |
| `reset 42 42` | A new trial with a lamp switch |
| `frame 13446849` then `frame 13446851` | The two sides of the light change |
| `reset` | Repeat the current setup from zero |
| `quit` | Close the client |

An elapsed time is an integer number of microseconds, nondecreasing until reset. The developer horizon is seven days to bound the work of a single jump. The live clock has no such limit. In stepping and export mode the Sky also samples the selected elapsed time relative to its reference epoch. In live mode the room uses monotonic elapsed time and the Sky samples UTC on its own refresh interval.

Test setups are `ambient`, `scheduled`, `arrival`, `splash`, `patrol`, `furniture`, `nap`, `room`, `play` and one to 64 comma-separated ordinary [route IDs](routes.tsv) from 0 through 899. Scripts pass the same room back to the automatic scheduler. The default developer seed is 42. The unconfigured live preview chooses its own uint32 seed.

For the radio screen alone, append `bands` and 48 synthetic levels in [0,1] or `pulse` and an elapsed microsecond value to a frame command. The pulse changes the display pixels only. A plain frame uses silent input and normal power. Invalid commands return `rejected` without advancing the room. A discarded presentation, a missing timestamp or a missing Wayland presentation protocol fails control mode. A command number is separate from the compositor’s frame sequence, which can be zero on headless outputs.

See the [animation state matrix](ANIMATION.md) for exact coverage, limits and release provenance.
