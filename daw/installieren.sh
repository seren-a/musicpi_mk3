#!/bin/bash
# Auf dem Pi als normaler Benutzer (mpi) starten, nicht mit sudo.
#   bash installieren.sh                DAW + alle Plugins, Theme bleibt wie es ist
#   bash installieren.sh konsole        dasselbe und Theme "konsole" einschalten
#   bash installieren.sh original       dasselbe und Original-Farben
#   bash installieren.sh --nur-daw [theme]
set -euo pipefail
cd "$(dirname "$0")"
[ "$(uname -m)" = aarch64 ] || { echo "Das hier ist kein 64-Bit-ARM-System."; exit 1; }
[ "$(id -u)" != 0 ] || { echo "Bitte ohne sudo starten."; exit 1; }
plugins=1; [ "${1:-}" = --nur-daw ] && { plugins=0; shift; }
theme="${1:-}"
if [ -n "$theme" ] && [ "$theme" != original ] && [ ! -f "daw/themes/$theme.theme" ]; then
  echo "Theme \"$theme\" gibt es nicht. Vorhanden: original $(cd daw/themes && ls *.theme | sed 's/\.theme//' | tr '\n' ' ')"; exit 1; fi

chmod +x daw/maschinepi
fehlt=$(ldd daw/maschinepi 2>&1 | grep -E 'not found' || true)
[ -z "$fehlt" ] || { echo "Die DAW passt nicht zu diesem System, es wurde nichts verändert:"; echo "$fehlt"; exit 1; }

ziel=$(systemctl show -p ExecStart --value maschinepi.service 2>/dev/null | sed -n 's/.*path=\([^ ;]*\).*/\1/p' || true)
[ -n "$ziel" ] || ziel=$(command -v maschinepi || true)
[ -n "$ziel" ] || ziel=/usr/local/bin/maschinepi
[ "$(basename "$ziel")" = maschinepi ] || { echo "Unerwarteter Startpfad: $ziel. Es wurde nichts verändert."; exit 1; }

laeuft=0; systemctl is-active --quiet maschinepi.service 2>/dev/null && laeuft=1
if [ $laeuft = 1 ] && [ -t 0 ]; then read -rp "MusicPI wird gleich neu gestartet. Projekt gespeichert? Weiter mit Enter, Abbruch mit Strg+C. "; fi

if [ -f "$ziel" ] && [ ! -f "$ziel.original" ]; then sudo cp -p "$ziel" "$ziel.original"; echo "Original gesichert: $ziel.original"; fi
sudo install -m 755 daw/maschinepi "$ziel.neu"
sudo mv -f "$ziel.neu" "$ziel"
echo "DAW eingebaut: $ziel"

# Bluetooth-MIDI: Rechte, und PipeWire soll die Instrumente der DAW überlassen
if getent group bluetooth >/dev/null && ! id -nG | grep -qw bluetooth; then
  sudo usermod -aG bluetooth "$(id -un)" && echo "Bluetooth-MIDI: gilt nach dem nächsten Neustart des Pi."
fi
wp="$HOME/.config/wireplumber/wireplumber.conf.d"
if [ ! -f "$wp/51-musicpi-ble-midi.conf" ]; then
  mkdir -p "$wp"
  printf 'wireplumber.profiles = {\n  main = {\n    monitor.bluez-midi = disabled\n  }\n}\n' > "$wp/51-musicpi-ble-midi.conf"
  systemctl --user try-restart wireplumber.service >/dev/null 2>&1 || true
fi

mkdir -p "$HOME/maschinepi/themes"
cp daw/themes/*.theme "$HOME/maschinepi/themes/"
mkdir -p "$HOME/maschinepi/lua-vorlagen"
cp daw/lua/* "$HOME/maschinepi/lua-vorlagen/"
if [ "$theme" = original ]; then rm -f "$HOME/maschinepi/theme.txt"; echo "Theme: Original"
elif [ -n "$theme" ]; then echo "$theme" > "$HOME/maschinepi/theme.txt"; echo "Theme: $theme"; fi

[ $plugins = 1 ] && [ -d schwung ] && bash schwung/installieren.sh || true

# iPad-Steuerung: im WLAN ankündigen, damit TouchOSC den Pi unter "Browse" findet
port=$(cat "$HOME/maschinepi/remote.txt" 2>/dev/null | tr -d '[:space:]' || true); port="${port:-9000}"
dienst=/etc/avahi/services/musicpi-osc.service
if [[ "$port" =~ ^[0-9]+$ ]]; then
  if [ -d /etc/avahi/services ]; then
    sudo tee "$dienst" >/dev/null <<XML
<?xml version="1.0" standalone="no"?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">MusicPI (%h)</name>
  <service><type>_osc._udp</type><port>$port</port></service>
</service-group>
XML
    sudo chmod 644 "$dienst"
  fi
  echo "iPad-Steuerung: Host $(hostname -I 2>/dev/null | awk '{print $1}'), Port $port"
else
  [ ! -f "$dienst" ] || sudo rm -f "$dienst"
  echo "iPad-Steuerung ist aus (remote.txt)."
fi

if [ $laeuft = 1 ]; then sudo systemctl restart maschinepi.service; echo "MusicPI neu gestartet."; fi
echo "Alles fertig."
