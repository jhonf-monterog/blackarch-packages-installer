"""Builds the environment of a package: pacman downloads its packages, and they are extracted
into a directory of their own instead of the system."""
import os
import shutil
import stat
import subprocess
import sys

from config import DB, FORMAT, MOUNTS
from fallback import write_fallback_bin, write_sitecustomize
from fixes import fixes_id
from layer import run_scripts
from place import recover, replace
from plan import Plan
from repos import Repos, pacman_conf, sync
from shims import make_shims, remove_shims
from state import env_dir, installed_versions, is_current, missing_libs, read_meta, short_version

NOT_FILES = (".PKGINFO", ".BUILDINFO", ".MTREE", ".INSTALL", ".CHANGELOG")
# exit code of prepare when pacman installs the package, without an environment
NOT_ISOLATED = 3


class NotBuilt(Exception):
    """Why the environment is not built, and the exit code that says it."""

    def __init__(self, why="", code=1):
        super().__init__(why)
        self.code = code


def pacman(*args):
    print("+ pacman " + " ".join(args), flush=True)
    if subprocess.run(["pacman", *args]).returncode != 0:
        raise NotBuilt  # pacman has already said why


def plan_of(pkg):
    """What goes into the environment, with the repositories up to date."""
    if not sync(DB, 300):
        raise NotBuilt("The mirrors could not be reached (see /etc/pacman.d/mirrorlist)")
    repos = Repos(DB)
    if pkg not in repos.pkgs:
        raise NotBuilt(f"{pkg} is not in pacman's repositories", 2)
    plan = Plan(repos, pkg)
    if not plan.isolated:
        raise NotBuilt(f"{pkg} is not isolated: install it with pacman", NOT_ISOLATED)
    return plan


def install_system(plan):
    """Installs what the environment uses of the system. Returns the packages that are there
    only because of this environment."""
    have = installed_versions(plan.system)
    new = [p for p in plan.system if p not in have]
    # what an earlier build installed system-wide for this environment and it still uses
    earlier = set((read_meta(plan.pkg) or {}).get("system", "").split()) & set(plan.system)
    if new:
        # pacman marks the packages it is given as explicitly installed (as dependencies,
        # "pacman -Qdt" would list them as orphans, since no installed package requires
        # them) and what they pull in as dependencies, which can go when they go
        pacman("-S", "--needed", "--noconfirm", *new)
    return sorted(earlier | set(new))


def interpreter_versions(plan):
    """Packages made for another version of the interpreter do not work with the installed one."""
    have = installed_versions(plan.interpreters)
    old = [i for i in plan.interpreters
           if short_version(have.get(i, "")) != short_version(plan.repos.pkgs[i]["version"])]
    if old:
        raise NotBuilt(f"{plan.pkg} needs a newer {', '.join(old)}: upgrade the system first (system > update)", 4)
    return have


def extract(plan, root, scripts):
    """The packages of the environment in ROOT, and their install scripts in SCRIPTS."""
    # download them without installing, checking their signatures
    pacman("-Sw", "--dbpath", DB, "--noconfirm", "--nodeps", "--nodeps", *plan.env)
    caches = [d.strip() for d in pacman_conf("CacheDir").splitlines() if d.strip()] or ["/var/cache/pacman/pkg/"]
    for p in plan.env:
        name = plan.repos.pkgs[p]["filename"]
        file = next((f for f in (os.path.join(d, name) for d in caches) if os.path.exists(f)), None)
        if not file:
            raise NotBuilt(f"{name} is not in pacman's cache")
        excludes = [word for name in NOT_FILES for word in ("--exclude", name)]
        if subprocess.run(["bsdtar", "-xpf", file, "-C", root, *excludes]).returncode != 0:
            raise NotBuilt(f"{name} could not be extracted")
        # its install script, if it has one (pacman runs it after installing)
        script = os.path.join(scripts, p)
        with open(script, "wb") as f:
            r = subprocess.run(["bsdtar", "-xOf", file, ".INSTALL"], stdout=f, stderr=subprocess.DEVNULL)
        if r.returncode != 0 or os.path.getsize(script) == 0:
            os.remove(script)


def check_libraries(plan, root, versions):
    """New packages can need newer libraries than the system's: then the old ones stay.
    Returns the libraries that are missing."""
    missing = missing_libs(root)
    before = read_meta(plan.pkg)
    if before and is_current(plan.pkg) and missing - set(before.get("missing", "").split()):
        with open(os.path.join(env_dir(plan.pkg), "held.txt"), "w", encoding="utf-8") as f:
            f.write(versions)
        raise NotBuilt(f"The new version of {plan.pkg} needs newer libraries: "
                       "upgrade the system first (system > update)", 4)
    return missing


def write_meta(tmp, **values):
    with open(os.path.join(tmp, "env.txt"), "w", encoding="utf-8") as f:
        f.writelines(f"{key}={value}\n" for key, value in values.items())


def world_writable(root):
    """The environment's files and directories that anyone may write (installed
    with pacman, a user could write there), without the ones inside another."""
    out = []
    for top in MOUNTS:
        base = os.path.join(root, top)
        for dirpath, dirnames, filenames in os.walk(base):
            if dirpath != base and os.lstat(dirpath).st_mode & 0o002:
                out.append("/" + os.path.relpath(dirpath, root))
                dirnames[:] = []
                continue
            for f in filenames:
                st = os.lstat(os.path.join(dirpath, f))
                if stat.S_ISREG(st.st_mode) and st.st_mode & 0o002:
                    out.append("/" + os.path.relpath(os.path.join(dirpath, f), root))
    return out


def build(pkg, tmp):
    """Builds the environment in TMP and, when it is complete, puts it in its place."""
    plan = plan_of(pkg)
    system = install_system(plan)
    interpreters = interpreter_versions(plan)
    root, scripts = os.path.join(tmp, "root"), os.path.join(tmp, "install")
    os.makedirs(root)
    os.makedirs(scripts)
    extract(plan, root, scripts)
    if not run_scripts(tmp, pkg, [(p, plan.repos.pkgs[p]["version"]) for p in plan.env]):
        raise NotBuilt

    versions = " ".join(f"{p}={plan.repos.pkgs[p]['version']}" for p in plan.env)
    missing = check_libraries(plan, root, versions)
    write_meta(tmp, format=FORMAT, package=pkg,
               interpreters=" ".join(f"{i}={short_version(v)}" for i, v in sorted(interpreters.items())),
               env=versions, fixes=fixes_id(plan.env), system=" ".join(system),
               # libraries that were already missing when it was built (update only looks for new ones)
               missing=" ".join(sorted(missing)))
    with open(os.path.join(tmp, "world-writable.txt"), "w", encoding="utf-8") as f:
        f.writelines(p + "\n" for p in world_writable(root))
    final = env_dir(pkg)
    write_sitecustomize(tmp, final, interpreters)
    write_fallback_bin(tmp, root, final)
    replace(tmp, final)
    make_shims(pkg)
    print(f"Environment for {pkg} ready: {len(plan.env)} packages in {final}")


def remove(pkg):
    """Deletes the environment of PKG and its shortcuts."""
    remove_shims(pkg)
    if os.path.exists(env_dir(pkg)):
        shutil.rmtree(env_dir(pkg))


def prepare(pkg):
    """Creates or rebuilds the environment of PKG. If something fails, the old one stays. If PKG
    is not isolated any more (it had a fix, and it does not need it now), the old one goes:
    pacman installs the package the next time that the tool is opened."""
    tmp = env_dir(pkg) + f".new-{os.getpid()}"
    try:
        recover(pkg)
        build(pkg, tmp)
    except NotBuilt as failure:
        if failure.code == NOT_ISOLATED and os.path.isdir(env_dir(pkg)):
            remove(pkg)
            print(f"{pkg} is installed with pacman now: its isolated environment was removed")
        elif str(failure):
            print(failure, file=sys.stderr)
        return failure.code
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0
