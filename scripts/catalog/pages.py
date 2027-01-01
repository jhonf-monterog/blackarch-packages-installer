"""The list of tools: tools/TYPE.md, a page for each type, and the end of README.md."""
import collections
import os
import re
import shutil

import lists
from repositories import types_of

TITLE = "## Tools by type\n"  # from here to the end, README.md is generated
RECIPE = "https://github.com/BlackArch/blackarch/tree/master/packages/"  # for tools without a page
INSTALLED, REMOVED = "✅", "❌"
SPACE = "\N{NO-BREAK SPACE}"


def text(s):
    return re.sub(r"([\\|*_`\[\]~$<&])", r"\\\1", s)


def types_of_packages(packages):
    """{package: its types} of the packages that should have tools."""
    types = {name: types_of(p) for name, p in packages.items() if p["repo"] == "blackarch"}
    written = [*lists.officials().items(), *((package, t) for _, package, _, t in lists.extra_tools())]
    for name, by_hand in written:
        if name in packages and not types.get(name):
            types[name] = by_hand
    return {name: set(t) for name, t in types.items() if t}


class Pages:
    def __init__(self, packages):
        self.packages = packages
        self.links = lists.links()
        self.rows = collections.defaultdict(list)   # {type: [(name, row)]}
        self.count = collections.Counter()

    def add(self, types, tool, package, symbol, state):
        """A row in the page of each type, as in the menu."""
        p = self.packages[package]
        url = self.links.get(package, p["url"])
        if not re.match(r"https?://", url):
            url = RECIPE + package
        url = re.sub(r"[()|\s]", lambda m: f"%{ord(m[0]):02X}", url)
        about = p["about"] + (f" (a tool of {package})" if tool != package else "")
        row = f"|[{text(tool)}]({url})|{text(p['version'])}|{text(about)}|{symbol}{SPACE}{state}|\n"
        for kind in types:
            self.rows[kind].append(((tool.lower(), tool), row))
            self.count[kind, symbol] += 1

    def write(self, directory):
        """A page for each type. Returns the rows of the table of types."""
        shutil.rmtree(directory, ignore_errors=True)
        os.makedirs(directory)
        table = ""
        for kind in sorted(self.rows):
            installed, removed = self.count[kind, INSTALLED], self.count[kind, REMOVED]
            table += f"|[{kind}](tools/{kind}.md)|{installed:,}|{removed or ''}|\n"
            with open(os.path.join(directory, kind + ".md"), "w", encoding="utf-8") as f:
                f.write(f"# {kind}\n\n✅ {installed:,} installed · ❌ {removed} removed · "
                        "[All the types](../README.md#tools-by-type)\n\n"
                        "|Name|Version|Description|State|\n|---|---|---|---|\n")
                f.writelines(row for _, row in sorted(self.rows[kind], key=lambda r: r[0]))
        return table


def write(root, packages, tools, date):
    """ROOT: this repository. DATE: the one of the repositories."""
    broken, types, pages = lists.broken(), types_of_packages(packages), Pages(packages)
    for tool in tools:
        pages.add(tool.types, tool.name, tool.package, INSTALLED, "Installed")
    for (tool, package), (why, instead) in broken.items():
        if package in types:
            pages.add(types[package], tool, package, REMOVED,
                      f"Removed: {text(why)}" + (f". Use {text(instead)}" if instead else ""))
        else:
            print(f"warning: {package} (broken.tsv) is no longer in the repositories")
    table = pages.write(os.path.join(root, "tools"))
    rest = sorted(set(types) - {tool.package for tool in tools} - {package for _, package in broken})

    readme = os.path.join(root, "README.md")
    with open(readme, encoding="utf-8") as f:
        before = f.read().split(TITLE)[0]
    with open(readme, "w", encoding="utf-8") as f:
        in_menu = len({tool.name for tool in tools})
        f.write(before + TITLE + f"""
The {in_menu:,} tools of the menu, and the {len(broken)} that were removed. Each type has a page with the name,
the version, the description and the state of its tools. A tool with several types is in each of them,
as in the menu.

- ✅ **Installed**: it is in the menu, and it is installed the first time it is opened.
- ❌ **Removed**: it is not in the menu, because it does not open. If another tool of the menu does the
  same, it says which one.

|Type|✅ Installed|❌ Removed|
|---|--:|--:|
{table}
They come from the packages of [blackarch.org/tools](https://blackarch.org/tools), and a package may bring
several. The versions are the ones in the repositories on {date}. `scripts/catalog` writes this list.

The other {len(rest)} packages of BlackArch have nothing to open, because they are drivers, libraries,
plugins, documentation or groups of packages: {', '.join(rest)}.
""")
