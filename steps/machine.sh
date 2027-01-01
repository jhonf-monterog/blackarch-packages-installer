# shellcheck shell=bash disable=SC2154  # install.sh has the variables
#
# machine.sh - the guest tools of a virtual machine (not run on its own).

# the guest tools of a virtual machine (resolution, clipboard) and their services; in QEMU,
# udev starts them
setup_virtual_machine() {
  local packages=() services=() name
  case "$(systemd-detect-virt 2>/dev/null || true)" in
    oracle) packages=(virtualbox-guest-utils) services=(vboxservice.service) ;;
    vmware) packages=(open-vm-tools xf86-input-vmmouse gtkmm3) services=(vmtoolsd.service vmware-vmblock-fuse.service) ;;
    kvm|qemu) packages=(spice-vdagent qemu-guest-agent) ;;
    *) return 0 ;;
  esac
  msg "Virtual machine"
  for name in "${packages[@]}"; do install_package "$name"; done
  for name in "${services[@]}"; do
    if sudo systemctl enable "$name"; then
      result "Service $name"
    else
      fail "Service $name: systemd could not enable it"
    fi
  done
}
