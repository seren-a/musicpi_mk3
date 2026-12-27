#!/bin/bash
# Called by install.sh, as root:  setup.sh install|remove USER
# Leaves the DAW and Mixxx alone. MUSICPI_TEST=/folder writes there instead of / and starts nothing.
set -euo pipefail
ROOT="${MUSICPI_TEST:-}"
what="${1:-install}"; user="${2:-mpi}"
[ "$(id -u)" = 0 ] || { echo "Please use install.sh."; exit 1; }
cd "$(dirname "$0")"
menu="$ROOT/var/lib/mk3-mode/config"
sys() { [ -n "$ROOT" ] || systemctl "$@"; }

if [ "$what" = remove ]; then
  sys stop cubase.service 2>/dev/null || true
  rm -f "$ROOT"/etc/systemd/system/cubase.{service,target} "$ROOT/etc/udev/rules.d/72-mk3-cubase.rules"
  rm -rf "$ROOT/opt/cubase-controller"
  [ ! -f "$menu" ] || sed -i -e '/^slot.*cubase\.target/d' -e 's/^default_mode=cubase.*/default_mode=maschinepi/' "$menu"
  sys daemon-reload
  echo "Removed. The DAW and Mixxx are unchanged."
  exit 0
fi
[ "$what" = install ] || { echo "Unknown: $what (install or remove)"; exit 1; }
home=$(getent passwd "$user" | cut -d: -f6); [ -n "$home" ] || { echo "No user $user."; exit 1; }

if [ -z "$ROOT" ]; then
  apt-get update -qq
  apt-get install -y -qq python3-numpy python3-pil python3-mido libusb-1.0-0
fi
running=0; if [ -z "$ROOT" ] && systemctl is-active --quiet cubase.service; then running=1; fi
mkdir -p "$ROOT"/opt "$ROOT"/etc/systemd/system "$ROOT"/etc/udev/rules.d
rm -rf "$ROOT/opt/cubase-controller.new"; mkdir "$ROOT/opt/cubase-controller.new"
cp -r run.py bridge mk3 "$ROOT/opt/cubase-controller.new/"
rm -rf "$ROOT/opt/cubase-controller"; mv "$ROOT/opt/cubase-controller.new" "$ROOT/opt/cubase-controller"

[ -n "$ROOT" ] || getent group plugdev >/dev/null || groupadd --system plugdev
cat > "$ROOT/etc/udev/rules.d/72-mk3-cubase.rules" <<'R'
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="17cc", ATTRS{idProduct}=="1600", GROUP="plugdev", MODE="0660"
SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="17cc", ATTR{idProduct}=="1600", GROUP="plugdev", MODE="0660"
R
[ -n "$ROOT" ] || { udevadm control --reload && udevadm trigger; } || true
sed -e "s|@USER@|$user|" -e "s|@HOME@|$home|" cubase.service.in > "$ROOT/etc/systemd/system/cubase.service"
cp cubase.target "$ROOT/etc/systemd/system/"
sys daemon-reload

if [ -f "$menu" ]; then
  if ! grep -q 'cubase\.target' "$menu"; then
    cp "$menu" "$menu.before-cubase"
    [ -z "$(tail -c1 "$menu")" ] || echo >> "$menu"
    n=1; while grep -q "^slot$n=" "$menu"; do n=$((n + 1)); done
    echo "slot$n=cubase.target|Cubase" >> "$menu"
  fi
  if [ $running = 1 ]; then systemctl restart cubase.service; echo "Updated and restarted."
  else echo "Done. Restart the Pi (sudo reboot) and choose \"Cubase\" on the Maschine."; fi
else
  echo "Done. No MusicPI start menu found. Start it with: sudo systemctl start cubase.service"
fi
