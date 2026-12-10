# The Room Stays Lit

The v1.0.9 desktop adds a 3.2-second transition from the completed opening to live instruments. Chop's entrance spotlight, the ASCII boot sequence on the home Pi, and the closing cue's overall timing are independent of this transition.

## How the handoff works

The opening captures artwork, separator rules, and text separately. The opening's calendar uses December 9, 2026 as a keepsake; the active date and event interactions remain live. During the handoff, eased progress drives an in-place transition: changing characters roll through the same glyph alphabet used for the opening and closing sweeps, unchanged text stays put, and removed text rolls away. The violet background and starfield are not dimmed. Only calendar accents and traffic changes need blending. The Earth rotates to its live phase rather than dissolving between two globes, the Solar Instrument advances its render time, and the market board uses its normal chart/range switch.

Two problems looked like one. The first handoff redrew notebook text before setting its usual font, briefly falling back to the default. Reusing the normal notebook layer fixed that. A brightness step remained because the opening captured the visible log twice, once before refreshing it and once during the refresh. Drawing the two copies brightened the antialiased edges. The opening now captures those rows once; the last opening frame matches the first handoff frame in brightness. The deliberate spotlight earlier in the opening still stays with Chop.

## In the Corner

The old radio becomes a tiny Afterglow Display with a retained antenna and tuning interaction. In silence the display rests as a gold pixel. With system playback enabled, 48 logarithmic analysis bands feed eight soft octants, using only the selected output sink's monitor. No microphone or recording is used. At shutdown the LED switches from green to red as the first dim lands. The outer edge of the gold ripple runs ahead of the inner edge, and both stay behind the display glass.

## At the edges of the dashboard

- On a normal, enabled logind shutdown, up to 56 visible Workbench rows are written to one private local snapshot; the next boot can restore that page before new entries arrive. No-power rehearsals do not write snapshots.
- The aviation board displays IATA identifiers while NOAA queries still use ICAO. The age rolls from 59M to 01H; VIS and AGE keep their left anchors, and both airport groups get the same spacing.

See [deployment and optional settings](deployment.md). The release includes a clean, portable checkout, not a copy of the home Pi, a boot image, or a fan-policy change.

## Verification

On ChopPi, dashboard-only rehearsals isolated the animation from the power cycle. A real reboot then confirmed that the GUI restarted and completed the 3.2-second handoff. The portable checkout adds regressions for the opening-to-live Workbench raster and brightness, snapshot limits, METAR rollover, and quiet audio. Run the offline checks with the system Python:

```sh
CHOP_OFFLINE=1 sh ./run-shop --check-render /tmp/chop-shop-frame.png
CHOP_OFFLINE=1 /usr/bin/python3 -m unittest discover -s gui
```