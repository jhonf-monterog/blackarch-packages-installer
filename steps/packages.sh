# shellcheck shell=bash disable=SC2154  # install.sh has the variables
#
# packages.sh - the packages of packages.conf (not run on its own).

PKGS_PACMAN=()
PKGS_AUR=()

# packages.conf: [pacman] and [aur] sections, one or more names per line,
# everything after a # is a comment
read_packages() {   # FILE
  [ -f "$1" ] || die "Package list not found: $1"
  local file=$1 line n=0 section="" name words
  while IFS= read -r line || [ -n "$line" ]; do
    n=$((n + 1))
    line="${line%%#*}"
    read -ra words <<< "$line"
    [ ${#words[@]} -gt 0 ] || continue
    if [[ ${words[0]} == \[*\] ]]; then
      [ ${#words[@]} -eq 1 ] || die "$file:$n: a section header goes alone on its line"
      section="${words[0]:1:-1}"
      case "$section" in
        pacman|aur) ;;
        *) die "$file:$n: unknown section [$section] (use [pacman] or [aur])" ;;
      esac
      continue
    fi
    [ -n "$section" ] || die "$file:$n: put the names under a section: [pacman] or [aur]"
    for name in "${words[@]}"; do
      [[ $name =~ ^[A-Za-z0-9@_+][A-Za-z0-9@._+-]*$ ]] ||
        die "$file:$n: '$name' is not a valid package name"
      case "$section" in
        pacman) PKGS_PACMAN+=("$name") ;;
        aur) PKGS_AUR+=("$name") ;;
      esac
    done
  done < "$file"
}

install_package() {
  # -T: it is already installed, and the whole system has just been upgraded.
  # --ask=4 accepts removing a package in conflict with it (vim, for gvim)
  if pacman -T "$1" >/dev/null || pac --ask=4 -S -- "$1"; then
    result "Package $1"
  else
    fail "Package $1: pacman could not install it"
  fi
}

install_pacman_packages() {
  local p
  [ ${#PKGS_PACMAN[@]} -gt 0 ] || return 0
  msg "Installing the [pacman] packages"
  for p in "${PKGS_PACMAN[@]}"; do install_package "$p"; done
  # some came as dependencies of others: they are not orphans if those go
  { pacman -Qq -- "${PKGS_PACMAN[@]}" 2>/dev/null || true; } | sudo xargs -r pacman -D --asexplicit >/dev/null
}

install_aur_packages() {
  local p
  [ ${#PKGS_AUR[@]} -gt 0 ] || return 0
  msg "Installing the [aur] packages with yay"
  for p in "${PKGS_AUR[@]}"; do
    if yay -S --needed "${YAY_OPTS[@]}" -- "$p"; then
      result "Package $p"
    else
      fail "Package $p: yay could not install it (its page would be $AUR_URL/packages/$p)"
    fi
  done
  remove_debug_packages
}
