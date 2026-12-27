#!/usr/bin/env python3
"""Builds Sidecar machines and effects as LV2 plugins.

  build.py SOURCES OUT [--cxx aarch64-linux-gnu-g++] [--cc aarch64-linux-gnu-gcc] [--only ID ...]

SOURCES holds the checked-out repositories sidecar-firmware, elemental, ledrum, tapedelay2 and fxwizard (see README.md).
"""
import argparse, json, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
P = "sidecar-firmware/plugins/"
EU = "elemental/third_party/eurorack/"
KA = "fxwizard/third_party/kastle2/code/src/"
MB = P + "mist/third_party/eurorack/"
# id: folder, name, what it is, sources (default: every one of the Makefile), extra flags, voices, glides, gain
M = {
 "mist": dict(d=P + "mist", name="Mist", about="Granular texture after Beads that plays its own wavetables and FM: clouds of grains, or a synth", src=["mist.cc", "mist_engine.cc", "*beads"], flags=["-DTEST", "-DBEADS_DELAY_LINE_NO_CLEAR_ON_INIT", "-DMIST_PERMILLE=100"], group="granular"),
 "model-e": dict(d=P + "modele", name="Model E", about="Three oscillators and a ladder filter after a well-known monophonic synth, one to six voices", src=["modele.c", "third_party/modeldigi/dsp/oscillator.c"], flags=["-Ithird_party/modeldigi", "-DMODELE_PERMILLE=100"], voices=6, glides=True, gain=0.5, group="polysynth"),
 "vox": dict(d=P + "vox", name="Vox", about="A singing mouth: the Pink Trombone model of the vocal tract, with vowels, tongue and breath", src=["vox.c"], flags=["-O3", "-DVOX_PERMILLE=100"], voices=4, glides=True, gain=0.45, group="physical-modeling"),
 "elemental": dict(d="elemental", name="Elemental", about="Elements as a synth voice: bow, blow and strike into a resonator", src=["elemental.cc"] + ["third_party/eurorack/" + x for x in "elements/dsp/part.cc elements/dsp/voice.cc elements/dsp/exciter.cc elements/dsp/resonator.cc elements/dsp/string.cc elements/dsp/tube.cc elements/dsp/ominous_voice.cc elements/dsp/multistage_envelope.cc elements/resources.cc stmlib/dsp/units.cc stmlib/utils/random.cc".split()], flags=["-Ithird_party/eurorack", "-I.", "-DTEST"], group="physical-modeling"),
 "ledrum": dict(d="ledrum", name="LEDrum", about="Drum voice from the LXR-02: wavetable oscillator, FM, filter, slope envelope and transients", src=["ledrum.c", "lxr/wavetable.c", "lxr/transientTables.c"], flags=["-Ishim"], voices=4, gain=0.55, group="drum-machine"),
 "sc-acid": dict(d=P + "sc_acid", name="Sidecar Acid", about="303-style bass line with slide, accent and drive", src=["acid.c"], glides=True, group="mono-bass"),
 "bp303": dict(d=P + "bp303", name="BP303", about="The bass line again, after Open303 and Blackpyramids", src=["bp303.c"], flags=["-DBP303_PERMILLE=100"], glides=True, group="mono-bass"),
 "sc-grain": dict(d=P + "sc_grain", name="Sidecar Grain", about="Granular pad with its own built-in texture", src=["grain.c"], voices=6, gain=0.4, group="granular"),
 "sc-metal": dict(d=P + "sc_metal", name="Sidecar Metal", about="FM metal: bell, cowbell, clank, gong, chime, plate, glass, tine", src=["metal.c"], voices=4, gain=0.55, group="drum-machine"),
 "sc-pluck": dict(d=P + "sc_pluck", name="Sidecar Pluck", about="Plucked string with damping, colour, pick position and body", src=["pluck.c"], voices=6, gain=0.5, group="physical-modeling"),
 "sc-snare": dict(d=P + "sc_snare", name="Sidecar Snare", about="Snare from two tuned bodies and shaped noise", src=["snare.c"], voices=2, gain=0.8, group="drum-machine"),
 "sc-wavepad": dict(d=P + "sc_wavepad", name="Sidecar Wavepad", about="Soft wavetable pad with morphing, detune, sub and its own LFO", src=["wavepad.c"], voices=6, gain=0.35, group="wavetable"),
 "bbd": dict(d=P + "ufx_bbd", name="BBD Delay", about="Bucket-brigade delay with compander, wow and flutter; free or in sync", src=["bbd.c"], fx=True, mix=35, group="delay-echo"),
 "galactic": dict(d=P + "ufx_galactic", name="Airwindows Galactic", about="A huge, drifting reverb", src=["galactic.c"], fx=True, mix=30, group="reverb"),
 "nimbus": dict(d=P + "ufx_nimbus", name="Nimbus", about="Reverb with an ensemble inside", src=["nimbus.c"], fx=True, mix=30, group="reverb"),
 "sc-phaser": dict(d=P + "ufx_phaser", name="Sidecar Phaser", about="Stereo phaser with 4, 6 or 8 stages; free or in sync", src=["phaser.c"], fx=True, mix=100, group="modulation"),
 "pingpong": dict(d=P + "ufx_pingpong", name="Pingpong", about="Echo from side to side in the song's tempo, with drive, wobble and ducking", src=["pingpong.c"], fx=True, mix=35, group="delay-echo"),
 "tapedelay2": dict(d="tapedelay2", name="Airwindows TapeDelay2", about="A tape whose speed bends, with a band-pass in the loop; free or in sync", src=["tapedelay2.c"], fx=True, mix=35, group="delay-echo"),
 "fx-wizard": dict(d="fxwizard", name="FX Wizard", about="Nine effects of the Kastle 2 FX Wizard: delay, flanger, freezer, panner, crusher, slicer, pitcher, replay, shifter", src=["fxwizard.cc"] + [("third_party/kastle2/code/src/" + x) for x in "apps/FxWizard/AppFxWizard.cpp common/dsp/control/AdsrEnv.cpp common/dsp/control/EnvelopeFollower.cpp common/dsp/control/BeatDetector.cpp common/dsp/effects/SoftClipper.cpp common/dsp/filters/Svf.cpp common/dsp/filters/DjFilter.cpp common/dsp/synthesis/Oscillator.cpp".split()], flags=["-std=gnu++23", "-Ishim", "-Ithird_party/kastle2/code/src", "-Ithird_party/kastle2/code/src/apps/FxWizard", "-I."], fx=True, mix=60, group="multi-fx"),
}
VERSION = "1.0.0"
NICE = {"Constr Pos": "Constriction Place", "Constr Dia": "Constriction Width", "Osc 1<>2 Mix": "Osc 1/2 Mix", "Noise<>Osc 3": "Osc 3/Noise Mix", "Glide<>Atk": "Glide/Attack", "Body<>Noise": "Body/Noise", "Contour Amt": "Contour", "Vel>Level": "Velocity", "LFO>Morph": "LFO to Morph",
        "Pitch Rand": "Pitch Random", "Saw>Square": "Saw to Square", "Strike Tmbr": "Strike Timbre", "Pick Pos": "Pick Position", "Noise Reso": "Noise Resonance", "Filter Reso": "Resonance", "Feedback HP": "Feedback Low Cut", "Output atten": "Output Trim", "Input spread": "Input Spread", "Time wobble": "Wobble", "Wobble rate": "Wobble Rate", "R offset": "Right Offset", "Dry mix": "Dry in Echo", "Input duck": "Ducking", "Pitch Amt": "Pitch Amount"}

def esc(s): return str(s).replace("\\", "\\\\").replace('"', '\\"')
def controls(m, j):
    r = []                                      # name, kind, p, n, min, max, default, names, integer
    for k in j["knobs"]:
        n, p, d, names, t = NICE.get(k["long"], k["long"]), k["p"] - 1, k.get("default", 64), k.get("names") or [], k.get("text")
        if names and names[0].endswith("#") and len(names) == 16:       # half free, half in sync
            free = d < 64
            r += [(n, "FREE", p, 0, 0, 63, d if free else 32, None), (n.replace("Time", "") .strip() + " Sync" if n != "Time" else "Sync", "SYNC", p, 8, 0, 8, 0 if free else (d - 64) // 8 + 1, ["Off"] + names[8:])]
        elif names and names[0].endswith("#"):
            z = d * 3 >> 7; low = (z * 128 + 2) // 3
            r += [("Stages", "STAGE", p, 3, 0, 2, z, ["4", "6", "8"]), ("Spread", "SPREAD", p, 0, 0, 100, round((d - low) / 42 * 100), None)]
        elif names: r.append((n, "LIST", p, len(names), 0, len(names) - 1, d * len(names) >> 7, [x.capitalize() if x.isalpha() and len(x) > 3 else x for x in names]))
        elif t == "bipolar": r.append((n, "BIP", p, 0, -64, 64, d - 64, None))
        else: r.append((n, "NUM", p, 0, 0, 127, d, None))
    if m.get("voices", 1) > 1: r.append(("Voices", "VOICES", 0, 0, 1, m["voices"], m["voices"], [str(i) for i in range(1, m["voices"] + 1)]))
    if m.get("fx"): r.append(("Mix", "MIX", 0, 0, 0, 100, m["mix"], None))
    return r

def build(i, a):
    m = M[i]; d = os.path.join(a.sources, m["d"]); j = json.load(open(d + "/manifest.json")); fx = m.get("fx", False); cs = controls(m, j)
    b = os.path.join(a.out, f"sidecar-{i}.lv2"); o = os.path.join(a.out, "obj", i); shutil.rmtree(b, ignore_errors=True); shutil.rmtree(o, ignore_errors=True); os.makedirs(b); os.makedirs(o)
    uri = f"urn:seren-a:sidecar:{i}"
    open(o + "/meta.h", "w").write(f"""constexpr const char* kUri = "{uri}";
constexpr bool kEffect = {str(fx).lower()}, kGlides = {str(m.get("glides", False)).lower()}, kLegato = {str(m.get("glides", False) and m.get("voices", 1) == 1).lower()};
constexpr int kVoices = {m.get("voices", 1)}, kNumCtl = {len(cs)};
constexpr float kGain = {float(m.get("gain", 1))}f;
constexpr Ctl kCtl[] = {{ {", ".join("{ %d, %s, %d }" % (c[2], c[1], c[3]) for c in cs)} }};
""")
    sdk = os.path.abspath(os.path.join(a.sources, "sidecar-firmware/sdk")); src = []
    for s in m["src"]:
        if s != "*beads": src.append(s); continue
        e = "third_party/eurorack" if os.path.isdir(d + "/third_party/eurorack") else None
        for want in "delay_clock.cc delay_controller.cc mu_law.cc trigger_generator.cc resources.cc units.cc atan.cc random.cc".split():
            for r, _, f in os.walk(os.path.join(d, "third_party")):
                if want in f: src.append(os.path.relpath(os.path.join(r, want), d)); break
        m.setdefault("flags", []); inc = os.path.relpath(next(r for r, dd, _ in os.walk(os.path.join(d, "third_party")) if "beads" in dd), d); m["flags"] = m["flags"] + ["-I" + inc, "-I."]
    common = ["-O2", "-fPIC", "-fvisibility=hidden", "-fno-math-errno", "-w", "-DRMP_NATIVE", "-I" + sdk, "-I" + sdk + "/rmp"] + a.flags.split(); objs = []
    for k, s in enumerate(src):
        cpp = not s.endswith(".c"); f = [x for x in m.get("flags", [])]
        if cpp and not any(x.startswith("-std") for x in f): f.append("-std=gnu++17")
        out = f"{o}/{k}.o"; objs.append(out)
        subprocess.run([a.cxx if cpp else a.cc, *common, *(["-fno-rtti", "-fno-exceptions"] if cpp else []), *f, "-c", s, "-o", out], cwd=d, check=True)
    open(o + "/exports", "w").write("{ global: lv2_descriptor; local: *; };\n")
    subprocess.run([a.cxx, "-std=gnu++20", "-O2", "-fPIC", "-Wall", "-fvisibility=hidden", "-fno-exceptions", "-I" + o, "-I" + sdk, "-I" + sdk + "/rmp", *a.flags.split(), "-shared", "-o", b + "/plugin.so", HERE + "/sidecar_lv2.cc", *objs,
                    "-Wl,-Bsymbolic", "-Wl,--version-script=" + o + "/exports", "-static-libstdc++", "-static-libgcc", "-lm", *a.libs.split()], check=True)
    subprocess.run([a.strip, b + "/plugin.so"], check=True)
    pre = "@prefix lv2: <http://lv2plug.in/ns/lv2core#> .\n@prefix atom: <http://lv2plug.in/ns/ext/atom#> .\n@prefix midi: <http://lv2plug.in/ns/ext/midi#> .\n@prefix time: <http://lv2plug.in/ns/ext/time#> .\n@prefix urid: <http://lv2plug.in/ns/ext/urid#> .\n@prefix units: <http://lv2plug.in/ns/extensions/units#> .\n@prefix doap: <http://usefulinc.com/ns/doap#> .\n@prefix foaf: <http://xmlns.com/foaf/0.1/> .\n@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n\n"
    open(b + "/manifest.ttl", "w").write(pre + f"<{uri}> a lv2:Plugin ; lv2:binary <plugin.so> ; rdfs:seeAlso <plugin.ttl> .\n")
    port = [f'a lv2:InputPort, atom:AtomPort ; atom:bufferType atom:Sequence ; atom:supports {"" if fx else "midi:MidiEvent, "}time:Position ; lv2:designation lv2:control ; lv2:symbol "control" ; lv2:name "Control"']
    if fx: port += [f'a lv2:InputPort, lv2:AudioPort ; lv2:symbol "in_{x}" ; lv2:name "In {x.upper()}"' for x in "lr"]
    port += [f'a lv2:OutputPort, lv2:AudioPort ; lv2:symbol "out_{x}" ; lv2:name "Out {x.upper()}"' for x in "lr"]
    used = set()
    for n, kind, p, _, lo, hi, df, names in cs:
        sym = re.sub(r"\W+", "_", n.lower()).strip("_"); assert sym not in used, (i, sym); used.add(sym)
        x = f'a lv2:InputPort, lv2:ControlPort ; lv2:symbol "{sym}" ; lv2:name "{esc(n)}" ; lv2:minimum {float(lo)} ; lv2:maximum {float(hi)} ; lv2:default {float(df)}'
        if names: x += ' ; lv2:portProperty lv2:integer, lv2:enumeration ; lv2:scalePoint ' + " , ".join(f'[ rdfs:label "{esc(v)}" ; <http://www.w3.org/1999/02/22-rdf-syntax-ns#value> {float(q + lo)} ]' for q, v in enumerate(names))
        elif kind in ("MIX", "SPREAD"): x += " ; units:unit units:pc"
        port.append(x)
    cls = "lv2:DelayPlugin" if fx else "lv2:InstrumentPlugin"
    open(b + "/plugin.ttl", "w", encoding="utf-8").write(pre + f'<{uri}> a {cls}, lv2:Plugin, doap:Project ; doap:name "{esc(m["name"])}" ; doap:maintainer [ foaf:name "Sidecar" ] ; rdfs:comment "{esc(m["about"])}" ; lv2:requiredFeature urid:map ; lv2:port ' + " , ".join(f"[ {x} ; lv2:index {q} ]" for q, x in enumerate(port)) + " .\n")
    lic = []
    for r, _, f in os.walk(d):
        if "/tests" in r or "/.git" in r: continue
        for x in sorted(f):
            if x.startswith(("LICENSE", "NOTICE", "COPYING")): lic.append((os.path.relpath(os.path.join(r, x), d), open(os.path.join(r, x), errors="replace").read()))
    if not lic: lic = [("sidecar-firmware/" + x, open(os.path.join(a.sources, "sidecar-firmware", x)).read()) for x in ("NOTICE",)]
    open(b + "/LICENSES.txt", "w").write(f"{m['name']}: {j.get('licence')}\nMachine: https://github.com/{'trigcondition/sidecar-firmware' if m['d'].startswith('sidecar') else 'amnmkkr/' + m['d']}\nLV2 wrapper: GPL-3.0-or-later, https://github.com/seren-a/musicpi_mk3/tree/musicpi-synths/build/sidecar\n" + "".join(f"\n==== {n} ====\n{t}" for n, t in lic))
    return i, len(cs), os.path.getsize(b + "/plugin.so")

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("sources"); a.add_argument("out"); a.add_argument("--cxx", default="g++"); a.add_argument("--cc", default="gcc"); a.add_argument("--strip", default="strip")
    a.add_argument("--flags", default=""); a.add_argument("--libs", default=""); a.add_argument("--only", nargs="*"); a = a.parse_args(); a.sources = os.path.abspath(a.sources); a.out = os.path.abspath(a.out); os.makedirs(a.out, exist_ok=True)
    bad = 0
    def one(i):
        try: return build(i, a)
        except Exception as e: return i, None, str(e)[:300]
    with ThreadPoolExecutor(2) as pool:
        for i, n, size in pool.map(one, a.only or M):
            print(f"{i:12} " + (f"{n} controls, {size // 1024} KB" if n else "FAILED " + size)); bad += n is None
    sys.exit(bad > 0)
