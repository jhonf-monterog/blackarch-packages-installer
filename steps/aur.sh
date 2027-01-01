# shellcheck shell=bash disable=SC2154  # install.sh has the variables
#
# aur.sh - yay and the updates of the AUR (not run on its own).

AUR_URL="https://aur.archlinux.org"
# yay options: no questions, no clean, diff or edit menus; build dependencies
# removed afterwards
YAY_OPTS=(--noconfirm --sudoloop --removemake --answerclean None --answerdiff None --answeredit None)

# build and install an AUR package with makepkg (-s installs its build
# dependencies, -r removes them afterwards, -i installs it)
makepkg_aur() {
  local pkg=$1 build rc=0
  build="$(mktemp -d)"
  git clone --depth 1 "$AUR_URL/$pkg.git" "$build/$pkg" &&
    (cd "$build/$pkg" && makepkg -sirc --noconfirm) || rc=$?
  rm -rf "$build"
  # Arch's makepkg.conf also builds a -debug package, and -i installs it
  if pacman -Q "$pkg-debug" >/dev/null 2>&1; then
    sudo pacman -Rns --noconfirm "$pkg-debug" >/dev/null || true
  fi
  return $rc
}

install_yay() {
  if yay --version >/dev/null 2>&1; then
    result "Package yay"
    return 0
  fi
  msg "Installing yay from the AUR"
  # yay-bin is a ready-made binary (no Go toolchain to download); right after a
  # pacman release it can be linked against the previous libalpm and not start,
  # then yay is built from source
  if ! { makepkg_aur yay-bin && yay --version >/dev/null 2>&1; }; then
    info "yay-bin does not work with this pacman: building yay from source"
    if pacman -Q yay-bin >/dev/null 2>&1; then sudo pacman -Rns --noconfirm yay-bin; fi
    if ! makepkg_aur yay || ! yay --version >/dev/null 2>&1; then die "Package yay: it could not be installed"; fi
  fi
  result "Package yay"
}

# Arch's makepkg.conf also builds a -debug package of each AUR package, and yay
# installs it as a dependency: nothing needs them
remove_debug_packages() {
  local debug=()
  mapfile -t debug < <(pacman -Qdtq 2>/dev/null | grep -- '-debug$' || true)
  [ ${#debug[@]} -eq 0 ] || sudo pacman -Rns --noconfirm -- "${debug[@]}" || true
}

upgrade_aur() {
  local outdated errors p
  [ -n "$(pacman -Qmq 2>/dev/null)" ] || return 0
  msg "Upgrading the AUR packages"
  errors="$(mktemp)"
  # its exit code is the same without updates and without network, but only a failure
  # writes an error
  outdated="$(yay -Quaq 2>"$errors")" || true
  if [ -s "$errors" ]; then
    cat "$errors" >&2
    fail "Search for updates in the AUR: yay could not reach it"
  else
    result "Search for updates in the AUR"
  fi
  rm -f "$errors"
  for p in $outdated; do
    if yay -S "${YAY_OPTS[@]}" -- "$p"; then
      result "Update of $p"
    else
      fail "Update of $p: yay could not install it"
    fi
  done
  remove_debug_packages
}
