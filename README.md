# MusicPI Remote für Cubase und Nuendo

Branch `musicpi-remote-cubase` in [musicpi_mk3](https://github.com/seren-a/musicpi_mk3), eigenständig, wird nicht in `main` gemergt. Inoffiziell, nicht von Steinberg, Native Instruments oder dem MusicPI-Projekt.

Die MK3 am Pi steuert Cubase oder Nuendo am Mac: Mixer, Channel Strip, EQ, Inserts, Sends, Quick Controls, Skalen und Akkorde auf den Pads. Ein eigener Modus neben MusicPI und MixxxDJ. Die DAW aus `musicpi-daw` ist dafür nicht nötig, stört aber auch nicht.

![Displays mit Beispieldaten](docs/displays.png)

> **Stand 28.12.2026, Version 0.2:** gegen eine simulierte MK3 und ein simuliertes Cubase geprüft, noch nicht an echter MK3, echtem Pi, Mac oder echtem Cubase.

## Voraussetzungen
- Pi mit MusicPI und MK3, im selben Netz wie der Mac (Netzwerkkabel ist stabiler als WLAN)
- Cubase oder Nuendo ab Version 14; Plugin-Browser und Channel Strip brauchen Version 15

## 1. Pi
Vorher ein Backup der SD-Karte machen. Als normaler Benutzer, ohne sudo davor. **Neu installieren und aktualisieren ist derselbe Befehl:**

    bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-remote-cubase/install.sh)

Beim ersten Mal danach `sudo reboot` und im Startmenü auf der MK3 „Cubase“ wählen. Das Display zeigt die Adresse des Pi.

## 2. Mac
Im Terminal. **Auch hier: erstes Mal, Update und jeder spätere Start mit derselben Zeile:**

    bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-remote-cubase/mac.sh)

1. Adresse des Pi eingeben. Das Fenster offen lassen.
2. Cubase oder Nuendo starten. Unter Studio > MIDI-Remote-Manager sollte „MusicPI Maschine MK3“ erscheinen.
3. Studio > Studio-Einstellungen > MIDI-Anschluss-Einstellungen: bei **NuendoBridge Out** den Haken in „All MIDI Inputs“ entfernen, sonst landen Steuerdaten auf MIDI-Spuren. Bei **BridgeNotes** bleibt der Haken, darüber kommen die Pads.

## Aussehen
Der Controller-Modus hat eine eigene Oberfläche: oben Reiter zu den acht Displaytasten, unten die Felder zu GROUP A–H, dazwischen Spurkarten, Kurven und Regler mit Ring. So ist er auf den ersten Blick von der MusicPI-DAW zu unterscheiden.

**Theme wechseln:** VARIATION drücken, mit einer Displaytaste wählen, VARIATION schließt. Die Wahl bleibt gespeichert. Pads, Touchstrip und Rad übernehmen die Farben. Themes: Cobalt (Standard), Hot Pink, Orchid, Candy (hell), Peach, Cherry, Graphite, Mono. Eigene Farben stehen in `pi/mk3/themes.py`.

Regler ohne Zeiger bedeuten: Cubase liefert für diesen Wert nur Text, keine Stellung.

## Belegung
| Taste | Funktion |
|---|---|
| Tasten über den Displays | Spur wählen; sonst das, was darunter steht |
| Regler 1–8 | Wert im Display; mit SHIFT fein |
| GROUP A–H | untere Displayzeile: im Mixer Mute, Solo, Monitor oder Rec |
| MUTE / SOLO | legt fest, was GROUP A–H schaltet; lang drücken bei MUTE = Bypass-Menü |
| MIXER / CHANNEL | Mixer / Channel Strip mit EQ |
| PLUG-IN / BROWSER | Inserts / Plugin laden (SHIFT + BROWSER = Insert statt Instrument) |
| SAMPLING | Sends, nochmal = Pan |
| MACRO | Quick Controls |
| VOLUME | Control Room |
| FILE / EVENTS | Spur anlegen / Bearbeiten (Quantize, Copy, Split …) |
| ARRANGER | Pads = Zoom, Cursor, Marker, Event verschieben; gedrückt halten zeigt die Belegung |
| KEYBOARD | Skalen-Seite: Regler 1–4 = Grundton, Skala, Oktave, Akkord; nochmal = zurück zum Mixer |
| CHORDS | Akkorde: aus, Dreiklang, Septakkord, Nonakkord |
| PAD MODE | Drum-Pads ab C1 mit Namen und Anschlagstärke, nochmal = zurück zum Mixer |
| VARIATION | Farbtheme |
| SCENE / NOTES | XY-Pad / MIDI-CC |
| PLAY, REC, STOP, TAP | Transport, TAP = Metronom (mit SHIFT Vorzähler) |
| RESTART | zum Anfang, mit SHIFT Loop |
| Rad drehen | Cursor; mit SHIFT der Wert unter der Maus |
| Rad drücken / links, rechts / hoch, runter | Marker setzen / voriger, nächster Marker / Spur wechseln |
| PITCH, MOD, PERFORM | Touchstrip = Pitchbend, Modulation, Lautstärke |
| SHIFT + Pad | 1 Undo, 2 Redo, 5 Quantize, 6 Iterative Quantize, 7/8 Event schieben, 9 Löschen, 11 Copy, 12 Paste, 13/14 Halbton, 15/16 Oktave |
| SHIFT + SETTINGS halten | zurück ins Startmenü |

Ohne Funktion: STEP, LOCK, FOLLOW, SWING, TEMPO.

## Noch nicht drin
Step-Sequencer, Skala nach Akkordspur, Cubase Chord Pads, Tempo und Klicklautstärke, Pegelbewegung im Gate-Symbol, Steuerung der Maschine-Software.

## Wenn etwas nicht geht
- Am Pi: `journalctl -u cubase -n 80 --no-pager`
- Wieder entfernen, DAW und Mixxx bleiben:

      bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-remote-cubase/install.sh) remove

Die Verbindung hat kein Passwort. Der Pi nimmt sie nur aus privaten Netzen an, also nicht in fremden WLANs benutzen.

## Pflegen
| Ordner | Inhalt |
|---|---|
| `pi/mk3` | alles Eigene: Treiber, Seiten (`ui.py`), Tasten (`extras.py`), Farben (`themes.py`) |
| `pi/bridge` | die Push-2-Bridge, möglichst nicht ändern, damit Updates von dort leicht bleiben |
| `cubase` | MIDI-Remote-Skript; die Zusatzbefehle ab Nr. 42 müssen zur Liste in `extras.py` passen |
| `mac` | Maschine Link |
| `tests` | läuft bei jedem Push von selbst, von Hand: `python3 tests/test_e2e.py`. Bilder aller Seiten: `python3 tests/shots.py ORDNER "Hot Pink"` |

Zum Ausprobieren vor dem Freigeben einen Unter-Branch mit Bindestrich nehmen (`musicpi-remote-cubase-test`) und am Pi vor den Befehl setzen: `REMOTE_SRC=https://github.com/seren-a/musicpi_mk3/archive/refs/heads/musicpi-remote-cubase-test.tar.gz`

## Herkunft und Lizenz
GPL-3.0 (siehe LICENSE).
- `pi/bridge` und `cubase`: Push 2 / Nuendo Bridge 1.0.8, Matthieu Bourque, github.com/mbourque-mix/Push2Nuendo-Bridge, Commit 3584293. Programm unverändert; im Cubase-Skript Gerätename und 23 Befehle ergänzt.
- `pi/bridge/push2_python`: github.com/ffont/push2-python, ohne USB und Simulator.
- `pi/mk3/protocol.py`: nach github.com/photogeen/machinista.
- Schrift Barlow Condensed: SIL Open Font License.
