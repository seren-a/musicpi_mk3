#!/bin/bash
# Startet die Verbindung. Beim ersten Mal wird alles eingerichtet.
cd "$(dirname "$0")" || exit 1
VENV="$HOME/Library/Application Support/Maschine Link/venv"

if ! /usr/bin/python3 -c '' 2>/dev/null; then
  echo "Python fehlt. macOS bietet jetzt die Installation der Befehlszeilen-Werkzeuge an."
  echo "Danach diese Datei noch einmal öffnen."
  xcode-select --install
  read -r -p "Enter schließt das Fenster."
  exit 1
fi
if [ ! -x "$VENV/bin/python" ]; then
  echo "Erste Einrichtung …"
  /usr/bin/python3 -m venv "$VENV" || exit 1
fi
if ! "$VENV/bin/python" -c 'import rtmidi' 2>/dev/null; then
  "$VENV/bin/python" -m pip install --quiet --upgrade pip
  "$VENV/bin/python" -m pip install --quiet python-rtmidi || {
    echo "python-rtmidi ließ sich nicht installieren."; read -r -p "Enter schließt das Fenster."; exit 1; }
fi

# MIDI-Remote-Skript für jedes vorhandene Steinberg-Programm
for app in Cubase Nuendo; do
  base="$HOME/Documents/Steinberg/$app"
  [ -d "$base" ] || continue
  target="$base/MIDI Remote/Driver Scripts/Local/MusicPI/MaschineMK3"
  if ! cmp -s ../cubase/MusicPI_MaschineMK3.js "$target/MusicPI_MaschineMK3.js"; then
    mkdir -p "$target" && cp ../cubase/MusicPI_MaschineMK3.js "$target/" \
      && echo "✓ Skript für $app installiert. Falls $app läuft: einmal neu starten."
  fi
done
exec "$VENV/bin/python" maschine_link.py
