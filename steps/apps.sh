# shellcheck shell=bash disable=SC2154  # install.sh has the variables
#
# apps.sh - /opt/apps, the directory of the BlackArch tools, and their isolated environments (not run on its own).

APPS=/opt/apps
ENVS=/var/lib/apps/envs

# names of the tool directories in $1 that this installer made: a directory with
# nothing but a run.sh that uses run-lib.sh
apps_ours() {
  local dir=$1
  LC_ALL=C comm -23 \
    <({ grep -lxF -- ". $APPS/.lib/run-lib.sh" "$dir"/*/run.sh 2>/dev/null || true; } | sed "s|^$dir/||; s|/run\.sh\$||" | LC_ALL=C sort) \
    <(find "$dir" -mindepth 2 -maxdepth 2 ! -name run.sh -printf '%h\n' | sed "s|^$dir/||" | LC_ALL=C sort -u)
}

# names of what is in the directory $1, sorted
entries() { find "$1/" -mindepth 1 -maxdepth 1 -printf '%f\n' | LC_ALL=C sort; }

# /opt/apps: one directory per menu tool with its run.sh, which opens the tool
# or installs it first (some in isolated environments, see opt/apps/.lib/env). /opt/apps
# may hold other things: only what this installer made is replaced or deleted
install_apps() {
  msg "Applications directory ($APPS)"
  local src ours skip old
  if [ -e "$APPS/.lib" ] && [ ! -f "$APPS/.lib/run-lib.sh" ]; then
    die "Directory $APPS/.lib is not from this installer: move it somewhere else and run it again"
  fi
  src="$(mktemp -d)"
  python3 -I "$SCRIPT_DIR/scripts/build.py" "$SCRIPT_DIR/opt/apps/.lib/catalog.tsv" "$src" ||
    die "Directories of the tools: they could not be made"
  sudo mkdir -p "$APPS/.bin" "$ENVS"

  # its library: whole, so nothing of an older version stays
  sudo rm -rf "$APPS/.lib.new"
  sudo cp -R "$SCRIPT_DIR/opt/apps/.lib" "$APPS/.lib.new"
  sudo chmod -R go-w,a+rX "$APPS/.lib.new"
  ours="$(apps_ours "$APPS")"
  sudo rm -rf "$APPS/.lib"
  sudo mv "$APPS/.lib.new" "$APPS/.lib"

  # a directory with a tool's name that this installer did not make is left as it is
  skip="$(LC_ALL=C comm -12 <(entries "$src") <(entries "$APPS") \
    | LC_ALL=C comm -23 - <(printf '%s\n' "$ours" .bin | LC_ALL=C sort))"
  # tool directories that are no longer in the menu (not the environments nor the
  # shortcuts in .bin, which belong to what is installed)
  old="$(LC_ALL=C comm -13 <(entries "$src") <(printf '%s\n' "$ours" | sed '/^$/d'))"
  if [ -n "$old" ]; then
    (cd "$APPS" && printf '%s\n' "$old" | sudo xargs -d '\n' rm -rf --)
  fi
  # owned by root and only writable by root
  tar -C "$src" -cf - --mode=go-w,a+rX --anchored --no-wildcards \
    --exclude-from=<(printf '%s\n' "$skip" | sed '/^$/d; s|^|./|') . \
    | sudo tar -C "$APPS" -xf - --no-same-owner
  rm -rf "$src"
  # the shortcuts of directories that are gone
  sudo find -L "$APPS/.bin" -type l -delete
  if [ -n "$skip" ]; then
    warn "Left as they were in $APPS, not from this installer (those menu entries will not work): ${skip//$'\n'/ }"
  fi
  result "The $(apps_ours "$APPS" | wc -l) tools of $APPS"
}

# the files of etc/ and usr/, which connect /opt/apps with the system
connect_apps() {
  # its shortcuts (.bin) at the end of PATH, and of sudo's
  put "$SCRIPT_DIR/etc/profile.d/blackarch-apps.sh" /etc/profile.d/blackarch-apps.sh
  # with a mistake in this file, sudo would stop working
  sudo visudo -cqf "$SCRIPT_DIR/etc/sudoers.d/blackarch-apps" || die "File /etc/sudoers.d/blackarch-apps: it is not valid"
  put "$SCRIPT_DIR/etc/sudoers.d/blackarch-apps" /etc/sudoers.d/blackarch-apps 440
  # pacman does not install the isolated ones in the system: the hook stops it, and
  # /usr/local/bin/pacman says it before pacman asks for confirmation
  put "$SCRIPT_DIR/etc/pacman.d/hooks/blackarch-isolated-tools.hook" /etc/pacman.d/hooks/blackarch-isolated-tools.hook
  put "$SCRIPT_DIR/usr/local/bin/pacman" /usr/local/bin/pacman
}

environments() { sudo python3 -I "$APPS/.lib/env" "$@"; }

update_environments() {
  local outdated pkg code
  msg "Isolated environments"
  if ! outdated="$(environments outdated)"; then
    fail "Search for updates of the isolated tools: the mirrors could not be reached"
    return 0
  fi
  result "Search for updates of the isolated tools"
  for pkg in $outdated; do
    code=0
    environments prepare "$pkg" || code=$?
    case $code in
      0) result "Update of $pkg" ;;
      # exit code 3 of prepare: it needs no environment any more
      3) result "Removal of the isolated environment of $pkg: pacman installs it now, the next time it is opened" ;;
      *) fail "Update of $pkg: its isolated environment could not be rebuilt (the old one stays)" ;;
    esac
  done
}
