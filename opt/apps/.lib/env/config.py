"""Where things are, and what is isolated."""
import os

APPS = "/opt/apps"
LIB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENVS = "/var/lib/apps/envs"
DB = "/var/lib/apps/db"
# shortcuts to the isolated tools; /etc/profile.d/blackarch-apps.sh puts this
# directory at the end of PATH, so inside the environment the real /usr/bin wins
SHIMS = f"{APPS}/.bin"
# how environments are built: when a change of this program needs the existing
# environments to be built again, this number goes up and they are rebuilt
FORMAT = 1
# installed system-wide; an environment is rebuilt when one of them changes version.
# A package that runs one of these is isolated
INTERPRETERS = ("python", "perl", "ruby")
# installed system-wide too, but a package that uses them is only isolated if it
# also uses node-* or haskell-* libraries
RUNTIMES = ("nodejs", "npm", "ghc-libs")
# not part of Arch any more: it goes into each environment that needs it
ENV_INTERPRETERS = ("python2",)
# environment directories that are mounted on top of the system ones. /etc cannot always be
# mounted (in Docker it has files mounted on top): then, the others
MOUNTS = ("usr", "etc", "opt")
MOUNT_SETS = (MOUNTS, ("usr", "opt"))
