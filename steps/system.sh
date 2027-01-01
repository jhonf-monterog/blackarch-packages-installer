# shellcheck shell=bash disable=SC2154  # install.sh has the variables
#
# system.sh - the system: pacman, its repositories and the upgrade (not run on its own).

# what this installer and /opt/apps use: makepkg for the AUR, and python and
# bubblewrap for the isolated environments (opt/apps/.lib/env)
PKGS_BASE=(base-devel git curl python bubblewrap)

# pacman without questions
pac() { sudo pacman --noconfirm --needed "$@"; }

# the keyring goes first: newer packages can be signed by keys an old install lacks.
# pacman downloads the whole upgrade before installing any of it
upgrade_system() {
  local p
  msg "Upgrading the system"
  # like the BlackArch ISOs
  sudo sed -i 's/^#Color$/Color/' /etc/pacman.conf
  result "Colours of pacman and yay"
  # 32-bit libraries, that some tools need: the ISOs also have this repository
  grep -q '^\[multilib\]$' /etc/pacman.conf ||
    sudo sed -i '/^#\[multilib\]$/,/^#Include/s/^#//' /etc/pacman.conf
  grep -q '^\[multilib\]$' /etc/pacman.conf ||
    printf '\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n' | sudo tee -a /etc/pacman.conf >/dev/null
  result "Repository of 32-bit libraries"
  pac -Sy archlinux-keyring || die "Package archlinux-keyring: pacman could not download or install it"
  result "Package archlinux-keyring"
  pac -Su || die "System upgrade: pacman could not download or install it"
  result "System upgrade"
  for p in "${PKGS_BASE[@]}"; do
    pac -S "$p" || die "Package $p: pacman could not install it"
    result "Package $p"
  done
}

# after a kernel upgrade, the modules of the running kernel are gone (pacman
# replaced them with the new kernel's)
check_kernel() {
  compgen -G '/usr/lib/modules/*/vmlinuz' >/dev/null && [ ! -d "/usr/lib/modules/$(uname -r)" ] || return 0
  warn "The kernel was upgraded: reboot to use it"
}
