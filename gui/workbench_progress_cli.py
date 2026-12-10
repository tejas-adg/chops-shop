"""Receiver for bounded, display-only Workbench progress records."""
import fcntl
import json
import os
import sys
from subprocess import SubprocessError
import tempfile
import time
from render_workbench import SAFE_KEY, validate_job
from workbench_progress_history import archive
from workbench_progress_runtime import prepare

def publish(raw):
    if len(raw) > 2048:
        raise ValueError("Progress payload exceeds 2048 bytes")
    obj = json.loads(raw)
    key = obj.get("id") if isinstance(obj, dict) else None
    if not isinstance(key, str) or not SAFE_KEY.fullmatch(key):
        raise ValueError("Invalid job ID")
    title, phase, workers = validate_job(obj)
    if phase == "done" and any(pct != 100 for _, pct in workers):
        raise ValueError("A completed job must report 100 for each worker")
    directory = prepare()
    content = {"title": title, "phase": phase,
               "workers": [{"label": label, "percent": pct} for label, pct in workers]}
    active = directory / f"progress-{key}.json"
    with (directory / "progress-publish.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if phase == "done":
            archive(key, content)
            active.unlink(missing_ok=True)
            return
        if (directory / f"completed-{key}.json").exists():
            raise ValueError("Job ID has already completed; use a new ID")
        now = time.time()
        live = 0
        for file in directory.glob("progress-*.json"):
            if file.stat().st_mtime < now - 75:
                file.unlink(missing_ok=True)
            else:
                live += 1
        if live >= 32 and not active.exists():
            raise ValueError("Too many active Workbench jobs")
        content["expires"] = int(now) + (75 if phase == "failed" else 30)
        with tempfile.NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8",
                                         prefix=".progress-", delete=False) as f:
            json.dump(content, f)
            tmp = f.name
        os.replace(tmp, active)

def main():
    try:
        publish(sys.stdin.buffer.read(2049))
    except (OSError, ValueError, TypeError, KeyError, RecursionError, SubprocessError) as e:
        print(f"Workbench progress rejected: {type(e).__name__}", file=sys.stderr)
        return 1
    print("WORKBENCH_PROGRESS_OK")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
