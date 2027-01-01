"""The tools of the menu: what each one opens and its types."""
import collections
import dataclasses
import re
import sys

import lists
from repositories import commands_of, types_of

SAFE_NAME = re.compile(r"^[A-Za-z0-9_+@][A-Za-z0-9._+@-]*$")


@dataclasses.dataclass
class Tool:
    """A row of the catalog."""
    directory: str   # its directory in /opt/apps
    name: str
    package: str
    repository: str
    command: str     # what it runs without arguments, or "" if it opens a directory
    opens: str       # the directory that it opens, or ""
    types: list


def warn(text):
    print(f"warning: {text}", file=sys.stderr)


class Finder:
    """Gathers the tools. The first one with a name in a type is the one that stays."""

    def __init__(self, packages):
        self.packages = packages
        self.broken = lists.broken()
        self.options, self.directories = lists.help_flags()
        # (type, tool) -> (package, directory or "", command or "" for the one in help-flags.txt)
        self.found = {}

    def add(self, types, tool, package, directory="", command=""):
        if SAFE_NAME.match(tool) and (tool, package) not in self.broken:
            for kind in types:
                self.found.setdefault((kind, tool), (package, directory, command))

    def extra_tools(self, extra):
        for tool, package, opens, types in extra:
            p = self.packages.get(package)
            directory, command = what_it_opens(p, opens) if p else ("", "")
            if directory or command:
                self.add(types or types_of(p), tool, package, directory, command)
            else:
                warn(f"{tool} (extra-tools.tsv): {package} does not have {opens}")

    def blackarch(self):
        for name, p in self.packages.items():
            if p["repo"] == "blackarch":
                for tool in commands_of(p):
                    self.add(types_of(p), tool, name)

    def officials(self, officials):
        for name, types in officials.items():
            if name not in self.packages:
                warn(f"{name} (officials.tsv) is no longer in the repositories")
                continue
            for tool in commands_of(self.packages[name]):
                self.add(types, tool, name)

    def help_flags(self, extra):
        """The "cd" entries: the directory belongs to a BlackArch package."""
        # by name or by directory: extra-tools.tsv can give one another name (pmap-windows)
        known = {x for tool, _, opens, _ in extra for x in (tool, opens)}
        directories = {tool: d for tool, d in self.directories.items() if not {tool, d} & known}
        wanted = {d.lstrip("/") + "/" for d in directories.values()}
        owners = collections.defaultdict(set)
        for name, p in self.packages.items():
            if p["repo"] == "blackarch":
                for f in wanted.intersection(p["files"]):
                    owners[f].add(name)
        for tool, d in directories.items():
            for name in owners[d.lstrip("/") + "/"]:
                self.add(types_of(self.packages[name]), tool, name, d)

    def tools(self):
        """One directory in /opt/apps for each tool; if two packages have one with the same name,
        the second one is TOOL@PACKAGE."""
        variants = collections.defaultdict(lambda: collections.defaultdict(list))
        for (kind, tool), what in self.found.items():
            variants[tool][what].append(kind)
        for tool, ways in variants.items():
            ordered = sorted(ways, key=lambda w: (self.packages[w[0]]["repo"] != "blackarch", bool(w[1]), w[0]))
            for i, (package, directory, command) in enumerate(ordered):
                yield Tool(f"{tool}@{package}" if i else tool, tool, package, self.packages[package]["repo"],
                           "" if directory else command or f"{tool} {self.options.get(tool, '')}".strip(), directory,
                           sorted(ways[package, directory, command]))


def what_it_opens(package, opens):
    """(directory, command) of a line of extra-tools.tsv; both empty if the package lacks it."""
    words = opens.split()
    if opens.startswith("/"):
        if opens.lstrip("/") + "/" in package["files"]:
            return opens, ""
        if words[0].lstrip("/") in package["files"]:
            return "", re.sub(r"^/usr/bin/(?=[^/]+$)", "", opens)
        return "", ""
    if " /" in opens:
        return "", opens if words[1].lstrip("/") in package["files"] else ""
    python, module = words
    return "", (f"{python} -i -c 'import {module}; "
                f'print("The library {module} is loaded. For its help: help({module})")\'')


def find(packages):
    """All the tools, sorted by name."""
    finder, extra = Finder(packages), lists.extra_tools()
    finder.extra_tools(extra)
    finder.blackarch()
    finder.officials(lists.officials())
    finder.help_flags(extra)
    return sorted(finder.tools(), key=lambda t: (t.name.lower(), t.directory))
