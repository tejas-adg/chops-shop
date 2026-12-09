# The Shop Wakes Up

The first thing the graphical Shop shows is Chop, already going about his day. The iris opens onto his room and the starfield. Then the instruments return from bottom left to top right: artwork first, characters scrambling into readable text next, and divider lines last. The original ASCII intro is a separate part of the home Pi boot; this release does not replace or install it.

## One compositor, two directions

[`Opening`](../gui/shop_hello.py) samples the existing close timeline at `MIN_RELEASE + CLOSE - elapsed`, clamped to its nominal 24.35-second interval. It uses a virtual release at time zero rather than listening for a power event. The divider, ink, art, and iris calculations stay shared with [the shutdown sequence](shutdown-animation.md). The immediate shutdown acknowledgement dim stays shutdown-only. Cairo captures the static planes in memory; GTK blocks normal input and hides the separate Chop overlay while the iris masks the scene. Chop and the stars keep advancing on their own clocks. Ordinary input and drawing return at the end. An actual shutdown request takes priority.

## Where Chop starts

The live scene can enter during an ambient beat or an eligible patrol stride. The scheduler retains the rest of that beat, the room state, and the remainder of the route, rather than selecting a disconnected pose. Seeded tests cover valid initial states and continuity. Scripted demos still start where they always did.

## Verify without a reboot

In a graphical session, run `sh ./run-shop --startup-smoke`. It runs offline and makes no power request. On a test host with Cage you can use a disposable Wayland session instead:

```sh
runtime=$(mktemp -d)
cache=$(mktemp -d)
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET XDG_RUNTIME_DIR="$runtime" \
  XDG_CACHE_HOME="$cache" GDK_BACKEND=wayland GTK_A11Y=none GSK_RENDERER=cairo \
  WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman \
  timeout 40s dbus-run-session -- cage -- sh ./run-shop --startup-smoke
```

A passing run prints `OPENING_SMOKE_OK` after the reversing planes, live Chop, and the restored standard overlay have rendered. Set `CHOP_SKIP_OPENING=1` to bypass the opening on a normal launch. The home Pi was also tested with a real warm reboot: the ASCII intro finished before the dashboard service started and the Shop returned without restoring old Workbench entries. That test did not install or change system services.
