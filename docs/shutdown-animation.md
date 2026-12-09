# The Last Light in the Shop

**Engineering field note · December 2026 · verified on the home Raspberry Pi**

> The screen should acknowledge the request right away. It should not look dead while Linux is still working. And when the room goes dark, let Chop finish whatever he was doing.

That was the brief from A.M. Tejas. The shutdown animation runs for roughly 25 seconds: long enough to read as a deliberate goodbye, inside the requested 20–30 second range. It ends around the live dog rather than cutting to a canned pose. The home deployment described here followed `v1.0.2`. The original v1.0.2 tag is unchanged. V1.0.3 carries a portable implementation of the renderer and the opt-in power bridge, not the home Pi provisioning or data. The timeline and test history below describe the home deployment.

## What the viewer sees

1. **Acknowledgment.** A short, 15% composited dim begins at the next draw. It eases away, leaving the background's original color. This is not an HDMI, backlight, or brightness-setting change. Chop's layer is painted after the dim and retains its own lighting.
2. **The diagonal sweep.** Divider strokes taper first. At the same screen location, letters scramble in place and dissolve. Then the art fades behind them. The wave starts in the top right and travels toward the bottom left. Each location has its own little sequence; the whole screen doesn't have to finish one layer before the next layer begins to clear.
3. **What survives the wipe.** The shared stars are still twinkling, the violet field is still there, and Chop's room still runs its live scene. The dog can move, look, play, or sleep. Shutdown doesn't ask him to hit a mark.
4. **The iris.** A feathered black vignette starts open and centered on the screen. As it contracts, its center moves to Chop's current focus point and then follows it. The opening pauses there for roughly one second before closing to black. We widened the final opening without moving its center, shifting the dog, or changing the timing. In a controlled render at 1920×1072 logical pixels, the geometric radius changed from **81 to 96 px**; a white test card measured **130 to 160 px** across at a half-intensity threshold. The two widths describe different things: one is the mask's outer geometry, the other the visible bright interior through the feather.

## The first frame is the receipt

On the home Raspberry Pi 5, a tap of the board button produced a short power-key event and logind requested a power-off. Chop's Shop did not listen to the button directly: it received the same `PrepareForShutdown(true)` signal used for an orderly software reboot. Tejas saw the screen dim as soon as he tapped, before the diagonal wipe read as motion.

The dim is a composited black overlay at 15% opacity on the instruments and backdrop. On the renderer's clock it holds through 0.12 s, then eases away over 0.48 s. Chop is painted afterward, so the room keeps its own lighting. Nothing changes the panel brightness or HDMI mode. These numbers describe the animation, not measured switch-to-photon latency. The GUI opening does not replay the dim: its job is to acknowledge a shutdown request, not decorate a transition.

## Render path: how we take the scene apart

The regular GTK app still paints through Cairo under Cage/Wayland. The transition doesn't record the desktop, OCR a screenshot, or submit frames to another process. It makes a one-time, in-memory capture of the visible drawing operations, with separate planes for **rules**, **glyphs**, and **art**. It leaves the backdrop, stars, and live Corner out of that snapshot. The final compositor order is background → live stars → surviving rule and art pixels → surviving glyphs → acknowledgment dim → live Corner → iris. The app takes care to rebuild cached layers for capture and puts the ordinary layer references back afterward; the transition isn't a replacement for the normal renderer.

A Cairo-context adapter intercepts `show_text()`. It records the string, position, color, scaled font, transformation matrix, and clipping information, including offsets for cached panel surfaces. It still advances the text point as Cairo would. That matters when a renderer draws several runs or uses a transform: a string moved into a different coordinate system must not jump or turn into a different font at shutdown. The market chart cache had to let its labels be captured separately; otherwise those labels would disappear with the art instead of scrambling with the rest of the ink. The capture is of the **visible frame**, not an export of the notebook.

For logical width `W` and height `H`, with origin at top left, the normalized arrival coordinate is:

```text
phase(x, y) = clamp(((1 - x/W) + y/H) / 2, 0, 1)
local_age   = elapsed - layer_offset - 16.20 s * phase(x, y)
```

The top-right corner evaluates to zero; the bottom-left corner evaluates to one. Using normalized coordinates keeps the direction consistent regardless of the screen's aspect ratio. The divider and art planes use a linear Cairo alpha mask aligned to that diagonal, with a sampled smoothstep across its soft edge. Glyphs ahead of the front paint normally. At the front, fixed-width cells select from a small, deterministic set of replacement characters, changing about eight times a second. Whitespace stays empty; each glyph fades with local age. No typing effect, layout recomputation, or random string allocation is needed outside the active band. The soft iris is a radial alpha gradient, separate from the wipe. It uses the live scene's focus coordinate, transformed with the same scale and letterbox offsets as the rest of the canvas.

| Cue | Confirmed final settings |
| --- | --- |
| Wipe travel across the diagonal | 16.20 s |
| Divider mask | 0.08 s local offset; 0.27 s fade band |
| Glyph changes | 0.48 s local offset; 1.75 s dissolve window |
| Art mask | 2.41 s local offset, 0.18 s behind the end of the glyph window at each point; 1.32 s fade band |
| Iris starts / settles around live Chop | 20.00 s / 22.35 s |
| Earliest final close / close duration | 23.35 s / 1.00 s |
| Feed deadline / OS maximum delay | 24.80 s / 28 s on the home Pi |

The nominal black frame is at **24.35 s**; a late feed can move the start of the final close toward the deadline. The visible runtime and the time until the next boot are different measurements. Linux still needs time after the black frame to complete the actual reboot.

## Power path: why this is not a kernel animation

The kernel is not changed. The shop's power bridge connects to `org.freedesktop.login1` on the system D-Bus, listens for `PrepareForShutdown`, and acquires a **shutdown delay inhibitor** through `Inhibit`. The lock is a file descriptor, not a background sleep command. While an idle app holds it, no shutdown is running; when a proper power request arrives, logind gives the app a bounded window to finish. In the successful privileged test path, the caller explicitly requested that [logind honor inhibitors for root callers](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html), rather than assuming every privileged reboot entry point honors them. No GUI privilege change is needed.

On preparation, the GTK main loop starts the visual transition and prevents new feed refreshes from starting. In-flight refresh work can finish in parallel. Readiness is polled without waiting on network calls in GTK. If a feed takes longer than the deadline, the iris closes anyway. After GTK draws repeated black frames, a callback outside the draw releases the inhibitor FD so logind can resume the normal shutdown. Cancellation resets the visual state, resumes feed scheduling, and reacquires the lock. If the app crashes, its descriptor closes; if it hangs, [logind's maximum delay](https://www.freedesktop.org/software/systemd/man/latest/logind.conf.html#InhibitDelayMaxSec=) is the outer boundary. Emergency or forced paths, power loss, or early compositor failure aren't animation guarantees.

The approved mechanism deliberately keeps the compositor and its seat alive until the last frame. Other logind-aware preparation may overlap, but **final system teardown is not complete when the iris closes**. Once the graphics session and display have been torn down, there is no GTK surface left to paint. The animation is not evidence that disks are already unmounted or that power can be pulled. The boot intro remains a separate stage when the Pi returns.

## The hiccup: a rehearsal is not a reboot

- **The short cut worked in isolation.** The first GTK/D-Bus rehearsal reached black and handed off in **4.63 s**, within the original **5 s** logind budget. Tejas wanted a much less abrupt 20–30-second exit.
- **The first long design released the lock early.** It gave logind the go-ahead after the initial dim, then tried to keep graphics alive later with an ordered systemd stop hook. In a headless rehearsal, that simulated handoff went black at about **24.5 s**. This proved the phase logic and synthetic handshakes could work. It did not prove how the real display seat would behave during a shutdown transaction.
- **Two real-world failures were different.** One explicit client-side reboot check refused to proceed while the kiosk user was signed in; it did not reboot. A subsequent normal power-service call did reboot the Pi, but the viewer saw it go straight to black. There was no completed black-frame receipt from the late-stop path. Those facts do not isolate the exact service or seat event that took away the display, and the two successful changes were tested together rather than independently.
- **The correction moved the handoff earlier in the shutdown lifecycle, not earlier in the animation.** We removed the dependence on the late stop hook, gave logind a bounded **28-second** delay, kept the descriptor until the last frame instead of releasing it after the dim, and used the explicit inhibitor-respecting privileged request. The Shop does its own prep under the animation; Linux performs final teardown after the hold is released.

## Try the farewell without restarting

```sh
CHOP_OFFLINE=1 sh ./run-shop --preview-shutdown
```

Run from a terminal in a working GTK/Wayland session. The preview fades to black and returns to the dashboard; it does not request power-off, reboot, or a logind inhibitor. Start in a clean private cache if you are making a demonstration. If sharing images, use fictional Workbench, calendar, and market data. For an exit-on-success GTK check, use `--shutdown-smoke` under an isolated compositor. A true reboot test is separate.

The ordinary launcher does not take a power lock. The opt-in `CHOP_ENABLE_SHUTDOWN_ANIMATION=1` lets the client request a shutdown delay from logind. A default five-second allowance cannot fit this full cut. See [deployment and rollback](deployment.md#optional-opt-in-to-the-shutdown-animation) before enabling the OS handoff.

### Isolated tests in the portable release

From the checkout using the distribution's Python:

```sh
/usr/bin/python3 -B -m unittest discover -s gui -p 'test_*.py'
dbus-run-session -- sh -c 'DBUS_SYSTEM_BUS_ADDRESS="$DBUS_SESSION_BUS_ADDRESS" /usr/bin/python3 -B ./gui/power_lifecycle_integration.py'
```

The second command creates a throwaway bus and puts a fake logind on it, with a real pipe descriptor standing in for the inhibitor. The test refuses to run without the isolated-bus environment. It sends preparation/cancellation signals, checks that the FD remains open until black, exercises the readiness timeout, then checks reacquisition. It never asks the host to reboot. For native GTK, use the [headless Cage environment from the wiki](https://github.com/tejas-adg/chops-shop/wiki/GTK-Smoke-Tests), substitute `--shutdown-smoke` for `--smoke`, and allow at least 35 seconds for the process. The shutdown smoke exercises the full visual clock with no system power request.



## How we verified the locked cut

The portable v1.0.3 candidate passed **14 unit tests**, the private D-Bus lifecycle check, the offline PNG render, and both the ordinary GTK and shutdown smoke checks on Raspberry Pi OS. The portable closing renderer uses the identical timing and composition code from the approved home build (with only trailing whitespace normalized for Git). The real reboot and encore were verified on the home kiosk, not by installing this portable release over it.

| Test | What it established | What it did not establish |
| --- | --- | --- |
| Four Cairo/phase tests | Direction, phase order, the minimum iris hold, a clipped/transformed text run, masking and final black | Live HDMI or power behavior |
| Private D-Bus lifecycle test | Delay-FD acquisition and release, readiness, timeout, and cancellation/rearm without touching live power | Actual system shutdown ordering |
| Mantel rehearsal | Real compositor produced the dim, wipe, iris and return to the home screen without changing the boot ID | Real reboot or physical panel power draw |
| Final iris comparison | The aperture grew while its center and end time stayed fixed | Exact monitor luminance |
| Actual reboot and encore | A fading Solar Instrument crop on the old boot and an automatically repainted Shop under a new boot ID; Tejas confirmed the final cut from the actual display | A frame-exact recording of every stage or an independent per-service shutdown timeline |

For future troubleshooting, start with a no-power preview, then verify the delay lock and its limit, then test one real reboot with someone watching the display. Distinguish a **request that was refused** from a **reboot that completed without animation**. A changed boot ID verifies reboot, not aesthetics; fading pixels plus the returning dashboard is stronger evidence. The [GTK smoke-test guide](https://github.com/tejas-adg/chops-shop/wiki/GTK-Smoke-Tests) explains the narrower guarantee provided by the public smoke test.

The live Workbench is RAM-only on this deployment. Its temporary test contents cleared on reboot as intended. No messages, framebuffer captures of private panes, service credentials, or system-specific files were published with this note.

**Creative direction:** A.M. Tejas, who asked for a proper goodbye and gave Chop a little more room in the final frame. **Engineering and documentation:** Chop Dot.
