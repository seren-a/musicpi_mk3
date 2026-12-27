#!/bin/bash
# pack.sh OUT SYNTHS EFFECTS TOOLS : enters every built plugin into the two lists
set -e; OUT=$1 SYN=$2 FX=$3 T=$4; cd "$(dirname "$0")"
python3 - "$OUT" "$SYN" "$FX" "$T" <<'P'
import subprocess, sys, json, os; sys.path.insert(0, "."); import build
out, syn, fx, tools = sys.argv[1:]
who = {"mist": "Emilie Gillet (Beads) / trigcondition", "model-e": "ModelDigi / trigcondition", "vox": "Neil Thapen (Pink Trombone) / trigcondition", "elemental": "Emilie Gillet (Elements) / amnmkkr", "ledrum": "Sonic Potions (LXR-02) / amnmkkr", "bp303": "Open303, Blackpyramids / trigcondition",
       "galactic": "Chris Johnson (Airwindows) / trigcondition", "tapedelay2": "Chris Johnson (Airwindows) / amnmkkr", "fx-wizard": "Bastl Instruments (Kastle 2) / amnmkkr"}
for i, m in build.M.items():
    repo = "https://github.com/trigcondition/sidecar-firmware" if m["d"].startswith("sidecar") else "https://github.com/amnmkkr/" + m["d"]
    subprocess.run([sys.executable, tools + "/pack.py", fx if m.get("fx") else syn, "sidecar-" + i, build.VERSION, "effect" if m.get("fx") else "synth", m["name"], m["about"], f"{out}/sidecar-{i}.lv2",
                    "--license", "GPL-3.0", "--page", repo, "--author", who.get(i, "trigcondition"), "--group", m["group"], "--test", "sound"], check=True)
P
