#!/bin/bash
# MusicPI remote for Cubase and Nuendo. On the Pi, as the normal user (mpi), not with sudo:
#   bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-remote-cubase/install.sh)
# First install and update are the same command. To remove it, add the word  remove  at the end.
set -euo pipefail
SRC="${REMOTE_SRC:-https://github.com/seren-a/musicpi_mk3/archive/refs/heads/musicpi-remote-cubase.tar.gz}"
stop() { echo "$*" >&2; exit 1; }
[ "$(id -u)" != 0 ] || [ -n "${MUSICPI_TEST:-}" ] || stop "Please run it without sudo."
for c in curl python3 tar; do command -v $c >/dev/null || stop "$c is missing: sudo apt install $c"; done
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
echo "Fetching the Cubase remote ..."
curl -fsSL "$SRC" -o "$t/remote.tar.gz" || stop "The download did not work. Nothing was changed."
tar xzf "$t/remote.tar.gz" -C "$t" --strip-components=1 || stop "The download is damaged. Nothing was changed."
if [ -n "${MUSICPI_TEST:-}" ]; then bash "$t/pi/setup.sh" "${1:-install}" "$(id -un)"
else sudo bash "$t/pi/setup.sh" "${1:-install}" "$(id -un)"; fi
