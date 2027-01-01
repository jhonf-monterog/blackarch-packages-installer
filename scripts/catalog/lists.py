"""The lists written by hand, in lists/: what the repositories do not say. Each one explains its
columns at its beginning."""
import os
import re

LISTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lists")


def rows(name):
    with open(os.path.join(LISTS, name), encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f if line.strip() and not line.startswith("#")]


def officials():
    """{package: types}"""
    return {package: [t for t in types.split() if t != "*"] for package, types in rows("officials.tsv")}


def extra_tools():
    """[(tool, package, what it opens, types)]"""
    return [(tool, package, opens, " ".join(types).split())
            for tool, package, opens, *types in rows("extra-tools.tsv")]


def broken():
    """{(tool, package): (why, tool to use instead or "")} of the tools that do not open."""
    return {(tool, package): (why, "".join(instead)) for tool, package, why, *instead in rows("broken.tsv")}


def links():
    """{package: page}"""
    return dict(rows("links.tsv"))


def help_flags():
    """{tool: options} and {tool: directory} (the "cd" entries)."""
    options, directories = {}, {}
    with open(os.path.join(LISTS, "help-flags.txt"), encoding="utf-8") as f:
        for line in f:
            tool, _, rest = line.rstrip("\n").partition(" ")
            if not tool:
                continue
            rest = rest.strip().rstrip(";").strip()
            m = re.match(r"cd (\S+?)/?(?: ;|$)(.*)", rest)
            if not m:
                # darkd0rk3r deleted its results right after running
                options[tool] = re.sub(r"\s*;\s*rm -rf \S+", "", rest)
                continue
            after = m[2].strip(" ;")
            # "recon-ng cd /usr/share/recon-ng ; ./recon-ng -h": it is in /usr/bin nowadays
            if after.startswith("./"):
                options[tool] = after.partition(" ")[2]
            else:
                directories[tool] = m[1]
    return options, directories
