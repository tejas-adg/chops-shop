# Workbench Live Link

The desktop's v1.0.8 transport keeps one local WebSocket open for Workbench notes. Its practical job is to turn a brief link failure into a delayed update instead of a silently missed update. It doesn't stream chat tokens, mirror a conversation, or add a remote-control channel.

```text
Acer note writer -> authenticated loopback POST -> Deno bridge
             -> WebSocket over pinned SSH -> Pi loopback service
             -> UTF-8 append to tmpfs -> existing Workbench renderer
                                 ACK <-
```

## Files and protocol

- `acer.ts` owns one SSH subprocess and reconnecting WebSocket. It uses OpenSSH local forwarding, strict host-key checking and the existing device-specific key. The first WebSocket frame authenticates the client. The Pi answers `ready`; the Acer sends a heartbeat every two seconds and reopens a silent socket. A dead tunnel is relaunched, with backoff from 0.5 to 6 seconds and another configured address tried after a short-lived failure.
- `Send-WorkbenchNote.ps1` sends one note to the Acer-only HTTP endpoint and returns success only after the Pi has acknowledged it. The endpoint checks the shared key and rejects browser-origin requests. The Deno process holds up to 16 pending notes, one in flight at a time, for up to 45 seconds. On reconnect it retries outstanding notes with their original IDs. There is no disk queue.
- `bridge.py` binds only to Pi loopback and accepts `append` or `ping`; there is no shell, file-selection or history-read command. It rejects control characters and notes over 2 KiB UTF-8, verifies the destination filesystem is tmpfs, appends one real line feed, and acknowledges only after the write. The renderer still consumes the same file; the palette, layout and boot sequences are untouched.
- `chop-workbench-link.service` runs the listener as the Workbench owner and limits writes to the Workbench directory. The listener remembers the last 1,024 request IDs in RAM to acknowledge a retry without duplicating the note. That window does not survive a listener restart. If a connection is lost after a write and the Pi listener restarts before the retry, a duplicate remains possible. If a submission times out, check the Workbench before retrying manually; no ACK is not proof that no write occurred.

## Reference installation

The Pi requires the distro package `python3-websockets` with the `websockets.asyncio` API, its existing SSH server, and the Shop's tmpfiles configuration for the Workbench. Install the Python file at `/usr/local/libexec/chop-workbench-link.py` and the sample unit under `/etc/systemd/system`. Match the unit's `User` and credential-file ownership to the real Workbench owner. Generate a random 32-byte hex key and provision it into `/etc/chop-workbench-link/token` (mode 0600, readable by the service account). Reload systemd and enable/start the unit. Do not add an inbound LAN firewall rule.

On Windows, place the client and helper in `%LOCALAPPDATA%\ChopWorkbenchLink`. Put the following fields in its private `config.json`: `token` (the same key), `ssh` (OpenSSH executable path), `identity` (authorized private-key path), `knownHosts` (pinned host file), `hosts` (ordered addresses or names), `user` (Pi SSH user), and `hostKeyAlias` (Pi's entry in the pinned host file). Do not commit this file or loosen host-key checking when changing addresses. The known local IP is the first choice on the reference Acer because local name resolution failed; if that address changes and name resolution is still broken, update the config or reserve the Pi's address on the router.

Run `deno run --no-prompt --allow-net=127.0.0.1:18763,127.0.0.1:18764 --allow-read=<config-path> --allow-run=<ssh-exe> acer.ts <config-path>`. For the reference Acer, an at-logon scheduled task runs that command under the signed-in account, without administrator privileges. Stopping/disabling the Acer task and Pi service removes the link without changing the renderer or clearing the active Workbench. Both listeners are loopback-only; the existing authenticated SSH connection is the only network path between machines.

## Check on the real devices

The Acer received one ACK about 1.3 seconds after its SSH tunnel was deliberately terminated. A new tunnel process was listening, the test line occurred once in the Pi's RAM-backed Workbench, and the dashboard process ID did not change. A request without the local key was rejected with HTTP 403. The Pi service is enabled and the Windows logon task is registered and running; a full power cycle was not used for this transport test.

References: [websockets asyncio server](https://websockets.readthedocs.io/en/15.0/reference/asyncio/server.html) · [OpenSSH local forwarding](https://man.openbsd.org/ssh).
