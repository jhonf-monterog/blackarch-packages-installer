"""env - isolated environments for the Python, Perl, Ruby, Node and Haskell tools.

A tool written in Python (3 or 2), Perl or Ruby, or one that uses Node or
Haskell libraries, is not installed system-wide with pacman: its libraries
(python-*, python2-*, perl-*, ruby-*, node-*, haskell-*) could clash with the
ones of other tools or with the ones the system uses. Instead:

- pacman downloads the tool's package and all those libraries (the same
  BlackArch and Arch packages, in the versions they test) and they are
  extracted into /var/lib/apps/envs/PACKAGE/root.
- Python 2 is no longer part of Arch (BlackArch packages it): python2 itself
  goes into the environment too, with its python2-* libraries, so it is never
  installed system-wide.
- Everything else (the python, perl, ruby, nodejs and ghc-libs runtimes, C
  libraries such as openssl, other tools) is installed system-wide with
  pacman, as usual.
- When the tool is opened, bubblewrap mounts that directory on top of /usr (and
  /etc, /opt) for the tool only: it sees everything where it expects it and the
  system does not change. Some tools write into their own files (logs or
  settings in /usr/share/TOOL): they can, with the same permissions as with
  pacman, and those writes stay: root's in /var/lib/apps/envs/
  PACKAGE/writes (a layer on top, which users see too), a user's in their copy
  of what the package lets anyone write, in ~/.local/share/blackarch-apps/
  writes/PACKAGE.
- If bubblewrap cannot do it (for example inside a Docker container), the tool
  runs with PATH, PYTHONPATH, PERL5LIB and GEM_PATH pointing into the
  environment. Libraries work that way, and launchers get copies with their
  fixed paths rewritten, but tools that look for their files at fixed paths
  elsewhere may fail.
- run.sh looks for new versions when it opens a tool. The databases of the mirrors
  go into directories of their own (the user's in ~/.cache/blackarch-apps/db,
  root's in /var/lib/apps/db), not into pacman's: newer ones there would turn the
  next "pacman -S" into a partial upgrade. If the new version needs a system newer
  than this one, the environment stays as it is until system > update.
- If the interpreter is upgraded (for example Python 3.14 -> 3.15), or if this
  program changes how environments are built (FORMAT), the environment is no
  longer valid and is rebuilt. "outdated" also finds the ones that need a
  library the system no longer has.

Commands (the ones that change something need root):
  type PACKAGE        "isolated", "system" or "unknown"
  needs PACKAGE       what it needs and does not declare, to install it with it (depends.tsv)
  prepare PACKAGE     create or rebuild the environment (root)
  check PACKAGE       exit 0 to open the tool as it is, 10 if there is a new version of its
                      environment, 11 if the environment is not valid any more or if something
                      that the tool needs is not installed
  run PACKAGE -- COMMAND...   run COMMAND inside the environment
  remove PACKAGE      delete the environment and its shortcuts in /opt/apps/.bin (root)
  outdated            the environments that are out of date, one per line (root)
  guard               used by a pacman hook: stops an installation that would put isolated
                      tools into the system (their names come in the standard input)
  ask ARGUMENTS...    used by /usr/local/bin/pacman: the same for the packages named in
                      pacman's arguments, before pacman asks for confirmation
"""
import os
import shutil
import sys

from build import prepare
from catalog import tools_of
from config import SHIMS
from fixes import UNDECLARED
from guard import ask, guard
from mount import run
from plan import Plan
from repos import Repos
from shims import is_shim
from state import env_dir, read_meta
from updates import check, outdated


def kind(pkg):
    repos = Repos()
    if pkg not in repos.pkgs:
        print("unknown")
        return 2
    print("isolated" if Plan(repos, pkg).isolated else "system")
    return 0


def needs(pkg):
    print(" ".join(UNDECLARED.get(pkg, [])))
    return 0


def remove(pkg):
    meta = read_meta(pkg) or {}
    for tool, _ in tools_of(pkg):
        shim = os.path.join(SHIMS, tool)
        if is_shim(shim):
            os.remove(shim)
    if os.path.exists(env_dir(pkg)):
        shutil.rmtree(env_dir(pkg))
    print(f"Environment for {pkg} removed.")
    if meta.get("system"):
        print("Packages installed system-wide for it (in case you want to remove them): " + meta["system"])
    return 0


NEED_ROOT = ("prepare", "remove", "outdated")
OF_A_PACKAGE = {"type": kind, "needs": needs, "prepare": prepare, "check": check, "remove": remove}


def main(argv):
    command, *args = argv or [""]
    if command in NEED_ROOT and os.geteuid() != 0:
        print(f"{command} needs root", file=sys.stderr)
        return 1
    if command == "guard":
        return guard()
    if command == "ask":
        return ask(args)
    if command == "outdated":
        return outdated()
    if command in OF_A_PACKAGE and args:
        return OF_A_PACKAGE[command](args[0])
    if command == "run" and len(args) > 2 and args[1] == "--":
        return run(args[0], args[2:])
    print(__doc__.strip().split("\n\n")[-1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
