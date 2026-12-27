#!/usr/bin/env python3
"""run.py OUT [--run "qemu-aarch64-static -L ..."] [--cc CC] [--rate 48000] [--block 256] [--wav FOLDER]: every built plugin through check.c"""
import argparse, glob, os, re, subprocess, sys, wave, array
a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("--run", default=""); a.add_argument("--cc", default="gcc"); a.add_argument("--rate", default="48000"); a.add_argument("--block", default="256"); a.add_argument("--wav"); a.add_argument("--only", nargs="*"); a = a.parse_args()
H = os.path.dirname(os.path.abspath(__file__)); exe = os.path.join(a.out, "check"); subprocess.run([a.cc, "-O2", "-o", exe, H + "/check.c", "-lm", "-ldl"], check=True); bad = 0
for b in sorted(glob.glob(a.out + "/sidecar-*.lv2")):
    i = os.path.basename(b)[8:-4]
    if a.only and i not in a.only: continue
    t = open(b + "/plugin.ttl").read(); fx = "InstrumentPlugin" not in t; spec = f"{a.out}/obj/{i}.spec"
    with open(spec, "w") as f:
        print(int(fx), file=f)
        for m in re.finditer(r"lv2:ControlPort (.*?)lv2:index (\d+) \]", t):
            v = [re.search(rf"lv2:{k} (-?[\d.]+)", m[1])[1] for k in ("minimum", "maximum", "default")]; print(m[2], *v, int("lv2:integer" in m[1]), file=f)
    raw = f"{a.out}/obj/{i}.f32"; r = subprocess.run([*a.run.split(), exe, b + "/plugin.so", spec, a.rate, a.block, *([raw] if a.wav else [])], capture_output=True, text=True, timeout=900)
    print(f"{i:11} {r.stdout.strip()} {r.stderr.strip()[:200]}" + (f"  EXIT {r.returncode}" if r.returncode else ""), flush=True); bad += r.returncode != 0
    if a.wav and os.path.exists(raw):
        os.makedirs(a.wav, exist_ok=True); s = array.array("f", open(raw, "rb").read())
        with wave.open(f"{a.wav}/{i}.wav", "wb") as w: w.setparams((2, 2, int(a.rate), 0, "NONE", "")); w.writeframes(array.array("h", (max(-32768, min(32767, int(x * 32767))) if x == x else 0 for x in s)).tobytes())
sys.exit(bad > 0)
