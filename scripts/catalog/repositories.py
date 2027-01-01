"""The packages of the repositories."""
import os
import re
import tarfile

REPOSITORIES = ("blackarch", "core", "extra")
# categories that are not of tools; and BlackArch typos
NOT_TYPES = {"config"}
TYPE_ALIAS = {"reocn": "recon"}
# what is not a tool even if it is in /usr/bin (menu-maker's filter, as real
# suffixes; .sh/.py/.pl/.rb files in /usr/bin do run)
NOT_TOOL = (".keep", ".exe", ".applet", ".txt", ".dll", ".conf", ".apk", ".key", ".pem",
            ".bat", ".js", ".cmd", ".dex", ".cache", ".bfd", ".mcld", ".gold", ".xml",
            ".ap_", ".3ps", ".prop", ".gitignore", "a.out", ".jar", ".bin", ".png", ".css",
            ".md", ".app", ".class", ".ps", ".ps1", ".zip",
            ".db", ".json", ".mcpb",
            # a file of the build (ipaudit) and a part of mobius
            "-stamp-h1", "mobius_bin.py")


def fields(text):
    """{field: its lines} of a file of the databases."""
    out, lines = {}, []
    for line in text.splitlines():
        if line.startswith("%") and line.endswith("%"):
            lines = out[line.strip("%")] = []
        elif line:
            lines.append(line)
    return out


def read(path, kind):
    """(directory of the package, fields) of each file KIND of a database."""
    with tarfile.open(path) as database:
        for member in database:
            folder, _, name = member.name.rpartition("/")
            if member.isfile() and name == kind:
                yield folder, fields(database.extractfile(member).read().decode("utf-8", "replace"))


def load_repository(directory, repo):
    """{package: what the .db and the .files of the repository say of it}"""
    files = {folder: f.get("FILES", []) for folder, f in read(os.path.join(directory, repo + ".files"), "files")}
    return {f["NAME"][0]: {"repo": repo, "groups": f.get("GROUPS", []), "files": files.get(folder, []),
                           "version": f["VERSION"][0], "about": f.get("DESC", [""])[0], "url": f.get("URL", [""])[0]}
            for folder, f in read(os.path.join(directory, repo + ".db"), "desc")}


def load(directory, fixes):
    """{package: ...} of all of them. BlackArch wins if a package is in two."""
    packages = {}
    for repo in REPOSITORIES:
        packages = load_repository(directory, repo) | packages
    # the programs that a package lacks and its fix puts in (whoismac, fakenet)
    for name in os.listdir(fixes):
        with open(os.path.join(fixes, name), encoding="utf-8") as f:
            if name in packages:
                packages[name]["files"] += re.findall(r" (usr/bin/\S+)", f.read())
    return packages


def commands_of(package):
    """Executables of a package in /usr/bin, /usr/sbin and /usr/local/bin (and
    /usr/bin/vendor_perl, where Arch puts the Perl ones, such as exiftool; perlbin.sh
    adds it to PATH)."""
    names = (re.fullmatch(r"usr/(?:local/)?s?bin/(?:(?:vendor|site)_perl/)?([^/.][^/]*)", f) for f in package["files"])
    return [m[1] for m in names if m and not m[1].endswith(NOT_TOOL)]


def types_of(package):
    """The types of tool of a BlackArch package: its blackarch-* groups."""
    types = [g.removeprefix("blackarch-") for g in package["groups"] if g.startswith("blackarch-")]
    return [TYPE_ALIAS.get(t, t) for t in types if t not in NOT_TYPES]
