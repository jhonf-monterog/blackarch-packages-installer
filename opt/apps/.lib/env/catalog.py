"""The tools of the menu: catalog.tsv, which scripts/catalog writes."""
import os

from config import LIB


def tools():
    """(directory in /opt/apps, tool, package, directory that it opens or "") of each one."""
    with open(os.path.join(LIB, "catalog.tsv"), encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                folder, tool, pkg, _, _, opens, _ = line.rstrip("\n").split("\t")
                yield folder, tool, pkg, opens


def tools_of(pkg, directories=False):
    """(tool, directory in /opt/apps) of the tools that come from this package (with DIRECTORIES,
    also the ones that are only a directory and have no command)."""
    return [(tool, folder) for folder, tool, p, opens in tools() if p == pkg and (directories or not opens)]


def menu_packages():
    """Packages of the tools of the menu."""
    return {pkg for _, _, pkg, _ in tools()}
