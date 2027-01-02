"""Puts a new environment in the place of the old one. If it is stopped half-way (the window is
closed, the power goes), nothing is lost: the next build goes on from what was left."""
import os
import re
import shutil

from config import ENVS
from state import env_dir

# what a build leaves while it works: PACKAGE.new-PID, the environment that it is building, and
# PACKAGE.old-PID, the one that it is replacing
LEFTOVER = re.compile(r"(.+)\.(new|old)-(\d+)")


def running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass  # of another user
    return True


def keep_writes(old, new):
    """What the tool wrote as root (logs, settings) stays, as with a pacman upgrade."""
    writes = os.path.join(old, "writes")
    if os.path.isdir(writes) and not os.path.exists(os.path.join(new, "writes")):
        os.rename(writes, os.path.join(new, "writes"))


def replace(tmp, final):
    """TMP in the place of FINAL, which is only deleted when the new one is there."""
    old = f"{final}.old-{os.getpid()}"
    if os.path.exists(final):
        os.rename(final, old)
    os.rename(tmp, final)
    if os.path.exists(old):
        keep_writes(old, final)
        shutil.rmtree(old)


def recover(pkg=None):
    """Undoes what the builds that were stopped left, of PKG or of every package."""
    names = sorted(os.listdir(ENVS)) if os.path.isdir(ENVS) else []
    for name in names:
        found = LEFTOVER.fullmatch(name)
        if not found or found[1] != (pkg or found[1]) or running(int(found[3])):
            continue
        path, final = os.path.join(ENVS, name), env_dir(found[1])
        if found[2] == "old" and not os.path.exists(final):
            os.rename(path, final)  # it stopped before the new one was there: the old one is back
            continue
        if found[2] == "old":
            keep_writes(path, final)
        shutil.rmtree(path, ignore_errors=True)
