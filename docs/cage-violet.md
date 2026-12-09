# Violet Before the Stars

v1.0.7 addresses the startup frame owned by the Wayland compositor, not the first GTK frame. On the reference Pi the boot console and the Shop already agreed on `#38233C`, but there was a gap: the stock Cage scene showed black before the first client attached a buffer. The optional Cage patch fills that gap with the same opaque violet. The app, pointer settings, power-button handling, shutdown animation and firmware are unchanged.

## Source and scope

The [optional examples](../examples/cage-violet/) target Raspberry Pi OS (Debian 13 / arm64), Cage package `0.3.1-1~bpo13+1+rpt2` and wlroots package `0.20.2-1+rpt5`. The patch is against the **unpacked and distro-patched** Cage source, not a random upstream revision. Obtain the matching source with APT from the Raspberry Pi OS source repository (with a signed `deb-src` entry enabled), for example `apt source cage=0.3.1-1~bpo13+1+rpt2`. The [Raspberry Pi source archive](https://archive.raspberrypi.com/debian/pool/main/c/cage/) also retains the package source files. Follow your distribution's verification procedure before building. The original Cage license accompanies the patch. The public release contains no custom compositor binary or private system state. The normal `run-shop` entry point does not use or install this example.

## What the patch does

- `server.h` adds a scene-owned background rectangle pointer to the compositor state.
- `cage.c` creates a rectangle immediately after the scene root. Its RGB channels are `56/255`, `35/255`, and `60/255`, with alpha 1. It is the first scene child, so later surfaces draw above it. It does not create a Wayland client, add an input device, or change cursor rules.
- `output.c` sizes and positions the rectangle in **logical** coordinates from the bounding box of the output layout whenever the layout changes. It covers all active outputs without a hard-coded 1920×1080 size. An empty layout leaves it with zero extent. Existing view positioning and output management still run.

## Build and verify before opting in

Use a build environment that matches the target distro. Install the matching `libwlroots-0.20-dev` and the source package's build dependencies there, not as a requirement of running the Shop. Set `EXAMPLES` to the absolute path of this checkout's `examples/cage-violet` directory. From the unpacked Cage source:

```sh
patch -p1 --dry-run < "$EXAMPLES/violet-background.patch"
patch -p1 < "$EXAMPLES/violet-background.patch"
meson setup build -Dman-pages=disabled --buildtype=release
meson compile -C build
ldd build/cage
sh "$EXAMPLES/test-first-frame" /usr/bin/cage pixman 000000
sh "$EXAMPLES/test-first-frame" "$PWD/build/cage" pixman 38233c
sh "$EXAMPLES/test-first-frame" "$PWD/build/cage" gles2 38233c
```

The test needs `grim`, Python 3, and the named renderer. It launches Cage in a separate headless Wayland runtime with a sleeping child that never draws, then checks every RGB pixel from the compositor. It does not take a screenshot of an existing desktop or cycle power. On the reference Pi, the stock comparator was entirely black; both patched renderers returned exact violet across 1280×720. The installed launcher passed the GLES2 comparison, the Shop passed its separate GTK startup smoke test, and the owner reported a smooth power-button cycle on the physical display. The running process after that cycle was the patched Cage.

## Optional kiosk integration and rollback

Only for an existing dedicated kiosk service. Leave `/usr/bin/cage` untouched. Install the tested binary as root-owned, executable `/usr/local/libexec/chop-shop-cage-violet` and the supplied launcher as root-owned, executable `/usr/local/libexec/chop-shop-cage`. The launcher passes arguments through unchanged and uses stock Cage if the exact installed package pair no longer matches or the local binary is absent. It does not catch a crash of the patched binary; retain an independent console or SSH recovery route.

The example drop-in illustrates replacing only `ExecStart`. Substitute the kiosk's actual command and paths while keeping its existing Cage options and app arguments, validate the unit with `systemd-analyze verify`, then reload systemd. The running service is unaffected until its next start. Roll back by moving only this optional drop-in out of the service's drop-in directory, reloading systemd and starting the kiosk at the next planned restart. Keep the distro binary as the recovery path; do not remove it.

The continuous color applies **once Cage owns the display**. A monitor, HDMI link or kernel mode change can still blank it outside a compositor frame; the headless pixel check and one physical display do not establish behavior on every monitor.
