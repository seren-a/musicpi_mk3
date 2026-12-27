# MusicPI Remote: OSC über UDP

Die DAW hört auf Port 9000 (`~/maschinepi/remote.txt`: anderer Port, `off` oder `aus`). Antworten gehen an den Port aus `/hello`. Nur private Adressen, höchstens 4 Geräte, nach 10 s ohne Nachricht abgemeldet. Alle Indizes ab 0.

**An die DAW:** `/hello port neu(0|1)` alle paar Sekunden, `/page 0..3` (Bühne, Mixer, EQ, Master), `/source 0 Pads | 1 Synths | 2 Gruppen`, `/group g`, `/select i`, `/ch/pan i -1..1`, `/ch/gain i dB`, `/ch/mute i 0|1`, `/ch/solo i 0|1`, `/ch/depth i 0..100`, `/room/size 0..100`, `/room/decay s`, `/eq/freq b Hz`, `/eq/gain b dB`, `/eq/q b Q`, `/master/set param wert`, `/master/gain dB`, `/master/reset`, `/play`, `/stop`, `/rec`, `/tempo bpm`

**Von der DAW bei Änderung und alle 3 s:** `/st/list anzahl quelle gewählt gruppe belegteGruppen(Bits)`, `/st/names`, `/st/pan`, `/st/gain`, `/st/flags` (1 stumm, 2 solo, 4 hat Tiefe), `/st/depth`, `/st/room größe nachhall länge m×5`, `/st/eq 0` oder `1 freq×4 gain×4 q×4`, `/st/eqcurve dB×64` (20 Hz bis 20 kHz logarithmisch, nur EQ-Seite), `/st/master wert×37`, `/st/mastergain`, `/st/transport spielt aufnahme bpm "takt.schlag"`

**20-mal pro Sekunde:** `/st/level dB×n`, `/st/info meter direktZuRaum lücke`, `/st/meters ×23` (True Peak, Peak, RMS, LUFS-M, S, W, I, LRA, Pegel L R, Halten L R, Korrelation, Bandreduktion ×4, Bandpegel ×4, Farbe, Limiter), `/st/spectrum dB×64` (nur Master-Seite)

Bauen: `python3 build.py`. Prüfen: `python3 test/run_tests.py`.
