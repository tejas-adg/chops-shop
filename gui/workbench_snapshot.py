"""One local, bounded snapshot of the rendered Workbench, not its source log."""
import json
import os
from pathlib import Path
import tempfile

MAX_BYTES = 128 * 1024
BOOT_ID = Path('/proc/sys/kernel/random/boot_id')


class Snapshot:
    def __init__(self, limit, path=None, boot_id=None):
        self.limit = limit
        state = Path(os.environ.get('XDG_STATE_HOME') or (Path.home()/'.local/state'))
        self.path = path if path is not None else state/'chop-shop'/'workbench-visible.json'
        self.boot_id = boot_id if boot_id is not None else BOOT_ID.read_text().strip()

    def load(self):
        try:
            with self.path.open('rb') as f:
                blob = f.read(MAX_BYTES+1)
            if len(blob) > MAX_BYTES:
                return ()
            doc = json.loads(blob)
            if doc['version'] != 1 or doc['boot'] == self.boot_id:
                return ()
            rows = doc['rows']
            if not isinstance(rows, list) or len(rows) > self.limit:
                return ()
            if not all(isinstance(r, list) and len(r) == 4 and type(r[0]) is int
                       and r[0] >= 0 and isinstance(r[1], str) and type(r[2]) is bool
                       and type(r[3]) is int and r[3] >= 0 for r in rows):
                return ()
            return tuple(tuple(r) for r in rows)
        except (OSError, TypeError, KeyError, ValueError):
            return ()

    def save(self, rows):
        data = json.dumps({'version':1, 'boot':self.boot_id,
                           'rows':list(rows)[-self.limit:]},
                          ensure_ascii=False, separators=(',',':')).encode('utf-8')
        if len(data) > MAX_BYTES:
            raise ValueError('oversized Workbench snapshot')
        parent = self.path.parent
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        pending = None
        try:
            with tempfile.NamedTemporaryFile(dir=parent, prefix='.visible-', delete=False) as f:
                pending = Path(f.name)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(pending, self.path)
            d = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(d)
            finally:
                os.close(d)
        finally:
            if pending is not None:
                pending.unlink(missing_ok=True)
