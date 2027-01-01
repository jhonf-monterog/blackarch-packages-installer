"""Keeps the isolated tools out of the system when someone runs pacman."""
import os
import re
import sys

from catalog import menu_packages, tools_of
from config import APPS
from plan import Plan
from repos import Repos
from state import env_dir, installed_versions

# exit code that stops pacman (a failure of this program is 1, and does not stop it)
GUARD_STOP = 3
# it depends on every BlackArch tool that is in the Arch repositories and has no files
META = {"blackarch-officials"}
# options of pacman: the ones with a value, and the ones with which it does not install
WITH_VALUE = {"--arch", "--ask", "--assume-installed", "--cachedir", "--color", "--config", "--gpgdir",
              "--hookdir", "--ignore", "--ignoregroup", "--logfile", "--overwrite"}
OTHER_USE = {"--clean", "--dbpath", "--downloadonly", "--groups", "--help", "--info", "--list", "--print",
             "--print-format", "--root", "--search", "--sysroot"}


def kept_out(targets):
    """The TARGETS that are isolated tools of the menu and do not go into the system. The
    ones that are already there can be upgraded, and the ones that another target needs
    (gdb, for example) can be installed with it."""
    tools = targets & menu_packages()
    tools -= set(installed_versions(sorted(tools)))
    if not tools:
        return tools
    repos = Repos()
    tools = {p for p in tools if p in repos.pkgs and Plan(repos, p).isolated}
    others = targets - tools - META
    tools -= repos.closure(others)
    if tools:
        # the ones that are only there because another one needs them are not named
        needed = {dep for pkg in tools for dep in repos.closure({pkg}) - {pkg}}
        explain(tools - needed or tools, others - repos.closure(tools))
    return tools


def explain(tools, others):
    """Why pacman does not install TOOLS and how to open them, in the style of pacman. Each
    message is a single line: the terminal wraps it to its width, also when it is resized."""
    colors = ("\033[1;31m", "\033[1;34m", "\033[1;36m", "\033[1m", "\033[0m") if sys.stdout.isatty() else ("",) * 5
    red, blue, cyan, bold, end = colors
    shown = sorted(tools)[:5]
    for pkg in shown:
        print(f"{red}error:{end} {bold}{pkg}{end} cannot be installed with pacman: it has its own isolated environment")
        # the tool with the name of the package goes first
        _, folder = min(tools_of(pkg, directories=True), key=lambda t: (t[0] != pkg, t[0]))
        run_sh = f"{cyan}{APPS}/{folder}/run.sh{end}"
        # the names that work in a terminal (they are made when the tool is installed)
        names = sorted((tool for tool, _ in tools_of(pkg)), key=lambda name: (name != pkg, name))
        commands = ", ".join(f"{cyan}{name}{end}" for name in names[:3])
        if len(names) > 3:
            commands += f" (and {len(names) - 3} more)"
        if os.path.isdir(os.path.join(env_dir(pkg), "root")):
            print(f"{blue}::{end} It is already installed. Open it with: {commands or run_sh}")
            continue
        print(f"{blue}::{end} To install it, open it from the menu or with: {run_sh}")
        if commands:
            print(f"{blue}::{end} After that, open it with: {commands}")
    more = len(tools) - len(shown)
    if more:
        print(f"{red}error:{end} {more} more isolated tool{'s' if more > 1 else ''} cannot be installed with pacman: "
              "open them from the menu")
    if others:
        print(f"{blue}::{end} Nothing was installed. For the other packages, run pacman again "
              "without the isolated tools")


def guard():
    """For the hook of pacman: the names of the packages come in the standard input."""
    return GUARD_STOP if kept_out(set(sys.stdin.read().split())) else 0


def targets_of(args):
    """The packages that pacman installs with ARGS: none when it searches, lists, downloads or
    works on another system."""
    targets, sync, args = set(), False, list(args)
    while args:
        arg = args.pop(0)
        if arg in WITH_VALUE:
            args = args[1:]
        elif arg.split("=")[0] in OTHER_USE or re.match(r"-[A-Za-z]*[bcghilprsw]", arg):
            return set()
        elif arg == "--sync" or re.match("-[A-Za-z]*S", arg):
            sync = True
        elif not arg.startswith("-"):
            targets.add(arg.split("/")[-1])
    return targets if sync else set()


def ask(args):
    """For "pacman -S PACKAGE..." in a terminal. What this does not see, the hook does."""
    return GUARD_STOP if kept_out(targets_of(args)) else 0
