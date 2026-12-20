# A Place for Progress · v1.1.2

The first bar had one job: tell us how much longer a Blender render had on the Acer. Then a download gave us a better test. Its audio finished while the video was still coming in. One percentage would have hidden that; two rows would have made it look like two files. So we kept the title in one cell and gave each worker its own bar beside it.

The dotted rows belong to the Workbench, not Chop’s Corner. The fill edge reveals a fixed purple-to-gold gradient beneath centered text with the reverse gradient. When a job finishes, its row joins the notebook and scrolls up with the next note. Publishing a job does not restart or reload the desktop.

## Send a job over SSH

Extract this release on the Pi and launch the desktop normally with `sh ./run-shop`. From another computer with SSH access to the same regular Pi user, run:

```sh
ssh pi@your-pi 'sh "$HOME/chops-shop/chop-workbench-progress"' <<'JSON'
{"id":"demo-export","title":"4K DEMO EXPORT","phase":"running","workers":[{"label":"VIDEO","percent":42.5},{"label":"AUDIO","percent":100}]}
JSON
```

Replace the account, host and checkout path with yours. The receiver prints `WORKBENCH_PROGRESS_OK` when it accepts an update. On Windows, pipe the same JSON string from PowerShell to `ssh`. The sender is responsible for measuring progress; the Pi draws what it reports. Keep one lowercase ID per file/run, and use a new ID for a new run.

- Send measured percentages (0–100) or `null` for an unknown total. One worker draws a full-row bar; multiple workers get separate cells. The UI shows up to four simultaneous live rows, with up to six workers each.
- Send every 15 seconds or so while a job is running. Inactive rows expire after about 30 seconds. The other phases are `waiting`, `joining`, `done`, and `failed`. Send `done` only after verification, with 100 for each worker. Retrying the final update with the same ID does not add another history row.
- The default queue and completed rows are private, boot-local files in Linux tmpfs. Completed rows are not written to the disk notebook snapshot. If you use a shared notes runtime, set `CHOP_WORKBENCH_DIR` to the same absolute, private, user-owned tmpfs directory in both the desktop and receiver environments. Static notes in a separate checkout file appear before the live stream.
- Input is limited to 2 KiB. It contains labels and numbers, no paths, credentials, or commands to execute. Keep host-key verification on. No additional network listener or sudo is needed for SSH progress.

## Optional WebSocket

If you already use the [Workbench Live Link](workbench-live-link.md), update its Pi-side bridge from this release. Keep it on loopback, authenticated, and reached through an SSH tunnel. In the bridge service environment, set `CHOP_LINK_PROGRESS_COMMAND` to the fixed absolute path of the executable `chop-workbench-progress`, and set `CHOP_WORKBENCH_DIR` to the GUI’s runtime path. With the example hardened systemd unit, put the release checkout in a service-readable location such as `/opt/chops-shop` and use its existing writable `/run/chop-shop-workbench` for both the desktop and bridge. The bridge runs as the same regular user as the desktop. The existing Windows note helper does not expose progress; use the SSH CLI above or send a frame directly using your authenticated WebSocket client.

After the usual authentication and `ready` response, send the same JSON with `"type":"progress"`. Expect `progress_ack`, `progress_rejected`, or `progress_disabled`. Old note and heartbeat clients are unchanged. The server never starts a download or render for you.

## Package boundary

This release ships the desktop and receiver source for Raspberry Pi OS, not a new flashable OS image. It contains no Acer setup, personal activity, hostnames, or SSH credentials.
