#!/bin/bash
# Für eine ARM-Linux-VM am Mac (Debian 12 oder 13 mit Desktop). Als normaler Benutzer starten, nicht mit sudo.
#   bash starten.sh            beim ersten Mal einrichten, dann virtuelle Maschine + DAW öffnen
#   bash starten.sh --neu      alles neu einspielen (nach einem Update)
#   bash starten.sh --neu THEME
set -euo pipefail
cd "$(dirname "$0")"
[ "$(uname -m)" = aarch64 ] || { echo "Diese VM ist nicht ARM (sondern $(uname -m)). Gebraucht wird Debian für arm64."; exit 1; }
[ "$(id -u)" != 0 ] || { echo "Bitte ohne sudo starten."; exit 1; }
[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] || { echo "Bitte im Terminal auf dem Desktop der VM starten, nicht per ssh."; exit 1; }
fertig="$HOME/.musicpi-vm-eingerichtet"
if [ "${1:-}" = --neu ] || [ ! -f "$fertig" ]; then
  sudo apt-get update
  # Die Klangbibliothek heißt ab Debian 13 anders
  if apt-cache show libasound2t64 >/dev/null 2>&1; then alsa=libasound2t64; else alsa=libasound2; fi
  sudo apt-get install -y python3-pygame python3-mido python3-rtmidi pipewire-alsa "$alsa" libusb-1.0-0 \
    libfontconfig1 libfreetype6 fonts-dejavu-core avahi-daemon curl
  MUSICPI_YES=1 bash ../install.sh
  echo "${2:-konsole}" > "$HOME/maschinepi/theme.txt"
  touch "$fertig"
fi
# Ton einrichten.
# Der Weg über PulseAudio geht überall, denn auch PipeWire bietet ihn an.
fehlt=""; for p in libasound2-plugins pulseaudio-utils; do dpkg -s "$p" >/dev/null 2>&1 || fehlt="$fehlt $p"; done
[ -z "$fehlt" ] || sudo apt-get install -y $fehlt
if ! pactl info >/dev/null 2>&1; then
  systemctl --user start pipewire pipewire-pulse wireplumber 2>/dev/null || true
  sleep 1; pactl info >/dev/null 2>&1 || pulseaudio --start 2>/dev/null || true
  sleep 1; pactl info >/dev/null 2>&1 || { echo "Kein Tonsystem gefunden, ich hole eins."; sudo apt-get install -y pulseaudio && pulseaudio --start || true; }
fi
if pactl info >/dev/null 2>&1; then
  ton="$HOME/.musicpi-ton.conf"
  printf '%s\n' '</usr/share/alsa/alsa.conf>' 'pcm.!default { type pulse hint { show on description "MusicPI" } }' 'ctl.!default { type pulse }' > "$ton"
  export ALSA_CONFIG_PATH="$ton"
  case "$(pactl list short sinks 2>/dev/null)" in
    ""|*auto_null*) echo "Achtung: Die VM hat keine Soundkarte. PLAY läuft, aber du hörst nichts. In UTM: VM ausschalten, bearbeiten, Gerät „Sound“ hinzufügen." ;;
  esac
else echo "Achtung: Kein Ton in dieser VM, die DAW läuft stumm."; fi
daw=${MASCHINEPI:-$(command -v maschinepi || echo /usr/local/bin/maschinepi)}
[ -x "$daw" ] || { echo "DAW nicht gefunden. Bitte einmal: bash starten.sh --neu"; exit 1; }
log="$HOME/musicpi-vm.log"; emu=""; app=""
if curl -fsS -m 2 http://127.0.0.1:9998/health >/dev/null 2>&1; then echo "Läuft schon. Erst das andere Fenster schließen."; exit 1; fi
ende() { [ -z "$app" ] || kill "$app" 2>/dev/null || true; [ -z "$emu" ] || kill "$emu" 2>/dev/null || true; }
trap ende EXIT
trap 'exit 0' INT TERM
python3 emulator.py >"$log" 2>&1 & emu=$!
bereit=0
for _ in $(seq 1 60); do
  curl -fsS -m 2 http://127.0.0.1:9998/health >/dev/null 2>&1 && { bereit=1; break; }
  kill -0 "$emu" 2>/dev/null || break
  sleep 0.5
done
[ $bereit = 1 ] || { echo "Die virtuelle Maschine startet nicht:"; tail -5 "$log"; exit 1; }
# In der VM ist die Seite für den Browser gleich an, am Pi schaltet man sie unter SETTINGS ein
[ -f "$HOME/maschinepi/browser.txt" ] || { mkdir -p "$HOME/maschinepi"; echo on > "$HOME/maschinepi/browser.txt"; }
# Ohne Bildschirm starten wie am Pi: die Anzeige kommt über die virtuelle Maschine.
# Ist DISPLAY leer, nimmt die DAW von selbst :0 und öffnet doch ein Fenster, das die Displays ausbremst. :98 gibt es nicht.
env -u WAYLAND_DISPLAY DISPLAY=:98 "$daw" >>"$log" 2>&1 & app=$!
ip=$(hostname -I 2>/dev/null | awk '{print $1}'); web=$(tr -dc 0-9 < "$HOME/maschinepi/browser.txt" 2>/dev/null || true)
grep -qi off "$HOME/maschinepi/browser.txt" || echo "Im Browser am Mac: http://$ip:${web:-8090}"
echo "MusicPI läuft. TouchOSC: Host $(hostname -I 2>/dev/null | awk '{print $1}'), Send 9000, Receive 9001"
echo "Beenden: Fenster schließen oder Strg+C. Protokoll: $log"
wait -n "$emu" "$app" || true
kill -0 "$emu" 2>/dev/null && { echo "Die DAW hat sich beendet. Letzte Zeilen:"; tail -8 "$log"; }
exit 0
