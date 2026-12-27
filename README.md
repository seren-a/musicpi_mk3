# MusicPI: Effekte und MIDI-Effekte

Die Liste für den Plugin-Laden der [seren.a-Fassung von MusicPI](https://github.com/seren-a/musicpi_mk3/tree/musicpi-daw). Branch `musicpi-effects` in [musicpi_mk3](https://github.com/seren-a/musicpi_mk3), eigenständig, wird nicht in `main` gemergt. **[Alle Plugins ansehen](PLUGINS.md)**

Am Gerät: zweimal BROWSER. Im Terminal (`musicpi choose` zeigt eine Liste zum Anhaken):

    musicpi list effects
    musicpi install gresil

Die Schwung-Module selbst liegen nicht hier, der Pi lädt sie direkt beim Autor. `catalog.json` nennt die geprüfte Version und ihre Prüfsumme. Zweimal pro Woche sucht GitHub nach neuen Versionen, probiert sie in ARM-Emulation aus und trägt nur ein, was läuft (Ablauf `new-versions` auf [`main`](https://github.com/seren-a/musicpi_mk3/tree/main)).

## Pflegen
Was hier in `catalog.json` steht, sieht der Pi sofort. Der Branch `musicpi-daw` muss daneben liegen, darin sind die Werkzeuge.

| Was | Wie, aus diesem Ordner |
|---|---|
| neue Versionen suchen und testen | `python3 ../musicpi-daw/tools/refresh.py --effects . --jobs 2`, mit `--only ID` nur eins |
| eigenes Plugin eintragen | `python3 ../musicpi-daw/tools/pack.py . ID VERSION effect "Name" "Was es ist" ORDNER.lv2` |
| Plugin herausnehmen | Eintrag in `catalog.json` löschen, bei eigenen auch die Datei in `packages/`. Ein Schwung-Modul kommt beim nächsten Suchlauf wieder. |
| Liste prüfen | `python3 ../musicpi-daw/tools/check_catalog.py .`, läuft auch bei jedem Push |

## Sidecar
`packages/sidecar-*` sind Effekte aus der Welt von [Sidecar](https://github.com/trigcondition/sidecar-firmware) als LV2: BBD Delay, Airwindows Galactic, Nimbus, Sidecar Phaser, Pingpong, Airwindows TapeDelay2 und FX Wizard. Delays und Phaser laufen auf Wunsch im Tempo der DAW (Regler **Sync**, bei Pingpong immer). Quellen und Bauanleitung im Branch `musicpi-synths` unter [`build/sidecar`](https://github.com/seren-a/musicpi_mk3/tree/musicpi-synths/build/sidecar).

## Lizenz
Die Liste steht unter GPL-3.0 ([LICENSE](LICENSE)). Jedes Plugin hat seine eigene Lizenz, sie steht im Eintrag.
