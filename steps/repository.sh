# shellcheck shell=bash disable=SC2154  # install.sh has the variables
#
# repository.sh - the BlackArch repository (not run on its own).

STRAP_URL="https://blackarch.org/strap.sh"
# the strap.sh that was read, which is the only one that runs: it runs as root. When BlackArch
# changes it, somebody reads the new one and writes its sha256sum here
STRAP_SHA256=dc0737cc75d64d03e9ec2212f989f17cdcf0162c2db5980e256093e293abfb8b
# where strap.sh downloads from; pacman also goes to it when the server of the
# BlackArch mirror list does not answer
BLACKARCH_SERVER="https://blackarch.org/blackarch/\$repo/os/\$arch"

setup_blackarch_repo() {
  local mirrorlist=/etc/pacman.d/blackarch-mirrorlist tmp p sha256
  if grep -qxF "Include = $mirrorlist" /etc/pacman.conf; then
    result "BlackArch repository"
    return 0
  fi
  msg "Adding the BlackArch repository"
  tmp="$(mktemp -d)"
  # what only strap.sh sees: curl tries again, and gpg gets the keys over HTTPS if it has to
  cp -R "$SCRIPT_DIR/steps/strap" "$tmp/bin"
  "$tmp/bin/curl" -fsSL -o "$tmp/strap.sh" "$STRAP_URL" ||
    die "Download of $STRAP_URL: it failed. Run ./bootstrap.sh again in a few minutes"
  result "Download of strap.sh"
  sha256="$(sha256sum "$tmp/strap.sh" | cut -d' ' -f1)"
  [ "$sha256" = "$STRAP_SHA256" ] ||
    die "BlackArch has changed strap.sh, which runs as root, and nobody has read the new one yet (its sha256sum is $sha256, not $STRAP_SHA256): it was not run. Run ./bootstrap.sh again in a few days, when blackarch-packages-installer has the new one"
  result "strap.sh is the one that was read"
  # when pacman.conf already has the repository, strap.sh does not download the
  # mirror list from the website: it only installs its package, which is signed.
  # That download fails where AppArmor lets curl write only in /tmp and the home
  cp /etc/pacman.conf "$tmp/pacman.conf"
  grep -q '^\[blackarch\]' /etc/pacman.conf ||
    printf '\n[blackarch]\nServer = %s\n' "$BLACKARCH_SERVER" | sudo tee -a /etc/pacman.conf >/dev/null
  # setsid: without a terminal, strap.sh does not ask about "pacman -Su"
  (cd "$tmp" && sudo env "PATH=$tmp/bin:$PATH" "TERM=${TERM:-dumb}" setsid -w bash ./strap.sh </dev/null) || true
  if [ -s "$tmp/bin/https-keys" ]; then
    info "BlackArch keys downloaded over HTTPS: gpg --recv-keys could not use the keyserver"
  fi
  for p in blackarch-keyring blackarch-mirrorlist; do
    if ! pacman -Q "$p" >/dev/null 2>&1; then
      sudo cp "$tmp/pacman.conf" /etc/pacman.conf
      die "Package $p: strap.sh could not install it (its error is above). If a download failed, run ./bootstrap.sh again in a few minutes"
    fi
    result "Package $p"
  done
  sudo rm -rf "$tmp"
  sudo sed -i "/^\[blackarch\]/a Include = $mirrorlist" /etc/pacman.conf
  result "BlackArch repository"
}
