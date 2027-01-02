"""The repositories of pacman."""
import collections
import contextlib
import os
import re
import subprocess
import tarfile
import time

from fixes import UNDECLARED, fix_depends


def pacman_conf(*args):
    return subprocess.run(["pacman-conf", *args], capture_output=True, text=True).stdout


def dep_name(dep):
    return re.split(r"[<>=:]", dep, maxsplit=1)[0].strip()


def system_db():
    return (pacman_conf("DBPath").strip() or "/var/lib/pacman/").rstrip("/")


def sync(dbpath, timeout):
    """Bring the databases in DBPATH up to date with the mirrors. As a user it needs
    no password (like checkupdates, from pacman-contrib)."""
    os.makedirs(dbpath, exist_ok=True)
    local = os.path.join(dbpath, "local")
    if not os.path.islink(local):
        # it exists if another tool, opened at the same time, has just made it
        with contextlib.suppress(FileExistsError):
            os.symlink(os.path.join(system_db(), "local"), local)
    lock = os.path.join(dbpath, "db.lck")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) > 600:
        os.remove(lock)  # left by a power cut, for example
    cmd = ["pacman", "-Sy", "--dbpath", dbpath, "--logfile", "/dev/null"]
    if os.geteuid() != 0:
        cmd = ["fakeroot", "--", *cmd, "--disable-sandbox"]
    return subprocess.run(["timeout", str(timeout), *cmd], stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


class Repos:
    """The sync databases in DBPATH (what can be installed); pacman's by default."""

    def __init__(self, dbpath=None):
        dbpath = dbpath or system_db()
        self.pkgs = {}
        self.providers = collections.defaultdict(list)
        self._closures = {}
        self.installed = set(subprocess.run(["pacman", "-Qq"], capture_output=True, text=True).stdout.split())
        for repo in pacman_conf("--repo-list").split():
            path = f"{dbpath}/sync/{repo}.db"
            if not os.path.exists(path):
                continue
            # each package is a directory with "desc" and, in databases made by
            # older repo-add versions (about a hundred of BlackArch's packages),
            # "depends" with DEPENDS and PROVIDES apart
            entries = collections.defaultdict(dict)
            with tarfile.open(path) as t:
                for m in t.getmembers():
                    folder, _, kind = m.name.rpartition("/")
                    if m.isfile() and kind in ("desc", "depends"):
                        entries[folder].update(self._fields(t.extractfile(m).read().decode("utf-8", "replace")))
            for f in entries.values():
                if "NAME" not in f:
                    continue
                name = f["NAME"][0]
                if name in self.pkgs:
                    continue  # the first repo in pacman.conf wins
                self.pkgs[name] = {
                    "repo": repo,
                    "version": f["VERSION"][0],
                    "filename": f["FILENAME"][0],
                    "depends": f.get("DEPENDS", []) + UNDECLARED.get(name, []) + fix_depends(name),
                }
                for p in f.get("PROVIDES", []):
                    self.providers[dep_name(p)].append(name)

    @staticmethod
    def _fields(text):
        out, cur = {}, None
        for line in text.splitlines():
            if line.startswith("%") and line.endswith("%"):
                cur = line.strip("%")
                out[cur] = []
            elif line and cur:
                out[cur].append(line)
        return out

    def resolve(self, dep):
        """The package that gives DEP: an installed one if there is one, as pacman does (with
        pipewire-jack installed, what needs jack does not ask for jack2, which it conflicts with)."""
        name = dep_name(dep)
        found = ([name] if name in self.pkgs else []) + self.providers.get(name, [])
        return next((p for p in found if p in self.installed), found[0] if found else None)

    def deps(self, name):
        return [d for d in (self.resolve(x) for x in self.pkgs[name]["depends"]) if d]

    def runtime_closure(self, names):
        """The closure of some runtimes, computed once."""
        key = tuple(names)
        if key not in self._closures:
            self._closures[key] = self.closure(names)
        return self._closures[key]

    def closure(self, roots):
        seen, todo = set(), [r for r in roots if r in self.pkgs]
        while todo:
            p = todo.pop()
            if p in seen:
                continue
            seen.add(p)
            todo.extend(self.deps(p))
        return seen
