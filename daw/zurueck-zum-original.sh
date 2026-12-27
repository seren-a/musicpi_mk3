#!/bin/bash
# Stellt die originale DAW wieder her. Plugins, Themes und Projekte bleiben liegen.
set -euo pipefail
ziel=$(systemctl show -p ExecStart --value maschinepi.service 2>/dev/null | sed -n 's/.*path=\([^ ;]*\).*/\1/p' || true)
[ -n "$ziel" ] || ziel=/usr/local/bin/maschinepi
[ -f "$ziel.original" ] || { echo "Keine Sicherung gefunden ($ziel.original)."; exit 1; }
sudo install -m 755 "$ziel.original" "$ziel.neu" && sudo mv -f "$ziel.neu" "$ziel"
[ ! -f /etc/avahi/services/musicpi-osc.service ] || sudo rm -f /etc/avahi/services/musicpi-osc.service
rm -f "$HOME/.config/wireplumber/wireplumber.conf.d/51-musicpi-ble-midi.conf"
if systemctl is-active --quiet maschinepi.service 2>/dev/null; then sudo systemctl restart maschinepi.service; fi
echo "Original wieder da: $ziel"
