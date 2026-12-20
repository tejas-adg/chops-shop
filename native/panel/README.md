# Desktop Panel · v2.X.4 (preview)

A pixel star sits at the center of the screen between the date and the local time. The two small sections at the outer corners leave the sky open between them. Each section is a separate GTK 4 Layer Shell surface. All three stay visible, let clicks pass through, take no keyboard focus and reserve no screen space.

This checkout includes the [Sky](../sky/README.md) and [Chop’s Corner](../corner/README.md) sources. The panel preview builds separately from the v1 app and opens in a nested labwc window. It leaves your desktop, startup settings and existing launchers alone. **v2.X.4** is a preview label only. The released application remains v1.1.2.

## Build and run

Use a C++17 compiler, a C compiler, CMake 3.16 or later, pkg-config, GTK 4.12 or later with Wayland, GTK4 Layer Shell, GLib and GIO, Cairo, Wayland client headers, `wayland-scanner` and Wayland protocols. The launcher uses Bash, labwc and wlr-randr. The panel uses Noto Sans with tabular digits and falls back to the system sans-serif font.

On Ubuntu 26.04 the relevant packages are `build-essential cmake pkgconf libgtk-4-dev libgtk4-layer-shell-dev libglib2.0-dev libcairo2-dev libwayland-dev libwayland-bin wayland-protocols labwc wlr-randr fonts-noto-core`.

From the repository root, run these commands as a regular user. The build and install stay in a temporary directory. The default tests need no display or network connection.

```sh
export PANEL_BUILD="$(mktemp -d)"
cmake -S native/panel -B "$PANEL_BUILD/build" -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX="$PANEL_BUILD/local"
cmake --build "$PANEL_BUILD/build" --parallel 2
(cd "$PANEL_BUILD/build" && ctest --output-on-failure)
cmake --install "$PANEL_BUILD/build"
export PATH="$PANEL_BUILD/local/bin:$PATH"
```

In the same terminal in a Wayland desktop, launch the preview.

```sh
native/panel/preview-nested
```

The [panel launcher](preview-nested) uses the [Corner launcher](../corner/preview-nested) to start the classic wallpaper on a private labwc output at 1920 × 1080, scale 1. It then attaches the panel to that same disposable socket. Press **Ctrl+C** in the terminal to close both clients and the nested compositor. The temporary session has its own profile and isolated session buses. The desktop menu belongs to labwc.

For a display-free run, use `native/panel/preview-nested --headless` with a writable `XDG_RUNTIME_DIR`. Append `--still` to either command to hold the wallpaper on the ball rescue while the clock continues to run. On a software-only Wayland parent without a DRM device, run `WLR_RENDERER=pixman native/panel/preview-nested`.

## What the readings mean

| Section | Preview behavior |
| --- | --- |
| Left | “No background apps” describes the empty tray. The panel does not enumerate processes or host app icons. |
| Center | The local clock updates each minute in the form `07:03 PM`. Equal label widths and an eight-character minimum keep the star centered through hour changes. |
| Right | The first GDK monitor supplies the display height and refresh rate. The battery is illustrative. The network glyph reports local route availability. |

The display icon shows the [logical height](https://docs.gtk.org/gdk4/method.Monitor.get_geometry.html), such as `1080` at 1920 × 1080 or `720` at 1280 × 720 with scale 1. The GTK accessible label gives both dimensions. The [advertised output rate](https://docs.gtk.org/gdk4/method.Monitor.get_refresh_rate.html) preserves fractional hertz. A dash marks an unavailable reading. A nested output can show `— Hz` even when the physical monitor has a known refresh rate.

The battery always shows **80%** with four of five cells filled. Its accessible label identifies the fixed preview value. The panel makes no power queries.

The network glyph follows [GIO network availability](https://docs.gtk.org/gio/method.NetworkMonitor.get_network_available.html). Linked nodes mean a default route is available, a cross means none, and a question mark means the monitor is unavailable or using GIO’s optimistic base fallback. The panel makes no active probes and reports neither internet reachability nor connection speed.

## Verify the preview

The default tests cover clock boundaries, display and network fallbacks, the fixed battery and the existing Corner tests. For the optional compositor checks, also install Python 3, Pillow and grim (`python3 python3-pil grim` on Ubuntu). Run the following in the same shell after the build above.

```sh
cmake -S native/panel -B "$PANEL_BUILD/build" \
      -DPANEL_COMPOSITOR_TEST=ON -DCORNER_COMPOSITOR_TEST=ON
cmake --build "$PANEL_BUILD/build" --parallel 2
(cd "$PANEL_BUILD/build" && ctest --output-on-failure)
```

The panel test starts a private headless parent, exercises the ordinary nested launcher and checks the live and held desktop at 1920 × 1080 and 1280 × 720. It checks edge contact, the mirrored corners, the centered star, the battery fill and the space between sections. It compares pixels outside the sections with Corner’s offscreen render. It also checks refresh changes at 59.94 and 60 Hz and GTK label properties with the test accessibility backend. The launcher disables the host accessibility bridge.

To observe a real minute change and keep private captures in a new directory, run the installed clients through the same launcher.

```sh
python3 -B native/panel/tests/preview.py --minute --out "$PANEL_BUILD/observations"
```

## Deferred work

App launching, shortcuts, tray integration, settings, auto-hide, fades and edge reveal are deferred. A future public tray can display user-selected [StatusNotifierItem](https://specifications.freedesktop.org/status-notifier-item/0.1/basic-design.html) data from separate processes without loading third-party code. The center and right are reserved for system components. Additional desktop widgets remain opt-in.
