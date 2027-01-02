"""The shortcuts in /opt/apps/.bin, to use the isolated tools from any terminal."""
import os

from catalog import tools_of
from config import APPS, SHIMS

SHIM_MARK = "# shortcut from /opt/apps"


def is_shim(path):
    try:
        with open(path, encoding="utf-8") as f:
            return SHIM_MARK in f.read(200)
    except (OSError, UnicodeDecodeError):
        return False


def remove_shims(pkg):
    for tool, _ in tools_of(pkg):
        shim = os.path.join(SHIMS, tool)
        if is_shim(shim):
            os.remove(shim)


def make_shims(pkg):
    """Shortcuts in .bin to use the package's tools from any terminal (not when
    the tool is also installed on the system: that one is found first)."""
    for tool, folder in tools_of(pkg):
        shim = os.path.join(SHIMS, tool)
        if os.path.exists(shim) and not is_shim(shim):
            continue
        if any(os.path.exists(os.path.join(d, tool)) for d in ("/usr/bin", "/usr/sbin")):
            continue
        os.makedirs(SHIMS, exist_ok=True)
        with open(shim, "w", encoding="utf-8") as f:
            f.write(f"#!/bin/sh\n{SHIM_MARK}: {tool} lives in an isolated environment\n"
                    f'exec {APPS}/{folder}/run.sh "$@"\n')
        os.chmod(shim, 0o755)
