"""Looks for new versions of the tools and of their environments."""
import os
import subprocess
import sys
import time

from config import DB, ENVS
from fixes import FIXED
from place import LEFTOVER, recover
from plan import Plan
from repos import Repos, sync
from state import env_dir, is_current, lacks, missing_libs, read_meta, short_version, versions_in

# exit codes of "check"
NEW_VERSION = 10
NOT_VALID = 11


def note(text):
    print(f"\033[1;33m==>\033[0m {text}", file=sys.stderr)


def recent(stamp):
    return os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < 600


def user_db():
    """The databases of the user, up to date with the mirrors, or None without network. Scripts
    can open a tool many times in a row: the mirrors are asked every 10 minutes, also when they
    do not answer (without network, each tool would wait for them before it opens)."""
    db = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "blackarch-apps/db")
    checked, failed = os.path.join(db, "checked"), os.path.join(db, "failed")
    if recent(checked):
        return db
    if recent(failed):
        return None
    found = sync(db, 15)
    with open(checked if found else failed, "w", encoding="utf-8"):
        pass
    return db if found else None


def latest_versions(db):
    """{package: version} of the repositories."""
    latest = {}
    for line in subprocess.run(["pacman", "-Sl", "--dbpath", db], capture_output=True, text=True).stdout.splitlines():
        _, name, version = line.split()[:3]
        latest.setdefault(name, version)  # the first repo in pacman.conf wins
    return latest


def held_versions(pkg):
    """The versions that needed a newer system when they were built (see build.py)."""
    try:
        with open(os.path.join(env_dir(pkg), "held.txt"), encoding="utf-8") as f:
            return versions_in(f.read())
    except OSError:
        return {}


def check(pkg):
    """Whether the tool can be opened as it is. It never asks for a password."""
    if os.path.isdir(env_dir(pkg)) and not is_current(pkg):
        return NOT_VALID
    meta = read_meta(pkg)
    if meta is None and (lacks(pkg) or pkg in FIXED):
        return NOT_VALID
    db = user_db()
    if not db:
        return 0
    if meta is None:
        r = subprocess.run(["pacman", "-Qu", "--dbpath", db, pkg], capture_output=True, text=True)
        if r.stdout.strip():
            note(f"There is a new version of {r.stdout.strip()}. To install it: system > update")
        return 0

    latest = latest_versions(db)
    new = {p: latest[p] for p, v in versions_in(meta.get("env", "")).items() if latest.get(p, v) != v}
    if not new:
        return 0
    held = held_versions(pkg)
    interpreters = versions_in(meta.get("interpreters", ""))
    if any(short_version(latest.get(i, v)) != v for i, v in interpreters.items()) or \
            all(held.get(p) == v for p, v in new.items()):
        note(f"The new version of {pkg} needs a newer system. To install it: system > update")
        return 0
    return NEW_VERSION


def why_outdated(repos, pkg):
    """Why the environment of PKG has to be built again, or None."""
    meta = read_meta(pkg) or {}
    if not is_current(pkg):
        return "built with an older format or for another interpreter version, or it lacks something"
    built = versions_in(meta.get("env", ""))
    plan = Plan(repos, pkg)
    want = {p: repos.pkgs[p]["version"] for p in plan.env}
    if built != want:
        changed = sorted(p for p in set(built) | set(want) if built.get(p) != want.get(p))
        return "new versions in the repositories: " + " ".join(changed[:8]) + (" ..." if len(changed) > 8 else "")
    new = missing_libs(os.path.join(env_dir(pkg), "root")) - set(meta.get("missing", "").split())
    if new:
        return "the system no longer has " + " ".join(sorted(new))
    return None


def outdated():
    """Write the environments that are out of date, for system > update."""
    if not sync(DB, 300):
        print("The mirrors could not be reached (see /etc/pacman.d/mirrorlist)", file=sys.stderr)
        return 1
    repos = Repos(DB)
    recover()
    try:
        pkgs = sorted(p for p in os.listdir(ENVS) if read_meta(p) is not None and not LEFTOVER.fullmatch(p))
    except OSError:
        pkgs = []
    for pkg in pkgs:
        if pkg not in repos.pkgs:
            print(f"{pkg} is no longer in the repositories: its environment stays as it is", file=sys.stderr)
            continue
        why = why_outdated(repos, pkg)
        if why:
            print(f"{pkg}: {why}", file=sys.stderr)
            print(pkg)
    return 0
