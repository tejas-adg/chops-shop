"""Boot-local completion events that share the Workbench log's scroll order."""
import fcntl,json,os,tempfile
from render_workbench import SAFE_KEY,STATUS,validate_job,HistoryProgress
RUNTIME=STATUS.parent
PREFIX="[WORKBENCH-PROGRESS] "

def archive(key,job):
    if not isinstance(key,str) or not SAFE_KEY.fullmatch(key):
        raise ValueError("invalid key")
    validate_job(job)
    end=RUNTIME/f"completed-{key}.json"
    log=RUNTIME/"status.log"
    marker=(PREFIX+key+"\n").encode()
    with (RUNTIME/"progress-history.lock").open("a+b") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if not end.exists():
            with tempfile.NamedTemporaryFile(dir=RUNTIME,mode="w",encoding="utf8",prefix=".completed-",delete=False) as f:
                json.dump(job,f)
                tmp=f.name
            os.replace(tmp,end)
        # Idempotent even after a retry or dashboard reload.
        with log.open("a+b",buffering=0) as f:
            f.seek(0)
            if not any(row==marker for row in f):
                f.seek(0,os.SEEK_END)
                if f.tell():
                    f.seek(-1,os.SEEK_END)
                    if f.read(1)!=b"\n":
                        marker=b"\n"+marker
                f.write(marker)

def from_line(line):
    key=line[len(PREFIX):].strip()
    if not SAFE_KEY.fullmatch(key):
        return None
    try:
        with (RUNTIME/f"completed-{key}.json").open("rb") as file:
            raw=file.read(2049)
        return HistoryProgress(validate_job(json.loads(raw))) if len(raw)<=2048 else None
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return None
