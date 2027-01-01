"""Opens a tool with its environment mounted on top of the system."""
import itertools
import os
import shutil
import subprocess
import sys

from config import MOUNT_SETS, MOUNTS
from fallback import env_vars
from state import env_dir


def writes_dirs(pkg):
    """Where the tool's writes go for this user, and the writes of others it sees
    (read-only): root's stay in the environment; a user's, in their home."""
    root_writes = os.path.join(env_dir(pkg), "writes")
    if os.geteuid() == 0:
        return root_writes, []
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(data, "blackarch-apps", "writes", pkg), [root_writes]


def user_binds(pkg, root, own, shown):
    """For a user: their own copy of what the package lets anyone write. (Without
    root, overlayfs cannot copy root's files up into a layer of the user's.)"""
    try:
        with open(os.path.join(env_dir(pkg), "world-writable.txt"), encoding="utf-8") as f:
            paths = [line.rstrip("\n") for line in f if line.strip()]
    except OSError:
        paths = []
    args = []
    for p in paths:
        mine = os.path.join(own, "copies") + p
        if not os.path.lexists(mine):
            src = next((w + "/upper" + p for w in reversed(shown) if os.path.lexists(w + "/upper" + p)), root + p)
            os.makedirs(os.path.dirname(mine), exist_ok=True)
            if os.path.isdir(src):
                shutil.copytree(src, mine, symlinks=True)
            else:
                shutil.copy2(src, mine)
        args += ["--bind", mine, p]
    return args


def bwrap_args(root, dirs=MOUNTS, writes=None, shown=(), binds=()):
    """The environment on top of the system. Some tools write into their own
    files (logs or settings in /usr/share/TOOL), with the same permissions as
    with pacman: root's writes go to WRITES, a layer of its own on top (the
    environment does not change); a user's, to BINDS (their copies of what the
    package lets anyone write). SHOWN: layers of earlier writes, read-only."""
    args = ["bwrap", "--dev-bind", "/", "/"]
    for d in dirs:
        if not (os.path.isdir(os.path.join(root, d)) and os.path.isdir("/" + d)):
            continue
        # the last layer wins: the environment sits on top of the system
        args += ["--overlay-src", "/" + d, "--overlay-src", os.path.join(root, d)]
        for w in shown:
            if os.path.isdir(os.path.join(w, "upper", d)):
                args += ["--overlay-src", os.path.join(w, "upper", d)]
        if writes:
            upper, work = os.path.join(writes, "upper", d), os.path.join(writes, "work", d)
            os.makedirs(upper, exist_ok=True)
            os.makedirs(work, exist_ok=True)
            args += ["--overlay", upper, work, "/" + d]
        else:
            args += ["--ro-overlay", "/" + d]
    return [*args, *binds]


def bwrap_cmd(root, pkg):
    """The bwrap arguments that work here, or None. If the writes cannot be set up
    (overlayfs does not take every file system), read-only."""
    if not shutil.which("bwrap"):
        return None
    own, shown = writes_dirs(pkg)
    if os.geteuid() == 0:
        tries = [(own, shown, ()), (None, [*shown, own], ())]
    else:
        try:
            binds = user_binds(pkg, root, own, shown)
        except OSError:
            binds = []
        tries = [(None, shown, binds), (None, shown, ())]
    for (writes, layers, binds), dirs in itertools.product(tries, MOUNT_SETS):
        try:
            args = bwrap_args(root, dirs, writes, layers, binds)
        except OSError:
            continue
        r = subprocess.run([*args, "--", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode == 0:
            return args
    return None


def run(pkg, cmd):
    root = os.path.join(env_dir(pkg), "root")
    if not os.path.isdir(root):
        print(f"there is no environment for {pkg}", file=sys.stderr)
        return 1
    env = dict(os.environ)
    # Arch puts Perl scripts in directories of their own, which PATH has after the shortcuts
    # to these tools (SHIMS) or does not have: a shortcut would open itself again
    env["PATH"] = "/usr/bin/vendor_perl:/usr/bin/site_perl:" + env.get("PATH", "/usr/local/bin:/usr/bin")
    env["BLACKARCH_ENV"] = pkg
    args = bwrap_cmd(root, pkg)
    if args:
        os.execvpe("bwrap", [*args, "--", *cmd], env)
    print("==> WARNING: bubblewrap cannot mount the environment here (a container?). "
          "Running it with environment variables instead: some tools may fail.", file=sys.stderr)
    os.execvpe(cmd[0], cmd, env_vars(pkg, root, env))
