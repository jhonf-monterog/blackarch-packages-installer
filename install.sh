#!/usr/bin/env bash
#
# install.sh - the software of a freshly installed Arch Linux: everything that
# comes from pacman, the AUR or BlackArch.
#
#   1. upgrades the whole system (pacman, and the AUR packages with yay)
#   2. adds the BlackArch repository (strap.sh) and installs yay
#   3. installs /opt/apps: one directory per BlackArch tool with its run.sh,
#      which opens the tool or installs it first (some in isolated environments)
#   4. installs the packages of packages.conf, also the ones of the desktop, and the guest
#      tools of a virtual machine
#   5. rebuilds the isolated environments that are out of date
#
# Each step is in a file of steps/. blackarch-bootstrap runs this script, as your user,
# before the Openbox layer. It can be run again: that is how the system is updated.

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
. "${COMMON:?Run blackarch-bootstrap, which runs this module}"
. "$SCRIPT_DIR/steps/system.sh"
. "$SCRIPT_DIR/steps/repository.sh"
. "$SCRIPT_DIR/steps/aur.sh"
. "$SCRIPT_DIR/steps/apps.sh"
. "$SCRIPT_DIR/steps/packages.sh"
. "$SCRIPT_DIR/steps/machine.sh"

# one of the first [core] mirrors answers: when one does not, pacman goes on to the next
check_network() {
  local mirror mirrors
  mapfile -t mirrors < <(pacman-conf --repo core Server 2>/dev/null | head -n 5)
  [ ${#mirrors[@]} -gt 0 ] || return 0
  for mirror in "${mirrors[@]}"; do
    if curl -fsS --connect-timeout 10 --max-time 30 -o /dev/null "$mirror/core.db" 2>/dev/null; then return 0; fi
  done
  die "Cannot reach the mirrors (the first one is ${mirrors[0]}): check the network and /etc/pacman.d/mirrorlist"
}

read_packages "$SCRIPT_DIR/packages.conf"
check_network
upgrade_system
setup_blackarch_repo
install_yay
upgrade_aur
install_apps
connect_apps
install_pacman_packages
setup_virtual_machine
install_aur_packages
update_environments
check_kernel
[ "$FAILED" -eq 0 ] || exit 2
