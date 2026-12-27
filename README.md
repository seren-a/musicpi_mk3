# musicpi_mk3

Meine Fassung von [MusicPI](https://github.com/music-pi/music-pi) für Raspberry Pi und Maschine MK3: eine erweiterte DAW, dazu ein Plugin-Laden, aus dem man jeden Synth und jeden Effekt einzeln holen und aktualisieren kann. Inoffiziell, nicht vom MusicPI-Projekt und nicht von Native Instruments.

> **Stand:** in ARM-Emulation geprüft, noch nicht auf einem echten Pi mit echter Maschine.

## Installieren
Auf dem Pi, als normaler Benutzer, ohne sudo. Vorher Projekt speichern.

    bash <(curl -fsSL https://raw.githubusercontent.com/seren-a/musicpi_mk3/musicpi-daw/install.sh)

Danach am Gerät im Plugin-Browser **Get more**, oder im Terminal zum Beispiel `musicpi install plaits`. Mehr dazu steht im Branch `musicpi-daw`.

## Branches („Subrepos“)

> **Regel: Jeder Teil ist ein eigener Branch, und nichts davon zieht zurück auf `main`.**
> Die Branches werden nicht in `main` gemergt, auch nicht per Pull Request, und auch nicht ineinander.
> `main` enthält nur diese Übersicht, den Suchlauf für neue Plugin-Versionen und das Skript für die Ordner.

| Branch | Inhalt | Ändert sich, wenn | Als ZIP |
| --- | --- | --- | --- |
| [`musicpi-daw`](https://github.com/seren-a/musicpi_mk3/tree/musicpi-daw) | Hauptgerät: DAW, Programm `musicpi`, Lua-Seiten, E16, iPad, VM, Werkzeuge | du an DAW, Oberfläche oder Laden baust | [ZIP](https://github.com/seren-a/musicpi_mk3/archive/refs/heads/musicpi-daw.zip) |
| [`musicpi-synths`](https://github.com/seren-a/musicpi_mk3/tree/musicpi-synths) | Liste der Synths, dazu Monomodule für den Pi ([alle ansehen](https://github.com/seren-a/musicpi_mk3/blob/musicpi-synths/PLUGINS.md)) | ein Synth dazukommt oder neu erscheint | [ZIP](https://github.com/seren-a/musicpi_mk3/archive/refs/heads/musicpi-synths.zip) |
| [`musicpi-effects`](https://github.com/seren-a/musicpi_mk3/tree/musicpi-effects) | Liste der Effekte und MIDI-Effekte, dazu Sidechain Send ([alle ansehen](https://github.com/seren-a/musicpi_mk3/blob/musicpi-effects/PLUGINS.md)) | ein Effekt dazukommt oder neu erscheint | [ZIP](https://github.com/seren-a/musicpi_mk3/archive/refs/heads/musicpi-effects.zip) |

## Einen Branch pflegen

**Einmal einrichten.** Ein Klon, jeder Branch ein eigener Ordner:

    mkdir musicpi && cd musicpi
    git clone https://github.com/seren-a/musicpi_mk3 main
    bash main/branches-holen.sh

```
musicpi/
├── main/              # diese Übersicht
├── musicpi-daw/
├── musicpi-synths/
└── musicpi-effects/
```

In jedem Ordner arbeitest du ganz normal. `git pull`, `git commit` und `git push` betreffen nur diesen einen Branch. Die genauen Schritte stehen dort jeweils in der README unter „Pflegen“.

**Nur einen Teil klonen:**

    git clone --single-branch -b musicpi-synths https://github.com/seren-a/musicpi_mk3 musicpi-synths

**Erst ausprobieren, dann freigeben.** Was in `musicpi-synths` liegt, sieht jeder Pi sofort. Für Zwischenschritte einen Unter-Branch nehmen, mit Bindestrich statt Schrägstrich:

    git switch -c musicpi-synths-test && git push -u origin musicpi-synths-test

Auf dem Pi zum Testen dazuschalten und wieder entfernen:

    musicpi source add github.com/seren-a/musicpi_mk3/tree/musicpi-synths-test --first
    musicpi source remove musicpi-synths-test

Wenn alles passt: `git switch musicpi-synths && git merge musicpi-synths-test && git push`.

**Neuer Teil:** eigener Branch, eigene README und hier eine Zeile in der Tabelle. Liegt eine `catalog.json` darin, lässt er sich am Pi mit `musicpi source add` eintragen.

## Was von selbst läuft
- `new-versions` sucht montags und donnerstags nach neuen Plugin-Versionen, testet sie in ARM-Emulation und trägt sie in `musicpi-synths` und `musicpi-effects` getrennt ein. Von Hand: Actions > new-versions > Run workflow.
- `check` prüft bei jedem Push auf einen der drei Branches, ob die Liste zu den Dateien passt.

## Lizenz
`main` und die beiden Listen: MIT, siehe [LICENSE](LICENSE). `musicpi-daw` ist von MusicPI abgeleitet und steht deshalb unter GPL-3.0. Jedes Plugin hat seine eigene Lizenz.
