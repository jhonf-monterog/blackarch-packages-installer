# shellcheck shell=sh disable=SC2016,SC2046,SC2086 # $ENVIRONMENT, $PROGRAM and what it needs can be several words
# run-lib.sh - sourced by the run.sh scripts in /opt/apps (not run on its own).
#
# Each run.sh sets TOOL, PACKAGE, COMMAND and DIRECTORY and sources this
# file, which installs the tool if it is missing, updates it if there is a new
# version, and opens it:
#   - Python, Perl and Ruby tools, and the ones with Node or Haskell libraries,
#     go into an isolated environment (see env/) and are updated here;
#   - everything else is installed with pacman, like any BlackArch or Arch package.
#     Arch does not support upgrading a single package: if there is a new version,
#     it says so, and system > update installs it.
#
# Usage: run.sh [tool arguments]
#        run.sh             without arguments: the same as the BlackArch menu
#                           (usually the tool's help)
#        run.sh --install   install it if it is missing, without opening it
#        run.sh --remove    delete the isolated environment (or uninstall the package)
#        run.sh --menu      used by the Openbox menu: when the tool exits, a shell
#                           stays open (inside the environment, if it has one)

# the program it runs: TOOL, except in tools without a command of their own (a Python
# library opens python) or whose file is not executable ("bash /usr/share/...")
PROGRAM="${COMMAND%% *}"
case "$COMMAND" in
  "bash /"* | "ruby /"*) PROGRAM="$PROGRAM /${COMMAND#* /}"; PROGRAM="${PROGRAM%% -*}" ;;
esac

LIB=/opt/apps/.lib
ENVS=/var/lib/apps/envs
ENVIRONMENT="python3 -I $LIB/env"

menu=0
action=open
case "${1:-}" in
  --menu) menu=1; shift ;;
  --install) action=install; shift ;;
  --remove) action=remove; shift ;;
esac

msg() { printf '\033[1;32m==>\033[0m \033[1m%s\033[0m\n' "$*" >&2; }
warn() { printf '\033[1;33m==>\033[0m %s\n' "$*" >&2; }

# no terminal at all (a keyboard shortcut or a launcher): open a urxvt. With a pipe or a file in
# the place of the keyboard ("cat urls.txt | TOOL"), it is still in its terminal. And with a
# pipe and no terminal, a program reads what it says (another tool, a script, "ssh -X HOST TOOL")
in_terminal() { [ -t 0 ] || [ -t 1 ] || [ -t 2 ] || (: < /dev/tty) 2>/dev/null; }
in_pipe() { [ -p /dev/stdin ] || [ -p /dev/stdout ]; }
if ! in_terminal && ! in_pipe && [ -n "${DISPLAY:-}" ] && command -v urxvt >/dev/null 2>&1; then
  exec urxvt -title "$TOOL" -e "$0" --menu "$@"
fi

as_root() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1 && sudo -v 2>/dev/null; then
    sudo "$@"
  else
    echo "The root password is needed:"
    su root -c "$*"
  fi
}

# when opened from the menu, leave a shell open; inside the environment if there is one
finish() {
  [ $menu -eq 1 ] || exit "${1:-0}"
  if [ "${mode:-}" = isolated ]; then
    msg "You are inside the isolated environment of $PACKAGE: you can use $TOOL here, but not sudo. Leave with exit."
    exec $ENVIRONMENT run "$PACKAGE" -- "${SHELL:-/bin/bash}"
  fi
  exec "${SHELL:-/bin/bash}"
}

# create or rebuild the isolated environment (its messages stay out of the tool's output)
prepare() { as_root $ENVIRONMENT prepare "$PACKAGE" >&2; }

# some programs can only be run by root (rkhunter, voipong, kismet_cap_*...)
root_only() {
  for f in "$ENVS/$PACKAGE/root/usr/bin/$TOOL" "/usr/bin/$TOOL"; do
    if [ -f "$f" ] && [ ! -x "$f" ] && [ -n "$(find -L "$f" -perm /111)" ]; then return 0; fi
  done
  return 1
}

# others do run, but stop at once without root: they write into their own directory
needs_root() { root_only || grep -qxF "$TOOL" "$LIB/root.txt"; }

# the file of a program of PATH. "command -v" also finds the functions of this script, and a
# tool can have the name of one (prepare)
program_file() (
  IFS=:
  set -f
  for d in $PATH; do
    if [ -f "${d:-.}/$1" ] && [ -x "${d:-.}/$1" ]; then echo "${d:-.}/$1"; exit 0; fi
  done
  exit 1
)

on_system() {
  if [ -n "$DIRECTORY" ]; then
    [ -d "$DIRECTORY" ]
    return
  fi
  if [ "$PROGRAM" != "$TOOL" ]; then
    [ "${BLACKARCH_ENV:-}" = "$PACKAGE" ] || pacman -Q "$PACKAGE" >/dev/null 2>&1
    return
  fi
  ! root_only || return 0
  p="$(program_file "$TOOL")" || return 1
  # a shortcut in /opt/apps/.bin to an isolated environment does not count
  ! grep -qs '^# shortcut from /opt/apps' "$p"
}

install_tool() {
  msg "Installing $TOOL"
  case "$($ENVIRONMENT type "$PACKAGE")" in
    isolated) prepare ;;
    system) as_root pacman -S --needed --noconfirm "$PACKAGE" $($ENVIRONMENT needs "$PACKAGE") >&2 ;;
    *) warn "$PACKAGE is not in pacman's database."; false ;;
  esac
}

# --- actions ----------------------------------------------------------------

if [ "$action" = remove ]; then
  if [ -d "$ENVS/$PACKAGE" ]; then
    as_root $ENVIRONMENT remove "$PACKAGE"
  elif pacman -Q "$PACKAGE" >/dev/null 2>&1; then
    as_root pacman -Rs "$PACKAGE"
  else
    echo "$PACKAGE is not installed."
  fi
  exit
fi

mode=""
if [ "${BLACKARCH_ENV:-}" = "$PACKAGE" ]; then
  # already inside its environment (for example, in the shell the menu leaves open)
  ! on_system || mode=system
elif [ -d "$ENVS/$PACKAGE" ]; then
  mode=isolated
  $ENVIRONMENT check "$PACKAGE"
  case $? in
    10) msg "Updating $TOOL"
        prepare || warn "$TOOL could not be updated: opening the version that was there." ;;
    11) msg "Rebuilding $TOOL for the current system"
        prepare || mode="" ;;
  esac
  # pacman installs its package now, and prepare has removed the environment
  if [ ! -d "$ENVS/$PACKAGE" ]; then
    mode=""
    if install_tool && on_system; then mode=system; fi
  fi
elif on_system; then
  mode=system
  $ENVIRONMENT check "$PACKAGE"
  # it was installed before knowing everything that it needs
  [ $? -ne 11 ] || install_tool || warn "What $TOOL needs could not be installed: it may not open."
  [ ! -d "$ENVS/$PACKAGE" ] || mode=isolated
elif install_tool; then
  if [ -d "$ENVS/$PACKAGE" ]; then mode=isolated
  elif on_system; then mode=system
  fi
fi

if [ -z "$mode" ]; then
  warn "$TOOL could not be installed. Use system > update in the menu and open it again."
  finish 1
fi
[ "$action" != install ] || exit 0

if [ -n "$DIRECTORY" ]; then
  # tools that are a directory (Windows binaries, loose scripts): a shell in it
  [ $menu -eq 1 ] || msg "$TOOL is a directory: $DIRECTORY. Leave with exit."
  if [ "$mode" = isolated ]; then
    exec $ENVIRONMENT run "$PACKAGE" -- sh -c 'cd "$1" && ls && exec "${SHELL:-/bin/bash}"' sh "$DIRECTORY"
  fi
  cd "$DIRECTORY" && ls && exec "${SHELL:-/bin/bash}"
  finish 1
fi

if [ $# -gt 0 ]; then
  set -- $PROGRAM "$@"
else
  set -- sh -c "$COMMAND"
fi
[ "$mode" != isolated ] || set -- $ENVIRONMENT run "$PACKAGE" -- "$@"
! needs_root || set -- sudo "$@"
if [ $menu -eq 1 ]; then
  (exec "$@")   # exec: the program, and not a function of this script with its name
  finish $?
fi
exec "$@"
