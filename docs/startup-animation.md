# A Light to Land In

v1.0.5 replaces the opening's reverse iris with a violet continuity frame, living stars, and a falling character under a tracked pool of light. The [v1.0.4 opening](https://github.com/tejas-adg/chops-shop/blob/v1.0.4/docs/startup-animation.md) remains available as its own tagged cut. This version still plays the panel wipe in reverse, but startup no longer calls the shutdown compositor.

## Two handoffs, not one

On the reference Raspberry Pi, the Linux framebuffer console, the ASCII intro, and the boot-log presentation run before the GTK app. The OLED/LCD output is owned first by the console and then by Cage/Wayland. Both the home console and the first GTK frame use plum `#38233c`. The match removes the **intentional** black opening frame. It cannot guarantee that the monitor never briefly blanks while the display seat passes between virtual terminals or its mode is set. A launch is not powered by an initramfs, kernel patch, or bootloader animation.

The home machine's gold/violet boot-log sequence is separate from this portable release. It shows selected real current-boot kernel and systemd journal entries after the unchanged ASCII animation frames. The checkout neither installs that local boot service nor modifies kernel arguments, the boot partition, logind policy, or fan controls.

## Clock and cue sheet

[`Opening.frame`](../gui/shop_hello.py) samples one monotonic elapsed time and returns a frozen `Cue`. Each channel is interpolated independently with clamped smoothstep `s(u) = u²(3 − 2u)`.

| Seconds from the start of the GTK choreography | Cue |
| --- | --- |
| 0.00–0.18 | Flat violet; no art, text, rules, or stars |
| 0.18–1.65 | Stars fade into the live background, without resetting their UTC phase |
| 1.68–2.06 | Global black overlay rises to 91% opacity |
| 1.73–3.10 | Corner art fades in independently |
| 2.13–3.15 | Chop drops from above the viewport; ambient darkness starts easing away |
| 3.15–3.77 | Squash, small rebound, and handoff into the selected ambient beat |
| 4.30 | Ambient mask reaches zero and the instrument sweep starts |
| 24.23 | The ordinary dashboard and its interactive overlay take over |

The ~24-second duration is the GUI sequence itself, not time since applying power. `wipe_age = sweep_span - max(0, elapsed - sweep_at)`; `sweep_span` is the 16.20 s diagonal plus the trailing artwork offset and envelope. Evaluating those existing masks at decreasing age reveals artwork, glyphs, and rules in that order from bottom left to top right.

## One dog, one landing target

[`Scene`](../gui/pixel_corner_motion.py) chooses a safe entry in the existing animation state graph first: an ambient action or eligible patrol stride. It samples the beat's full frame, including x, facing, pose phase, and prop state. The startup-only edges `offstage → drop → land` present that frame before advancing the retained route. They do not pick a second target midair. Progress down the screen is `t**1.7` for normalized flight time `t`; touchdown has zero remaining lift. During settling, the squash is `0.27*(1-t)**2*cos(2*pi*t)` and converges to the untouched pose. The renderer widens the sprite slightly while compressing its height, using the paw line as the anchor.

At 3.77 s, the original local route clock begins at zero. Consequently the last settling pose and the first ambient pose share the same destination and room state. Scripted demonstrations and ordinary non-startup scenes do not receive the drop. A real shutdown during the opening leaves the entrance and hands control straight to the previous closing path.

## Why the spotlight disappears naturally

[`Shop.paint_opening`](../gui/app.py) composites the plum field, live stars, returning instrument planes and a separate Corner surface. The room can be drawn without its dog, so the [arrival sprite](../gui/pixel_corner_art.py) can cross the entire viewport outside the normal 408 × 53 art grid's room clip. Its origin and the light share the same snapped three-pixel coordinates and letterbox transform. The light is centered near the torso, 12 art pixels above the paw line.

The spotlight is **less darkness**, not an additive white disc. A 132-logical-pixel Cairo radial gradient interpolates between the adjusted inner alpha and the unchanged outer ambient alpha. Its center eases in as Chop clears the top edge. Once fully enabled, the inner black alpha is 8% of the outer black alpha; both approach zero with the ambient cue, so contrast disappears with no separate switch-off. The dog is painted after the darkening pass. Normal room rendering and live animation resume above the same canvas; no screenshot or prerecorded frames are involved.

The shutdown still uses its own [immediate acknowledgement, closing iris and logind handoff](shutdown-animation.md). The falling spotlight is not called during an ordinary shutdown.

## How to exercise it without power cycling

In a graphical Linux session, run `sh ./run-shop --startup-smoke`. This mode uses offline feeds, makes no power request, and prints `OPENING_SMOKE_OK` after a live opening and a return to the normal overlay. `CHOP_SKIP_OPENING=1` skips the prologue for a normal launch and does not affect shutdown. In an isolated Wayland session on a test host with Cage:

```sh
runtime=$(mktemp -d)
cache=$(mktemp -d)
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET XDG_RUNTIME_DIR="$runtime" \
  XDG_CACHE_HOME="$cache" GDK_BACKEND=wayland GTK_A11Y=none GSK_RENDERER=cairo \
  WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman \
  timeout 42s dbus-run-session -- cage -- sh ./run-shop --startup-smoke
```

The regression suite checks cue boundaries, 300 seeded landing poses, a power event during the drop, and pixel brightness inside and outside the moving spotlight. A second dashboard-only replay verified the ambient recovery and return to a working kiosk without restarting Linux. The earlier physical-button verification covers orderly power-off and the gold/violet console stage, not a guarantee of a gapless console-to-Wayland switch.
