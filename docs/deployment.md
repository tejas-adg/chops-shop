# Deploy Chop’s Shop

## Try it first

On Debian-based Raspberry Pi OS, install the [README packages](../README.md#run-it). Use the system Python: Debian’s GTK introspection packages are installed for that interpreter. Quit the graphical preview before running a second one. A fullscreen app started from a desktop terminal can be stopped from that terminal with Ctrl+C (switch back to the terminal first).

For a noninteractive render that does not require a graphical session:

```sh
CHOP_OFFLINE=1 sh ./run-shop --check-render /tmp/chops-shop-v1.png
```

Look for `RENDER_OK` and the two `PIXEL_*_HEADLESS_OK` markers. The PNG is 1920 × 1080. This path tests painting, not compositor startup, interaction, frame pacing, or feed availability. With `CHOP_OFFLINE=1`, no feed workers start. Existing caches can still appear; point `XDG_CACHE_HOME` at an empty private directory for a clean-room capture. Without the flag, the normal feed workers can make outbound requests and update local caches. The graphical smoke test runs in a desktop or kiosk session and exits on success:

```sh
CHOP_EXPECT_PIXEL_SKY=1 CHOP_EXPECT_PIXEL_CORNER=1 sh ./run-shop --smoke
```

## Optional: run as a kiosk on Raspberry Pi OS Lite

Install `cage` with APT. From a **local logged-in text console** on a spare virtual terminal, as the regular user with monitor access, run:

```sh
cage -- sh /absolute/path/to/checkout/run-shop
```

Cage is the Wayland compositor; the Python app is the client. It does not need tmux or a full desktop. A plain SSH session is not a substitute for the logged-in graphical seat. Do not run Cage as root or add broad device permissions to get past a seat error. Keep a regular console available; to stop it, terminate the Cage/app session rather than editing the boot configuration.

For a desktop that supports per-user autostart, [the desktop-entry template](../examples/chops-shop.desktop) is optional. Replace its example paths with real absolute paths (preserve quoting if your path includes spaces), then save it as `~/.config/autostart/chops-shop.desktop`. Remove that one file to stop automatic desktop launches. No per-system service, auto-login, boot partition change, or SSH customization is included. The original home Pi’s ASCII boot animation is separate from this GUI and is not installed by the public launcher.

## Local input, not part of the checkout

The launcher points `CHOP_CORE` at the bundled `core/` by default. To keep local content and helper files outside your checkout, copy `core/` to a private directory and supply its absolute path via `CHOP_CORE`. That directory must contain the five helper scripts as well as any local inputs. Refresh the helper scripts when upgrading the app while preserving your local inputs. To try a fictional example, copy a fixture from [`examples/`](../examples/) into the private directory and rename it to the matching runtime filename below.

| Optional input beside the helper scripts | What it does |
| --- | --- |
| `status.log` | One Workbench entry per line. A line beginning with `[A.M. Tejas] ` is displayed in gold against a pink/violet anchor or lavender against a gold anchor; other lines follow the original gradient. |
| `workbench-history.json` | Optional matched annotation format: object keys are original zero-based physical line numbers; each value is a two-element array of SHA-256 of UTF-8 log text without newline and annotation text. Do not publish it. |
| `calendar-events.json` | Array of event objects with ISO date and title; see the fictional fixture. |
| `reading-notes.json` | Array of local notes; see the fictional fixture. |

## Remote progress

The included [Workbench progress command](workbench-progress.md) works over ordinary SSH into the same account as the desktop. No optional listener or root access is needed for that route.

## Optional feed settings

```sh
CHOP_OFFLINE=1 sh ./run-shop
CHOP_STOCK_SYMBOLS=MSFT,GOOG sh ./run-shop
```

The stock setting is an explicit comma-separated list of uppercase Yahoo Finance symbols. The public default is empty; the crypto trackers do not depend on it. Crypto and the two supported index display names are built in. Other labels use optional name metadata already present in the same quote response; a missing name never prevents the ticker or quote from rendering. Check provider terms before opting in. The setting applies only to the launched process unless you add it to your own session configuration.

Weather, market, closures, and METAR caches are kept below `${XDG_CACHE_HOME:-$HOME/.cache}/chop-shop*`. For a disposable run, set `XDG_CACHE_HOME` to a private scratch directory. You can remove those app-only cache directories after the program exits; your input files and Raspberry Pi OS are independent. Never copy keys, whole home directories, raw Pi backups, or private dashboard content into a public checkout.

Optional flags: `CHOP_ASCII_CORNER=1` and `CHOP_ASCII_SKY=1` select the legacy art within the graphical host. `CHOP_POINTER_DISABLED=1` hides the pointer **in the app**, not OS-wide; leave it unset during a mouse-driven test.

## GUI opening

Normal GUI startup plays the roughly 24-second opening, followed by a 3.2-second handoff into live data. The opening includes the star fade, tracked spotlight, and Chop's arrival. Set `CHOP_SKIP_OPENING=1` to open the full dashboard immediately. In a graphical session, `sh ./run-shop --startup-smoke` runs the opening offline, makes no power requests, and exits after printing `OPENING_SMOKE_OK`. See [A Light to Land In](startup-animation.md) for a disposable Wayland test.

## Optional: opt in to the shutdown animation

First try `CHOP_OFFLINE=1 sh ./run-shop --preview-shutdown` in a graphical session. That is a self-contained preview and never sends a power request. The regular launcher also leaves power integration off.

A kiosk operator who already has working systemd-logind seat management can set `CHOP_ENABLE_SHUTDOWN_ANIMATION=1` in the app's environment. The app runs as the regular user and requests only a **bounded shutdown-delay inhibitor**. It does not initiate a reboot or poweroff itself. Standard authorization and administrator policy still apply to the actual request. Use an orderly power request that respects delay inhibitors; emergency, forced, or immediate paths are not supported animation paths.

The closing sequence hands off at about 27.6 seconds and needs a corresponding logind delay allowance. If you administer a dedicated kiosk, the [optional example](../examples/logind-chop-shutdown.conf) illustrates a drop-in under `/etc/systemd/logind.conf.d/`:

```ini
[Login]
InhibitDelayMaxSec=28s
```

This is a **system-wide** timeout for delay inhibitors, including other clients and sleep operations. Assess the trade-off first; installing or updating Chop's Shop does not create this file. Apply it according to your distribution's logind reload procedure, then verify the effective `InhibitDelayMaxUSec` and use `systemd-inhibit --list` to check that the regular-user app acquired a shutdown delay. If you do not want to alter logind policy, keep the integration off and use the no-power preview. To roll back, remove the app's opt-in and only the drop-in you created, then reload the policy and relaunch the app. No user database, USB disk or kernel needs changing.

Read [The Last Light in the Shop](shutdown-animation.md) for the timing budget, the failed two-stage handoff, and the live test evidence.


## Optional: Afterglow playback and Workbench snapshot

Set `CHOP_AFTERGLOW_AUDIO=1` to let the Afterglow Display react to system playback. It needs a working per-user PulseAudio-compatible server (PulseAudio or PipeWire-Pulse) and `pactl` and `parec` (Debian package `pulseaudio-utils`). It opens only the selected output sink's monitor, never a microphone. Audio is not saved or sent; without a usable monitor, the display rests as a gold pixel.

With the optional logind integration enabled, normal shutdown writes up to 56 visible Workbench rows to one file, `${XDG_STATE_HOME:-$HOME/.local/state}/chop-shop/workbench-visible.json` (mode `0600`). It is replaced, not appended; the next boot can restore those rows before new notes appear. No-power previews do not save notebooks. The regular launcher keeps logind integration and audio capture off unless enabled explicitly. See [The Room Stays Lit](live-handoff.md).
