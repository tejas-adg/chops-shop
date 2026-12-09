"""Authenticated, RAM-only Workbench append service. Reach via SSH forwarding."""
import asyncio
from collections import OrderedDict
import hmac
import json
import os
from pathlib import Path
import re
import subprocess

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

NOTE = Path("/run/chop-shop-workbench/status.log")
PORT = 18763
MAX_NOTE = 2048
SEEN = OrderedDict()


def append_note(note):
    fs = subprocess.check_output(
        ["/usr/bin/findmnt", "-n", "-o", "FSTYPE", "-T", str(NOTE.parent)],
        text=True,
    ).strip()
    if fs != "tmpfs":
        raise OSError("Workbench is not on tmpfs")
    data = (note + "\n").encode("utf-8")
    fd = os.open(NOTE, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        if os.write(fd, data) != len(data):
            raise OSError("Short Workbench write")
    finally:
        os.close(fd)


def apply_note(req):
    ident, note = req.get("id"), req.get("note")
    if (
        not isinstance(ident, str)
        or not re.fullmatch(r"[a-f0-9-]{36}", ident)
        or not isinstance(note, str)
        or not note.strip()
        or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in note)
        or len(note.encode("utf-8")) > MAX_NOTE
    ):
        return {"type": "rejected", "id": ident if isinstance(ident, str) else None}
    if ident in SEEN:
        if SEEN[ident] != note:
            return {"type": "rejected", "id": ident}
        SEEN.move_to_end(ident)
        return {"type": "ack", "id": ident}
    try:
        append_note(note)
    except (OSError, subprocess.SubprocessError):
        return {"type": "retry", "id": ident}
    SEEN[ident] = note
    if len(SEEN) > 1024:
        SEEN.popitem(last=False)
    return {"type": "ack", "id": ident}


async def main():
    token = Path(os.environ["CHOP_LINK_TOKEN_FILE"]).read_text().strip().encode("ascii")
    if len(token) != 64:
        raise RuntimeError("Provision a 32-byte hexadecimal bridge key")

    async def handle(ws):
        if ws.request.path != "/workbench":
            await ws.close(1008)
            return
        try:
            auth = await asyncio.wait_for(ws.recv(), 4)
            if not isinstance(auth, str) or not hmac.compare_digest(auth.encode(), token):
                await ws.close(1008)
                return
            await ws.send('{"type":"ready"}')
            async for raw in ws:
                if not isinstance(raw, str):
                    await ws.close(1003)
                    return
                try:
                    req = json.loads(raw)
                except (ValueError, RecursionError):
                    await ws.close(1007)
                    return
                if not isinstance(req, dict):
                    await ws.close(1007)
                    return
                if req.get("type") == "ping":
                    await ws.send('{"type":"pong"}')
                elif req.get("type") == "append":
                    await ws.send(json.dumps(apply_note(req)))
                else:
                    await ws.close(1008)
                    return
        except (ConnectionClosed, TimeoutError):
            pass

    async with serve(handle, "127.0.0.1", PORT, origins=[None], max_size=8192,
                     compression=None, ping_interval=10, ping_timeout=5,
                     close_timeout=2):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
