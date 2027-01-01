"""What pacman does after installing a package, inside an environment: its install script. And
the fixes."""
import contextlib
import os
import shutil
import subprocess
import sys

from config import LIB, MOUNT_SETS, MOUNTS
from fixes import FIXED


class Layer:
    """Runs commands on top of the system, with the environment as the layer that takes what they
    write. They have a /tmp of their own: nobody else can write in it while root uses it."""

    def __init__(self, root, work):
        self.root, self.work = root, work
        self.dirs = None
        if shutil.which("bwrap"):
            self.dirs = next((dirs for dirs in MOUNT_SETS if self.run(["true"], dirs, subprocess.DEVNULL)), None)

    def run(self, cmd, dirs=None, stderr=None):
        """Whether CMD ends well. False too if nothing can be mounted here."""
        dirs = dirs or self.dirs
        if not dirs:
            return False
        self.clean()
        tmp = os.path.join(self.work, "tmp")
        os.makedirs(tmp)
        os.chmod(self.work, 0o700)
        os.chmod(tmp, 0o1777)
        args = ["bwrap", "--dev-bind", "/", "/", "--bind", tmp, "/tmp"]
        for d in dirs:
            upper, work = os.path.join(self.root, d), os.path.join(self.work, d)
            os.makedirs(upper, exist_ok=True)
            os.makedirs(work)
            args += ["--overlay-src", "/" + d, "--overlay", upper, work, "/" + d]
        return subprocess.run([*args, "--chdir", "/", "--", *cmd], stderr=stderr).returncode == 0

    def clean(self):
        shutil.rmtree(self.work, ignore_errors=True)


def run_scripts(tmp, pkg, pkgs):
    """Runs the post_install of each package. Some create a virtualenv in /usr/share/TOOL and
    install its libraries there with pip, others print instructions. Then, the fixes, with the
    one of PKG at the end. False if a fix failed: without it, the tool does not open."""
    root = os.path.join(tmp, "root")
    layer = Layer(root, os.path.join(tmp, "work-install"))
    for p, version in pkgs:
        script = os.path.join(tmp, "install", p)
        if not os.path.exists(script):
            continue
        print(f"==> Install script of {p}", flush=True)
        if not layer.run(["bash", "-c", '. "$1" && if declare -F post_install >/dev/null; then post_install "$2"; fi',
                          "bash", script, version]):
            print(f"==> WARNING: the install script of {p} did not run or failed; the environment stays as it is",
                  file=sys.stderr)
    failed = None
    for p in sorted(FIXED & {p for p, _ in pkgs}, key=lambda p: (p == pkg, p)):
        print(f"==> Fix of {p}", flush=True)
        if not layer.run(["bash", "-euo", "pipefail", "-c", '. "$1/fixes.sh"; . "$1/fixes/$2"', "bash", LIB, p]):
            failed = p
            print(f"==> ERROR: what {p} needs could not be installed", file=sys.stderr)
            break
    layer.clean()
    for d in MOUNTS:
        with contextlib.suppress(OSError):
            os.rmdir(os.path.join(root, d))  # only if it stayed empty
    return failed is None
