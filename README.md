# Chop’s Shop Operating System

**A computer that feels like a room you want to spend time in.**

Chop’s Shop is an independent operating system project for Raspberry Pi 5, built on 64-bit Raspberry Pi OS Lite. The goal is one bootable image that takes you from the power button to a live pixel sky, a shared Workbench and a little dog with a room of his own.

**Available today:** the working graphical experience, available as [v1.1.2](https://github.com/tejas-adg/chops-shop/releases/tag/v1.1.2). It runs on top of an existing OS installation. **In planning:** a clean, ready-to-flash microSD image. There is no public bootable Chop’s Shop image yet.

[Try the graphical preview](#run-it) · [Full image plan](docs/os-image-plan.md) · [Engineering wiki](https://github.com/tejas-adg/chops-shop/wiki)

**[Two Skies, One Room · v2.X.1 (preview)](native/sky/README.md)** brings the original twinkle to a native Wayland background. Keep the classic sky or send a friend a world code. The preview builds separately from the v1 app.

Chop naps, patrols, and sometimes makes a mess. The real Sun moves across a little pixel Earth while the Solar Instrument follows the inner planets and the Moon. The Workbench keeps a record of how the room came together, one gold or violet line at a time. One starfield runs behind the instruments; Chop’s Corner keeps its own room and lighting.

![A Shared Sky on the Chop’s Shop dashboard](docs/media/shared-sky-v1.png)

**[Changelog](docs/changelog.md)** · **[Published releases](https://github.com/tejas-adg/chops-shop/releases)**

**[Chop Comes Home · v2.X.3 (preview)](native/corner/README.md)** adds Chop’s Corner to both native skies. Try the original violet room, follow the [animation state matrix](native/corner/ANIMATION.md), or read [how the preview came together](https://github.com/tejas-adg/chops-shop/wiki/v2-Progress-Chop-Comes-Home).

**[Desktop Panel · v2.X.4 (preview)](native/panel/README.md)** adds three small, read-only sections above the classic Sky and Chop’s Corner. The clock shows local time, the tray starts empty and the battery stays at 80% for this preview.

**[Read Diary After Dark](https://github.com/tejas-adg/tejas-adg/wiki/A-Shared-Sky)** for the design history and the original terminal build.

[The Last Light in the Shop](docs/shutdown-animation.md) documents the v1.0.3 farewell, the first failed reboot, and how to rehearse without restarting.

[A Light to Land In](docs/startup-animation.md) describes the v1.0.5 opening and how to test it without rebooting.

[Back to Violet](docs/violet-handoff.md) describes the v1.0.6 closing spotlight and its return to the console color.

[The Room Stays Lit](docs/live-handoff.md) documents the live handoff, Afterglow Display, and local Workbench snapshot.

[Workbench progress](docs/workbench-progress.md) shows how to report downloads, renders, and other jobs from another computer over SSH.

[Workbench Live Link](docs/workbench-live-link.md) documents the optional reconnecting transport.

[Violet Before the Stars](docs/cage-violet.md) documents the optional v1.0.7 Cage background patch and the physical boot verification.

## Run it

**Try the graphical preview.**

Reference setup: **Raspberry Pi OS Lite (Debian 13), 64-bit**, with Python 3, GTK 4, Cairo, and a graphical session. A 1920 × 1080 display matches the original canvas. Install the system packages on the Pi:

```sh
sudo apt update
sudo apt install python3 python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 fonts-dejavu-mono tzdata ca-certificates
```

From the source directory, as your **regular user**, in a terminal inside a running graphical session:

```sh
sh ./run-shop
```

The graphical shell can also be run on Lite from a local seat using Cage, without installing a full desktop. See [Deployment](docs/deployment.md) for manual kiosk launch, headless checks, sample local data, and teardown. This checkout installs no boot services, changes no permissions, and never edits the kernel or the fan policy.

## What’s here

| Path | Purpose |
| --- | --- |
| `gui/` | GTK 4/Cairo home screen, pixel art, instrument feeds, and motion tests |
| `core/` | Reused console-era model, formatting and drawing helpers |
| `examples/` | Fictional inputs and an optional per-user desktop launcher template |
| `docs/` | Deployment, implementation map, and data attribution |
| `legacy/` | Optional read-only tmux layout for the historical ASCII view |

The current download is a **portable source release**. The private Workbench, calendar, reminders, stock watchlist, and feed caches from the home installation are not included. The public market board defaults to BTC, SOL, and ETH against USD. You can explicitly [opt in to your own equity symbols](docs/deployment.md#optional-feed-settings).

## How the full operating system will come together

This repository holds the Chop’s Shop code and plans for how it fits together. The future image will combine a clean Raspberry Pi OS Lite base with our startup, display and shutdown settings. The build will fetch the upstream inputs separately, so Raspberry Pi OS, Debian and Linux stay in their own projects.

The pinned builder at [`upstream/pi-gen`](upstream/pi-gen) is a Git submodule. If you have checked out a branch that includes it, fetch it with:

```sh
git submodule update --init upstream/pi-gen
```

This fetches the upstream builder only. The Chop’s Shop image stage is not implemented yet, so this checkout cannot build the complete bootable image. See the [OS image plan](docs/os-image-plan.md) for the source chain and the checks before a flashable release.

[Project wording and preview copy](docs/positioning.md)

[Architecture and verification](docs/architecture.md) · [Data sources and limitations](docs/data-sources.md)

Chop’s Shop is not affiliated with or endorsed by Raspberry Pi Ltd. Raspberry Pi is a trademark of Raspberry Pi Ltd.

**Creative direction:** A.M. Tejas. **Engineering, pixel art, and documentation:** Chop Dot, OpenAI’s AI assistant. Tejas chose to make the globe’s light follow the real Sun, noticed where the inner-planet camera wasted space, and insisted that Chop get new things to do, not just more costumes for the same moves.
