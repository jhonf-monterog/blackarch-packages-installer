#!/usr/bin/env python3
"""Make the directories of the tools from the catalog: DIRECTORY/TOOL/run.sh, which opens the
tool or installs it first (see opt/apps/.lib/run-lib.sh), and the shortcuts in DIRECTORY/.bin.

Usage: build.py CATALOG DIRECTORY
"""
import os
import sys

APPS = "/opt/apps"


def quote(text):
    return "'" + text.replace("'", "'\\''") + "'"


def run_sh(tool, package, repository, command, opens):
    return f"""#!/bin/sh
# {tool}: opens it and, if it is not installed, installs package {package} ({repository}) first.
# Usage: run.sh [{tool} arguments]   (without arguments: {command or opens})
# Made by blackarch-packages-installer.
TOOL={quote(tool)}
PACKAGE={quote(package)}
COMMAND={quote(command)}
DIRECTORY={quote(opens)}
. {APPS}/.lib/run-lib.sh
"""


def main(catalog, directory):
    shortcuts = os.path.join(directory, ".bin")
    os.makedirs(shortcuts)
    with open(catalog, encoding="utf-8") as f:
        rows = [line.rstrip("\n").split("\t") for line in f if not line.startswith("#")]
    for folder, tool, package, repository, command, opens, _ in rows:
        os.makedirs(os.path.join(directory, folder))
        path = os.path.join(directory, folder, "run.sh")
        with open(path, "w", encoding="utf-8") as f:
            f.write(run_sh(tool, package, repository, command, opens))
        os.chmod(path, 0o755)
        # a directory or a program out of PATH: a shortcut, to open it by its name too
        # (opt/apps/.lib/env makes the ones of the isolated tools)
        if opens or "/" in " ".join(command.split()[:2]):
            os.symlink(f"../{folder}/run.sh", os.path.join(shortcuts, tool))


if __name__ == "__main__":
    main(*sys.argv[1:])
