# Sidecar-Maschinen als LV2

12 Synths und 7 Effekte aus der Welt von [Sidecar](https://github.com/trigcondition/sidecar-firmware), unverändert übersetzt und mit einer LV2-Hülle versehen (`sidecar_lv2.cc`). Sidecar selbst ist ein Raspberry-Pi-Expander für den Analog Rytm MKII. Hier braucht es weder Rytm noch Sidecar.

| Quelle | Commit | Daraus |
|---|---|---|
| [trigcondition/sidecar-firmware](https://github.com/trigcondition/sidecar-firmware) | `bb06074` | Mist, Model E, Vox, BP303, Sidecar Acid, Grain, Metal, Pluck, Snare, Wavepad, BBD Delay, Airwindows Galactic, Nimbus, Sidecar Phaser, Pingpong |
| [amnmkkr/elemental](https://github.com/amnmkkr/elemental) | `9a50b6c` | Elemental |
| [amnmkkr/ledrum](https://github.com/amnmkkr/ledrum) | `ae1f402` | LEDrum |
| [amnmkkr/tapedelay2](https://github.com/amnmkkr/tapedelay2) | `ad0600b` | Airwindows TapeDelay2 |
| [amnmkkr/fxwizard](https://github.com/amnmkkr/fxwizard) | `b69d959` | FX Wizard |

Was die Hülle dazugibt: Polyphonie (Regler **Voices**), Mix bei den Effekten, Tempo und Song-Position der DAW, Haltepedal, andere Abtastraten als 48 kHz. Pitchbend kennt die Schnittstelle von Sidecar nicht.

Nicht dabei: Hush1, Raffo, NuSaw und Sophie (stehen schon als Schwung-Module in der Liste), Wavesurfer (braucht eine Sample-Anbindung), 1Bit Echo und TPFM (kein Quelltext).

## Bauen
Alle fünf Repos in einen Ordner klonen, dann:

    python3 build.py ORDNER out --cxx aarch64-linux-gnu-g++ --cc aarch64-linux-gnu-gcc --strip aarch64-linux-gnu-strip --flags=-mcpu=cortex-a72
    python3 tests/run.py out --cc aarch64-linux-gnu-gcc --run "qemu-aarch64-static -L /usr/aarch64-linux-gnu"
    ./pack.sh out ../../../musicpi-synths ../../../musicpi-effects ../../../musicpi-daw/tools

Die ausgelieferten Dateien laufen ab glibc 2.35. Jedes Paket enthält `LICENSES.txt` mit den Lizenzen von Maschine und DSP. Die Hülle steht unter GPL-3.0-or-later.
