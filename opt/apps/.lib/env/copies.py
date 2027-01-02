"""A user's own copies of what a package lets anyone write (logs, settings): the tool gets them
in the place of the package's files. (Without root, overlayfs cannot copy root's files up into
a layer of the user's.) A copy follows the package as root's layer of writes does: what the
user changed or deleted stays, and the rest is what the environment has today."""
import filecmp
import json
import os
import shutil
import stat

from state import env_dir


def inside(top, rel):
    return os.path.join(top, rel) if rel else top


def is_dir(path):
    return os.path.isdir(path) and not os.path.islink(path)


def walk(top, rel=""):
    """Everything under TOP: the path inside TOP ("" is TOP itself) and the lstat of each thing."""
    try:
        st = os.lstat(inside(top, rel))
        names = sorted(os.listdir(inside(top, rel))) if stat.S_ISDIR(st.st_mode) else []
    except OSError:
        return
    yield rel, st
    for name in names:
        yield from walk(top, os.path.join(rel, name))


def seen(sources):
    """{path: where it is} of what the tool sees today: the package's files (the first of
    SOURCES) and, on top, what root has written (the layers of its writes)."""
    out = {}
    for src in sources:
        for rel, st in walk(src):
            if rel in out and is_dir(out[rel]) and not stat.S_ISDIR(st.st_mode):
                # in the place of a directory: what was in it is not seen any more
                out = {r: p for r, p in out.items() if not r.startswith(rel + "/" if rel else "")}
            out.pop(rel, None)
            # not a character device, which is how overlayfs marks what root deleted
            if stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode):
                out[rel] = inside(src, rel)
    return out


def mark(path):
    """What tells that a file is still the one that was copied: its size and the time of its
    last change."""
    st = os.lstat(path)
    return [st.st_size, st.st_mtime_ns]


def same(a, b):
    if os.path.islink(a) or os.path.islink(b):
        return os.path.islink(a) and os.path.islink(b) and os.readlink(a) == os.readlink(b)
    return filecmp.cmp(a, b, shallow=False)


def bring(mine, today, old):
    """Brings the copy MINE up to date with TODAY (see seen). OLD: the marks of the files that
    were copied the last time. Returns the marks of now."""
    marks = {}
    for rel in sorted(today):
        src, dst = today[rel], inside(mine, rel)
        try:
            if is_dir(src):
                if not os.path.lexists(dst) and rel not in old:
                    os.makedirs(dst)
                    shutil.copystat(src, dst)
                marks[rel] = None
            elif is_dir(dst) or (rel in old if not os.path.lexists(dst) else
                                 mark(dst) != old.get(rel) and not same(src, dst)):
                marks[rel] = old.get(rel)  # the user changed it or deleted it: it stays like that
            else:
                if os.path.lexists(dst):
                    os.remove(dst)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst, follow_symlinks=False)
                marks[rel] = mark(dst)
        except OSError:
            continue  # a file of root that this user cannot read
    for rel in set(old) - set(today):  # the package does not have it any more
        dst = inside(mine, rel)
        if old[rel] and os.path.lexists(dst) and not is_dir(dst) and mark(dst) == old[rel]:
            os.remove(dst)
    return marks


def user_copies(pkg, root, own, shown):
    """[(the copy of this user, the path that it takes the place of)]. OWN: where this user's
    writes go. SHOWN: the layers of root's writes. The copies are brought up to date when the
    environment has been built again."""
    try:
        with open(os.path.join(env_dir(pkg), "world-writable.txt"), encoding="utf-8") as f:
            paths = [line.rstrip("\n") for line in f if line.strip()]
    except OSError:
        return []
    record = os.path.join(own, "copies.json")
    try:
        with open(record, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    now = {"built": os.stat(os.path.join(env_dir(pkg), "env.txt")).st_mtime_ns, "marks": saved.get("marks", {})}
    for p in paths:
        mine = os.path.join(own, "copies") + p
        if saved.get("built") != now["built"] or not os.path.lexists(mine):
            old = now["marks"].get(p, {}) if os.path.lexists(mine) else {}
            now["marks"][p] = bring(mine, seen([root + p, *(w + "/upper" + p for w in shown)]), old)
    if paths and now != saved:
        os.makedirs(own, exist_ok=True)
        with open(f"{record}.{os.getpid()}", "w", encoding="utf-8") as f:
            json.dump(now, f)
        os.replace(f"{record}.{os.getpid()}", record)
    return [(os.path.join(own, "copies") + p, p) for p in paths if os.path.lexists(os.path.join(own, "copies") + p)]
