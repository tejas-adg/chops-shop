# From terminal to graphical home screen

The original installation booted Raspberry Pi OS Lite, then ran a userspace ASCII intro and a tmux dashboard. Version 1 keeps the visual rhythm but does not embed anything in the Linux kernel. A desktop session or a bare Cage compositor provides the display; GTK hosts a scaled 1920 × 1080 design canvas, and Cairo paints the dashboard. The terminal grid still influences spacing and can render some fallback artwork inside GTK. The public checkout does not replace the original text session or alter boot setup.

- **Layers:** A shared violet canvas and an animated starfield sit behind most panes. Pixel traces, maps, borders, and text are drawn above it. Translucent fills let the same stars shine through without punching holes in labels. Chop’s Corner paints its own scene.
- **Workbench:** Colors are based on each original log line’s sequence, not its current row. As a line moves upward its color moves with it; user entries use the opposite ink family of their anchor line, rather than numerically reversing the gradient index. Appended entries use the preceding non-user entry; matched annotations use the same physical line index. Optional history annotations are checked against both the original line number and a digest, so a replaced log does not silently attach notes to the wrong lines.
- **Chop’s Corner:** The art and the timeline are separate. Motion code chooses and sequences behaviors, moves props, and handles timing. Art code draws the room and character from the current state. The nap uses elapsed real time rather than frame count.
- **Solar Instrument:** The inner view adapts its camera to the present planet positions, while the overview compresses distances to fit the outer bodies. Leader lines follow Jupiter through Pluto. The Earth–Moon inset shades a spherical Moon against the phase lighting; this is a first-hit sphere lighting calculation, not cinematic global illumination. The Earth map also separates the fast presentation camera from the real UTC-derived sunlight direction.
- **Feeds:** Weather, market, closures and METAR refresh in separate daemon workers. The GTK painting path uses in-memory snapshots and prebuilt layers instead of blocking on the network. Remote timestamps, local refresh timestamps and quote delay are different concepts; consult the dashboard labels rather than assuming every source is real-time.
- **Hardware:** Linux `/proc/stat` supplies CPU load since the preceding sample. Thermal and hardware-monitor paths provide whichever temperature, fan RPM and fan level the driver exposes. The GUI reads sensors; the OS controls cooling.

## Verification

```sh
/usr/bin/python3 -m unittest discover -s gui -p 'test_*.py'
CHOP_OFFLINE=1 sh ./run-shop --check-render /tmp/chops-shop-v1.png
CHOP_EXPECT_PIXEL_SKY=1 CHOP_EXPECT_PIXEL_CORNER=1 sh ./run-shop --smoke
```

The automated motion suite tests behavior/timing invariants; visual review of a headless PNG checks composition; the GTK smoke checks for painted frames and popovers. None of them is a service uptime benchmark, astronomical observatory calibration, or a guarantee that every upstream feed is available.
