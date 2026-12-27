#!/bin/bash
# Installieren, aktualisieren und entfernen in einem leeren Ordner, ohne das System anzufassen.
set -euo pipefail
cd "$(dirname "$0")/.."; r=$(mktemp -d); export MUSICPI_TEST="$r/root"
S=""; [ "$(id -u)" = 0 ] || S="sudo -E"
mkdir -p "$r/x-branch" "$MUSICPI_TEST/var/lib/mk3-mode"; cp -r install.sh mac.sh pi mac cubase "$r/x-branch/"
tar czf "$r/a.tar.gz" -C "$r" x-branch; export REMOTE_SRC="file://$r/a.tar.gz"
printf 'default_mode=maschinepi\nslot1=maschinepi.target|MusicPI\nslot2=mixxx.target|MixxxDJ' > "$MUSICPI_TEST/var/lib/mk3-mode/config"
c="$MUSICPI_TEST/var/lib/mk3-mode/config"; cp "$c" "$r/orig"
$S bash install.sh; $S bash install.sh
[ "$(grep -c '^slot3=cubase.target|Cubase$' "$c")" = 1 ]; [ "$(grep -c '^slot' "$c")" = 3 ]
[ -f "$MUSICPI_TEST/opt/cubase-controller/run.py" ]; ! grep -q '@' "$MUSICPI_TEST/etc/systemd/system/cubase.service"
$S sed -i 's/^default_mode=.*/default_mode=cubase.target/' "$c"
$S bash install.sh remove
diff <(cat "$r/orig"; echo) "$c"; [ ! -e "$MUSICPI_TEST/opt/cubase-controller" ]
HOME="$r/mac home" bash mac.sh; HOME="$r/mac home" bash mac.sh
[ -f "$r/mac home/Library/Application Support/Maschine Link/app/mac/maschine_link.py" ]
[ -f "$r/mac home/Library/Application Support/Maschine Link/app/cubase/MusicPI_MaschineMK3.js" ]
echo "Installieren, Update, Entfernen, Mac: ok"
