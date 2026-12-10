"""Resolve a private, boot-local target shared by the GUI and remote CLI."""
import os
import stat
from pathlib import Path
from subprocess import check_output

def path():
    override = os.environ.get("CHOP_WORKBENCH_DIR")
    return Path(override) if override else Path(f"/dev/shm/chop-shop-workbench-{os.getuid()}")

def is_private(folder):
    try:
        st=folder.lstat()
    except OSError:
        return False
    return stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode & 0o077

def is_tmpfs(folder):
    return check_output(["/usr/bin/findmnt", "-n", "-o", "FSTYPE", "-T", str(folder)], text=True).strip()=="tmpfs"

def prepare():
    folder = path()
    if os.getuid() == 0 or not folder.is_absolute():
        raise PermissionError("Use a regular account and an absolute Workbench directory")
    if not folder.exists():
        if not is_tmpfs(folder.parent):
            raise OSError("Workbench progress requires tmpfs")
        folder.mkdir(mode=0o700, exist_ok=True)
    if not is_private(folder):
        raise PermissionError("Workbench directory must be private and owned by the desktop user")
    if not is_tmpfs(folder):
        raise OSError("Workbench progress requires tmpfs")
    return folder
