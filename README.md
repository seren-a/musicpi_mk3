# MusicPI, seren.a-Fassung

Die DAW von [MusicPI](https://github.com/music-pi/music-pi) für Raspberry Pi und Maschine MK3, erweitert, dazu ein kleiner Laden für Plugins. Inoffiziell, nicht vom MusicPI-Projekt und nicht von Native Instruments.

Branch `musicpi-daw` in [musicpi_mk3](https://github.com/seren-a/musicpi_mk3), eigenständig, wird nicht in `main` gemergt.

| Branch | Was drin ist |
|---|---|
| **musicpi-daw** (hier) | die DAW, das Programm `musicpi`, iPad-Steuerung, alle Quellen |
| [musicpi-synths](https://github.com/seren-a/musicpi_mk3/tree/musicpi-synths) | Liste der Synths |
| [musicpi-effects](https://github.com/seren-a/musicpi_mk3/tree/musicpi-effects) | Liste der Effekte und MIDI-Effekte |

> **Stand:** in ARM-Emulation geprüft, noch nicht auf einem echten Pi mit echter Maschine.

## Installieren
Auf dem Pi, als normaler Benutzer, ohne sudo:

    bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-daw/install.sh)

Vorher Projekt speichern. Die originale DAW wird gesichert, zurück geht es so:

    bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-daw/daw/zurueck-zum-original.sh)

## Plugins
**Am Gerät:** Plugin-Browser öffnen (zum Beispiel Keyboard, D8), dann D3 **Get more**.

| Taste oder Regler | Was passiert |
|---|---|
| D1 bis D4 | Synths, Effekte, MIDI, eigene |
| Nav oder Regler 1 | blättern, mit Shift acht auf einmal |
| Regler 2 | Gruppe wählen, zum Beispiel nur Wavetable |
| D5 | installieren oder aktualisieren |
| D6, zweimal | entfernen |
| D7 | alles aktualisieren oder Liste neu laden |

**Im Terminal:**

    musicpi list synths          was es gibt
    musicpi search reverb        suchen
    musicpi install plaits 303   einzelne Plugins
    musicpi install effects      alle Effekte
    musicpi update               neue Versionen aller installierten Plugins
    musicpi update daw           die DAW selbst
    musicpi remove plaits

Nach einem Update eines Plugins, das gerade geladen ist, die DAW einmal neu starten.

## MIDI-Clock
Am Gerät: SETTINGS, dann Regler 3 **Clock Out** und Regler 4 **Clock In**. Ab Werk ist beides aus. Loslassen speichert.

| Einstellung | Was passiert |
|---|---|
| Clock Out: All oder ein Gerät | sendet Tempo, Start, Stop und Continue, auch im Stand läuft das Tempo weiter. Ein Loop löst kein neues Start aus. |
| Clock In: Any oder ein Gerät | die DAW übernimmt Tempo, Start und Stop. Bei **Any** führt das erste Gerät, das eine Clock schickt. Dorthin schickt die DAW dann selbst keine Clock. |

Klingt das andere Gerät zu früh oder zu spät: in `~/maschinepi/clock.txt` die Zeile `offset = 0` ändern (Millisekunden, plus heißt später), dann die DAW neu starten.

## Woher die Plugins kommen
Fast alle sind [Schwung](https://github.com/charlesvestal/schwung)-Module. `musicpi` lädt sie direkt beim Autor und macht daraus auf dem Pi ein LV2-Plugin (`store/schwung2lv2.py`, `store/bridge.c`). In den Listen steht die Prüfsumme genau der Datei, die im Test lief. Eine andere Datei wird nicht installiert.

- Eigene Samples, ROMs und SoundFonts liegen in `~/Schwung` und bleiben bei Updates und beim Entfernen erhalten. ROMs und Betriebssysteme sind nicht dabei.
- Eigene Listen gehen auch: `musicpi source add github.com/NAME/REPO`, ein einzelner Branch mit `github.com/NAME/REPO/tree/BRANCH`. Dort muss eine `catalog.json` liegen. Plugins sind Programme, also nur Quellen eintragen, denen du traust.

## Für Bastler
- `patch/`: alle Änderungen gegen [music-pi/daw](https://github.com/music-pi/daw), Commit `6ea0bc9`, und an der Tracktion Engine
- `daw/lua/`: Seiten und E16-Steuerung als Lua-Skripte ([Anleitung](daw/lua/LIESMICH-LUA.md))
- `ipad/`: TouchOSC-Layout und Protokoll, `vm/`: alles in einer VM am Mac ausprobieren
- `tools/refresh.py`: prüft den ganzen Schwung-Katalog und schreibt die beiden Listen. Läuft zweimal pro Woche von selbst.
- `tools/pack.py`: packt eigene Plugins und die DAW
- `tools/check_catalog.py`: passt eine Liste zu ihren Dateien?
- `tests/`: Test für `musicpi`

## Pflegen
Der Pi sieht nur, was in `catalog.json` steht und in `dist/` liegt. Geänderte Quellen allein kommen also noch nicht an.

- **Programm `musicpi` geändert (`store/`):** `python3 tools/pack.py . store 1.0.1 app "musicpi" "The program behind the store and the bridge for Schwung modules" store --app`
- **DAW neu gebaut:** `maschinepi`, `themes`, `lua` und die Lizenzdateien in einen Ordner `daw` legen (Aufbau wie im letzten Paket in `dist/`), dann `python3 tools/pack.py . daw 0.9.1 app "MusicPI DAW" "The DAW with store, plugin pages, macros, LFOs, automation, master page and MIDI clock" PFAD/daw daw/installieren.sh daw/zurueck-zum-original.sh --app`. Das Programm muss mit glibc 2.36 auskommen. Den Patch in `patch/` dazu erneuern.

Lizenz: GPL-3.0. Jedes Plugin hat seine eigene, sie steht in der Liste.
