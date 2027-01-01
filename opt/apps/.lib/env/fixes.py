"""What the packages of BlackArch lack: what they need and do not declare, and the fixes."""
import hashlib
import os
import re

from config import LIB


def undeclared_depends():
    """{package: what it needs and does not declare}"""
    with open(os.path.join(LIB, "depends.tsv"), encoding="utf-8") as f:
        lines = [line.split() for line in f if not line.startswith("#")]
    return {words[0]: words[1:] for words in lines if words}


# What some BlackArch packages need and do not declare (a line for each one: the package, a
# tab and what it needs). Without it they do not open
UNDECLARED = undeclared_depends()
# What does not work as it comes in a package, or needs something that is not in the
# repositories: a script for each package, that runs inside the environments that have it when
# they are built. A tool with one is always isolated. fixes.sh has the functions they use
FIXES = os.path.join(LIB, "fixes")
FIXED = set(os.listdir(FIXES))
# what each function of fixes.sh uses while it runs
FIX_NEEDS = (("python-pip", "pypi"), ("python2-pip", "pypi2"), ("python2-virtualenv", "venv2"),
             ("cpanminus", "cpan"), ("uv", "old_venv"),
             ("gcc make pkgconf", "pypi2?|old_venv|gems|gemfile|bundle|cpan"), ("patchelf", "patchelf"))


def fix_of(pkg):
    with open(os.path.join(FIXES, pkg), encoding="utf-8") as f:
        return f.read()


def fixes_id(pkgs):
    """What changes when the fixes of PKGS change ("" if they have none)."""
    text = "".join(p + fix_of(p) for p in sorted(FIXED & set(pkgs)))
    return hashlib.sha256(text.encode()).hexdigest()[:16] if text else ""


def fix_depends(pkg):
    """What the fix of PKG uses while it runs."""
    if pkg not in FIXED:
        return []
    return [p for pkgs, words in FIX_NEEDS for p in pkgs.split() if re.search(rf"^({words}) ", fix_of(pkg), re.M)]
