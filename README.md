# MusicPI: Synths

Die Liste für den Plugin-Laden der [seren.a-Fassung von MusicPI](https://github.com/seren-a/musicpi_mk3/tree/musicpi-daw). Branch `musicpi-synths` in [musicpi_mk3](https://github.com/seren-a/musicpi_mk3), eigenständig, wird nicht in `main` gemergt. **[Alle Plugins ansehen](PLUGINS.md)**

Am Gerät: zweimal BROWSER. Im Terminal (`musicpi choose` zeigt eine Liste zum Anhaken):

    musicpi list synths
    musicpi install plaits

Die Schwung-Module selbst liegen nicht hier, der Pi lädt sie direkt beim Autor. `catalog.json` nennt die geprüfte Version und ihre Prüfsumme. Zweimal pro Woche sucht GitHub nach neuen Versionen, probiert sie in ARM-Emulation aus und trägt nur ein, was läuft (Ablauf `new-versions` auf [`main`](https://github.com/seren-a/musicpi_mk3/tree/main)).

## Pflegen
Was hier in `catalog.json` steht, sieht der Pi sofort. Der Branch `musicpi-daw` muss daneben liegen, darin sind die Werkzeuge.

| Was | Wie, aus diesem Ordner |
|---|---|
| neue Versionen suchen und testen | `python3 ../musicpi-daw/tools/refresh.py --synths . --jobs 2`, mit `--only ID` nur eins |
| eigenes Plugin eintragen | `python3 ../musicpi-daw/tools/pack.py . ID VERSION synth "Name" "Was es ist" ORDNER.lv2` |
| Plugin herausnehmen | Eintrag in `catalog.json` löschen, bei eigenen auch die Datei in `packages/`. Ein Schwung-Modul kommt beim nächsten Suchlauf wieder. |
| Liste prüfen | `python3 ../musicpi-daw/tools/check_catalog.py .`, läuft auch bei jedem Push |

## Monomodule
`packages/` enthält [Monomodule](https://github.com/shnolk/monomodule) One, Six und FX als VST3 für den Pi, unverändert aus Commit `23e5410` gebaut (AGPL-3.0, Rezept in `build/monomodule.md`). Es braucht das Monomachine-OS 1.32B, kostenlos bei Elektron. Die Datei `Elektron_SFX6-60_OS1.32B.syx` kommt nach `~/Schwung/monomodule/os/`.

## Sidecar
`packages/sidecar-*` sind Maschinen aus der Welt von [Sidecar](https://github.com/trigcondition/sidecar-firmware) (Pi-Expander für den Analog Rytm) als LV2: Mist, Model E, Vox, Elemental, LEDrum, BP303 und sechs kleine von Sidecar selbst. Die Effekte dazu stehen im Branch `musicpi-effects`. Quellen, Hülle und Bauanleitung: [`build/sidecar`](build/sidecar/README.md). Alle auf einmal: `musicpi install $(musicpi search sidecar | grep -o 'sidecar-[a-z0-9-]*')`

## Lizenz
Die Liste steht unter GPL-3.0 ([LICENSE](LICENSE)). Jedes Plugin hat seine eigene Lizenz, sie steht im Eintrag, die von Monomodule in `build/monomodule-LICENSE`.
