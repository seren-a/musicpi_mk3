#!/bin/bash
# Maschine Link on the Mac. First install, update and every later start:
#   bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-remote-cubase/mac.sh)
set -euo pipefail
SRC="${REMOTE_SRC:-https://github.com/seren-a/musicpi_mk3/archive/refs/heads/musicpi-remote-cubase.tar.gz}"
APP="$HOME/Library/Application Support/Maschine Link/app"
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
if curl -fsSL "$SRC" -o "$t/a.tar.gz" && tar xzf "$t/a.tar.gz" -C "$t" && rm -f "$t/a.tar.gz"; then
  new=$(echo "$t"/*/)
  mkdir -p "$APP"; rm -rf "$APP/mac" "$APP/cubase"; cp -R "${new}mac" "${new}cubase" "$APP/"
elif [ ! -f "$APP/mac/maschine_link.py" ]; then echo "Download fehlgeschlagen." >&2; exit 1
else echo "Kein Netz zu GitHub, starte die vorhandene Version."; fi
rm -rf "$t"; trap - EXIT
[ -n "${MUSICPI_TEST:-}" ] || exec bash "$APP/mac/Maschine Link.command"
