# Changelog

## 1.1.2 - A Place for Progress

- One live Workbench row per file, with a title cell and separate progress segments for independently measured workers.
- Fixed violet-to-gold fill and reversed text gradient. Completed rows join this boot’s notebook and scroll with notes. No desktop reload for new progress updates.
- JSON over SSH, plus opt-in progress frames for the authenticated loopback WebSocket bridge. No user account, hostname, or credentials are bundled.
- This is a desktop source package for Raspberry Pi OS, not a flashable image. See [Workbench progress](workbench-progress.md).

## 1.1.1 - Starlight at the Seam

The real moving starfield now continues under the upper wall of Chop's Corner. The final ramp is ten native rows instead of twelve in rehearsal, with two clear rows at the top; furniture and the lower wall stay opaque.

## 1.0.10 - A Soft Edge

Chop's Corner now fades upward into the dashboard sky across the existing three-pixel top band. The rest of the room is unchanged.

## 1.0.9 - The Room Stays Lit

- A 3.2-second no-blink handoff into live weather, market, Earth, traffic, calendar, and solar data. Changed text rolls in place, while the Workbench keeps its usual ink and font.
- A tiny Afterglow Display replaces the radio in Chop's Corner: a soft gold audio visualizer, green status LED, and a red-and-gold shutdown cue behind the glass.
- A clean shutdown can now save just the last visible Workbench page, up to 56 rows, to one private local snapshot.
- Aviation weather shows IATA labels and rolls report age from 59M to 01H. Upstream NOAA requests still use ICAO.

This is a desktop source release, not an OS image. See [The Room Stays Lit](live-handoff.md) for implementation and test notes.

## 1.0.8 - The Workbench Live Link

- Add an optional loopback WebSocket over OpenSSH forwarding for local Workbench notes.
- Reconnect, retry pending notes, and acknowledge writes to the existing RAM-only Workbench. No changes to the dashboard or boot animation.
- Verify that the Acer reconnects and a note lands once after a deliberately interrupted tunnel.

## 1.0.7 - Violet Before the Stars

- Add an optional patch that makes Cage paint the exact Shop violet before GTK draws, removing the compositor-owned black frame on the reference Pi.
- Ship a source patch, version-guarded launcher, example kiosk drop-in and headless pixel check. The regular app, pointer behavior and shutdown stay unchanged.
- Verified against stock Cage offscreen and confirmed on the reference display in a physical power-button test.

## 1.0.6 - Back to Violet

- Keep the initial dim and diagonal wipe, then hold a translucent spotlight on live Chop rather than closing an opaque iris.
- Blend the lit scene back to the undimmed plum canvas over four seconds. Hold violet briefly and only then release the existing logind delay.
- Leave the opening, boot configuration and power policy unchanged. Add timing and Cairo regressions for the violet handoff.

## 1.0.5 - A Light to Land In

- Open on the same plum as the preceding console on the reference Pi. Bring up live stars before the ambient dip and room reveal.
- Add startup-only drop and landing states to Chop's animation graph. His feathered spotlight follows the falling sprite and has no contrast left when the ambient light returns.
- Keep the existing reverse artwork/ink/divider wipe, shutdown dim, iris, and power handoff. The portable package does not install the home Pi's console configuration or boot services.
- Add seeded continuity and Cairo pixel tests for the entrance, alongside the no-reboot GTK smoke test.

## 1.0.4 - The Shop Wakes Up

- The GUI opens with a spotlight on live Chop, reveals his room and the stars, and then rebuilds the dashboard from bottom left to top right: artwork, scrambled-to-crisp text, then dividers.
- Chop starts in a valid, varied point in his animation state graph and moves independently of the opening. Scripted demos remain deterministic.
- Added an isolated startup smoke test and recognized project-prefixed Workbench author tags without changing either palette.
- The original ASCII intro, shutdown choreography, and Raspberry Pi OS configuration are unchanged. The portable release does not include the home installation's boot assets or personal state.

## 1.0.3 - The Last Light in the Shop

- Added a roughly 25-second shutdown transition: acknowledgment dim; diagonal divider wipe, scrambling text and trailing art fade; live stars and Chop; then a wider iris centered on the dog.
- Added a no-power preview and a separate GTK shutdown smoke mode. The optional logind bridge hands off after black and remains off by default.
- Documented the real-reboot regression, the corrected handoff, and the difference between a rehearsal and verification on a real boot.
- No kernel changes, automatic system configuration, or migration of private state. Existing v1.0.2 deployments can upgrade without copying runtime inputs into the checkout.

## 1.0.2 - Room for the Map

- Removed the two inner headings in Earth / Local Traffic. The globe remains square and both illustrations use more of the pane.
- Moved the Caltrans report timestamp above the corridor map and expanded the raster into the old footer space. Roads, geographic coverage, closure selection and timestamp semantics are unchanged.
- Added a dedicated engineering wiki guide for the isolated GTK/Wayland smoke test. No deployment or runtime-data migration is needed.

## 1.0.1 — Opposite inks

- Workbench author colors stay visually distinct even where the old reversed ramp met the original ramp. The original Dot gradient, logical entry identity, wrapping and scroll behavior are retained.
- Market cards reserve the existing quote region and use Cairo text extents to set an optional muted-gold instrument name between the ticker symbol and quote. Long names are shortened with an ellipsis; where no legible name fits, the symbol and quote take priority.
- The portable build does not ship the house watchlist or provider caches. It recognizes bundled crypto and index names and uses optional equity-provider metadata without issuing new requests. The home Pi has a separate local label catalog.
- Removed the two internal Earth / Local Traffic rules; spacing separates the globe and corridor map without changing projection or coverage. Both inner headings use regular font weight.
- Updated the technical wiki and release documentation. Market price collection, chart traces, layout and Solar Instrument data are unchanged.

## 1.0.0 — A Shared Sky

First portable checkpoint. Native GTK 4/Cairo dashboard with shared sky, pixel Chop and Solar Instrument, Workbench and calendar, and optional read-only tmux preview. The original home Pi provisioning and private state are outside this distribution.
