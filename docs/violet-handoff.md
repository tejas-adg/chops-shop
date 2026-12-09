# Back to Violet

**v1.0.6 · The closing spotlight and console handoff**

Chop's Shop no longer ends its graphical goodbye on black. The spotlight still finds live Chop after the instruments clear, but its edges dim the room without hiding it. The light then evens out to the same plum the Linux console uses on the home Pi. The earlier [black-iris cut](https://github.com/tejas-adg/chops-shop/blob/v1.0.3/docs/shutdown-animation.md) remains in its tag. The [v1.0.5 entrance](https://github.com/tejas-adg/chops-shop/wiki/A-Light-to-Land-In) is unchanged.

## Cue sheet

The clock starts at the application's receipt of the orderly shutdown notification, not at physical switch contact.

| Elapsed | Visual or lifecycle cue |
| --- | --- |
| 0.00–0.60 s | Existing 15% acknowledgment dim; 120 ms at full strength, then 480 ms ease-out. Chop is painted after this pass. |
| 0.00–19.93 s | Existing top-right to bottom-left diagonal; separators, scrambled glyphs, and artwork use separate envelopes. Stars and the Corner stay live. |
| 20.00–22.35 s | The feathered pool of light contracts and moves to the live pet focus. The outer black alpha rises to 0.86, not 1.0. |
| 22.35–23.35 s | Hold around Chop, tracking his position without changing his motion. |
| 23.35–27.35 s | Four-second smoothstep crossfade from the lit scene to undimmed plum. The background brightens and the spotlight contrast disappears together. |
| 27.35–27.59 s | Exact `#38233c` fill, including the letterbox. No stars, art, or outlines remain in the handoff frame. |
| About 27.6 s | If the feed gate has released, allow the original shutdown path to continue. The final paint precedes release of the delay lock. |

The old nominal final frame was 24.35 s. The new cut brings that point forward in brightness instead of moving the rest of the system shutdown into the animation. Linux can still need time after the app has released its lock.

## Renderer and timing

[`shop_goodnight.py`](../gui/shop_goodnight.py) supplies the existing diagonal and the new spotlight. The mask center interpolates from the viewport center toward the current Chop focus; once the contraction completes, it follows that focus every draw. At reference scale the held radius is 96 logical pixels, and the feather is bounded by 35 logical pixels and 72% of the radius. `s(u) = u²(3 − 2u)` is evaluated on clamped inputs.

[`Shop.paint_goodnight`](../gui/app.py) paints the undimmed canvas first. During the four-second recovery it builds the struck dashboard, starfield, live Corner, and spotlight into an opaque Cairo group. If `S` is the already-lit scene, `B` is the canvas and `q` is smoothstep across the recovery, the output is `(1-q)S + qB`. This makes the outer field recover as the art and light contrast dissolve, rather than brightening the outside and then removing a conspicuous lit circle. Once `q = 1`, painting the exact base directly avoids an extra composite and keeps the last frames identical. Nothing invokes backlight controls, firmware or HDMI brightness changes.

## Power boundary

The optional [logind bridge](../gui/shop_power.py) continues to listen for `PrepareForShutdown(true)`. It permits the feed wait to end as soon as the workers quiet or at the existing 24.8 s deadline. That event **does not** schedule a new four-second animation: the visual track is fixed and the logical finish is the later of the 27.59 s visual hold endpoint and feed release. Two terminal frames followed by a short GLib callback provide the compositor a chance to submit the last frame. At that point `final_frame()` closes the inhibitor FD. The app never calls poweroff itself. The reference Pi's existing 28 s logind maximum remains unchanged; scheduler stalls or forced power events can still shorten what is visible.

The current boot console and the last app frame share the same color on the home Pi, but the portable launcher installs no console theme. On a different host the next display owner may clear, modeset, blank or turn off HDMI. Neither Cairo nor the delay FD can guarantee a seamless physical signal after the compositor relinquishes the seat. Violet is not evidence that filesystems are already unmounted.

## Verification

- Run `/usr/bin/python3 -m unittest discover -s gui` for phase, feed gate, and real pixel checks. The shutdown pixel test samples the outer field and pet focus during the blend, then checks every pixel of the terminal frame for exact violet.
- Run `CHOP_OFFLINE=1 sh ./run-shop --preview-shutdown` from a graphical session for a no-power rehearsal. The dashboard returns afterwards.
- Run `sh ./run-shop --shutdown-smoke` in a disposable graphical session to exercise GTK drawing and terminal-frame dispatch with offline feeds. A separate fake system bus can test inhibitor lifetime without operating the host shutdown. Use the [deployment guide](deployment.md) for the opt-in policy.
- A no-power test verifies the painted result and return to the dashboard, not the physical display behavior after the next handoff.

**Creative direction:** A.M. Tejas. **Engineering and documentation:** Chop Dot.
