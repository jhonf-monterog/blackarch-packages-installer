"""The environments that there are, and whether they are still valid."""
import os
import re
import subprocess

from config import ENVS, FORMAT
from fixes import UNDECLARED, fixes_id


def installed_versions(names):
    """{package: version} of the installed packages."""
    if not names:
        return {}
    out = subprocess.run(["pacman", "-Q", *names], capture_output=True, text=True).stdout
    return dict(line.split()[:2] for line in out.splitlines() if len(line.split()) >= 2)


def versions_in(text):
    """{package: version} of "package=version package=version..."."""
    return dict(item.partition("=")[::2] for item in text.split())


def short_version(v):
    """3.14.10-1 -> 3.14 (what changes the library paths)."""
    v = v.split(":")[-1].split("-")[0]
    return ".".join(v.split(".")[:2])


def env_dir(pkg):
    return os.path.join(ENVS, pkg)


def read_meta(pkg):
    meta = {}
    try:
        with open(os.path.join(env_dir(pkg), "env.txt"), encoding="utf-8") as f:
            for line in f:
                k, _, v = line.rstrip("\n").partition("=")
                meta[k] = v
    except OSError:
        return None
    return meta


def lacks(pkg):
    """What PKG needs and does not declare, and is not installed: when it was installed,
    depends.tsv did not have it."""
    needs = set(UNDECLARED.get(pkg, [])) - set(versions_in((read_meta(pkg) or {}).get("env", "")))
    if not needs:
        return []
    return subprocess.run(["pacman", "-T", *sorted(needs)], capture_output=True, text=True).stdout.split()


def is_current(pkg):
    meta = read_meta(pkg)
    if not meta or not os.path.isdir(os.path.join(env_dir(pkg), "root")):
        return False
    if meta.get("format") != str(FORMAT):
        return False
    if lacks(pkg) or meta.get("fixes", "") != fixes_id(versions_in(meta.get("env", ""))):
        return False
    want = versions_in(meta.get("interpreters", ""))
    have = installed_versions(list(want))
    return all(name in have and short_version(have[name]) == ver for name, ver in want.items())


def missing_libs(root):
    """Shared libraries that the environment's programs and modules need and that
    neither the environment nor the system has (ldd, with the environment's
    libraries in the path)."""
    env = dict(os.environ, LD_LIBRARY_PATH=os.path.join(root, "usr/lib"))
    out = set()
    for top in ("usr/bin", "usr/lib", "usr/share", "opt"):
        for dirpath, _, filenames in os.walk(os.path.join(root, top)):
            for name in filenames:
                f = os.path.join(dirpath, name)
                try:
                    if os.path.islink(f) or os.path.getsize(f) < 64:
                        continue
                    with open(f, "rb") as fh:
                        if fh.read(4) != b"\x7fELF":
                            continue
                except OSError:
                    continue
                r = subprocess.run(["ldd", f], capture_output=True, text=True, env=env)
                for line in (r.stdout + r.stderr).splitlines():
                    if "=> not found" in line:
                        out.add(line.split("=>")[0].strip())
                    elif m := re.search(r"version `([^']*)' not found", line):
                        out.add(m.group(1))
    return out
