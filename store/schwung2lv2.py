#!/usr/bin/env python3
"""Turn installed Schwung modules (folder or *-module.tar.gz) into LV2 plugins.

  schwung2lv2.py plaits-module.tar.gz gresil-module.tar.gz     -> ~/.lv2/
"""
import argparse, json, os, re, shutil, subprocess, sys, tarfile, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get("SCHWUNG_LV2_BUILD", os.path.join(HERE, "build"))
RUN = os.environ.get("SCHWUNG_LV2_RUN", "").split()

def walk(o, out, inherited=False):
    if isinstance(o, dict):
        if "key" in o and o.get("type") in ("float", "int", "enum", "bool", "toggle", "filepath", "wav_position", "note"): out.append(o)
        for v in o.values(): walk(v, out)
    elif isinstance(o, list):
        for v in o: walk(v, out)

# Chosen first when a project is restored; every other knob follows.
SELECT = re.compile(r"(bank|preset|program|kit|model|patch|instrument|soundfont|rom|cab|corpus_file|load_[ab]|machine|engine)(_index|_idx|_num|_file)?", re.I)

def probe(d, so, keys, wait=0):
    try: r = subprocess.run(RUN + [os.path.join(LIB, "probe"), d, so, *keys], capture_output=True, timeout=90, env={**os.environ, "PROBE_WAIT": str(wait)})
    except subprocess.TimeoutExpired: raise SystemExit(f"{d}: module hangs on start")
    if r.returncode: raise RuntimeError(r.stderr.decode(errors="replace").strip() or f"crash, exit {r.returncode}")
    parts = r.stdout.decode(errors="replace").split("@@")[1:]
    return {k: v.rstrip("\n") for k, _, v in (p.partition("\t") for p in parts)}

def esc(s): return str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")

def convert(d, out, side=False):
    j = json.load(open(os.path.join(d, "module.json"))); mid = j["id"]
    cap = j.get("capabilities", {}); ct = j.get("component_type") or cap.get("component_type")
    if ct not in ("sound_generator", "audio_fx", "midi_fx"): raise RuntimeError(f"{ct}: only sound generators, audio FX and MIDI FX can be bridged")
    fx, mfx = ct == "audio_fx", ct == "midi_fx"; so = j.get("dsp") or "dsp.so"
    if not os.path.exists(os.path.join(d, so)): so = f"{mid}.so"
    raw = []; live = probe(d, so, ["chain_params", "ui_hierarchy"], 1500)
    for t in live.values():
        try: walk(json.loads(t), raw)
        except ValueError: pass
    walk(cap, raw); walk(j, raw)
    try: walk(json.load(open(os.path.join(HERE, "extras.json"))).get(mid, []), raw)  # keys only the module's own screen offers
    except OSError: pass
    seen, ps = set(), []
    for p in raw:
        k = p["key"]
        if k in seen or p.get("access") == "read" or not re.fullmatch(r"[\w.:-]+", k): continue
        t = p["type"]; opts = [str(x.get("label", x.get("name", x)) if isinstance(x, dict) else x) for x in p.get("options", [])]
        if t == "wav_position": t = "float"
        if t == "note": t, p = "int", {"min": p.get("min_note", 0), "max": p.get("max_note", 127), **p}
        if t == "filepath":
            ext = p.get("filter") or []; ext = [ext] if isinstance(ext, str) else ext
            seen.add(k); ps.append(dict(key=k, name=(p.get("name") or k) + " (Datei-Nr.)", t="file", opts=[p.get("start_path") or p.get("root") or "/data/UserData/UserLibrary/Samples", *ext], lo=0.0, hi=500.0, d=0, s=False)); continue
        if t in ("bool", "toggle"): t, opts = "enum", ["Off", "On"]
        if t == "enum" and len(opts) < 2: continue
        lo, hi = (0, len(opts) - 1) if t == "enum" else (p.get("min"), p.get("max"))
        try: lo, hi = float(lo), float(hi)
        except (TypeError, ValueError): lo, hi = 0.0, 1.0 if t == "float" else 127.0
        if hi <= lo: continue
        seen.add(k); ps.append(dict(key=k, name=p.get("name") or p.get("label") or k, t=t, opts=opts, lo=lo, hi=hi, d=p.get("default"), s=bool(p.get("options_as_string"))))
    ps = sorted(ps[:512], key=lambda p: not SELECT.fullmatch(p["key"])); keys = [p["key"] for p in ps if p["t"] != "file"]
    cur = probe(d, so, keys, 2500) if keys else {}; slow = keys and probe(d, so, keys) != cur
    for p in ps:
        v = cur.get(p["key"], ""); v = v if v != "" else p["d"]
        if p["t"] == "enum" and str(v) in p["opts"]: v = p["opts"].index(str(v))
        try: v = float(v)
        except (TypeError, ValueError): v = p["lo"]
        p["d"] = min(max(v, p["lo"]), p["hi"])
    b = os.path.join(out, f"schwung-{mid}.lv2"); shutil.rmtree(b, ignore_errors=True); os.makedirs(b)
    shutil.copytree(d, os.path.join(b, "module")); shutil.copy(os.path.join(LIB, "bridge.so"), b)
    if slow: open(f"{b}/wait_ms", "w").write("3000\n")
    if side: open(f"{b}/sidechain", "w").close()
    if side and any(p["key"] == "trigger_note" for p in ps): open(f"{b}/sidechain_trigger", "w").close()
    uri = f"urn:schwung-lv2:{mid}"
    open(f"{b}/uri", "w").write(uri + "\n"); open(f"{b}/dsp_name", "w").write(so + "\n")
    with open(f"{b}/params.tsv", "w") as f:
        for p in ps: f.write("\t".join(["!" * bool(SELECT.fullmatch(p["key"])) + p["key"], str({"float": 0, "int": 1, "file": 4, "enum": 3 if p["s"] else 2}[p["t"]]), repr(p["d"])] + [re.sub(r"\s", " ", o) for o in p["opts"]]) + "\n")
    pre = "".join(f"@prefix {a}: <{u}> .\n" for a, u in dict(lv2="http://lv2plug.in/ns/lv2core#", atom="http://lv2plug.in/ns/ext/atom#", midi="http://lv2plug.in/ns/ext/midi#", time="http://lv2plug.in/ns/ext/time#", urid="http://lv2plug.in/ns/ext/urid#", rsz="http://lv2plug.in/ns/ext/resize-port#", doap="http://usefulinc.com/ns/doap#", foaf="http://xmlns.com/foaf/0.1/", rdfs="http://www.w3.org/2000/01/rdf-schema#").items())
    open(f"{b}/manifest.ttl", "w").write(pre + f"<{uri}> a lv2:Plugin ; lv2:binary <bridge.so> ; rdfs:seeAlso <plugin.ttl> .\n")
    port = ['a lv2:InputPort, atom:AtomPort ; atom:bufferType atom:Sequence ; atom:supports midi:MidiEvent, time:Position ; lv2:designation lv2:control ; lv2:symbol "midi_in" ; lv2:name "MIDI In"']
    if mfx: port.append('a lv2:OutputPort, atom:AtomPort ; atom:bufferType atom:Sequence ; atom:supports midi:MidiEvent ; rsz:minimumSize 16384 ; lv2:symbol "midi_out" ; lv2:name "MIDI Out"')
    if fx or mfx: port += [f'a lv2:InputPort, lv2:AudioPort ; lv2:symbol "in_{c}" ; lv2:name "In {c.upper()}"' for c in "lr"]
    port += [f'a lv2:OutputPort, lv2:AudioPort ; lv2:symbol "out_{c}" ; lv2:name "Out {c.upper()}"' for c in "lr"]
    used = set()
    for p in ps:
        s = "p_" + re.sub(r"\W", "_", p["key"])
        while s in used: s += "_"
        used.add(s); x = f'a lv2:InputPort, lv2:ControlPort ; lv2:symbol "{s}" ; lv2:name "{esc(p["name"])}" ; lv2:minimum {p["lo"]:.6f} ; lv2:maximum {p["hi"]:.6f} ; lv2:default {p["d"]:.6f}'
        if p["t"] != "float": x += " ; lv2:portProperty lv2:integer"
        if p["t"] == "enum": x += " , lv2:enumeration ; lv2:scalePoint " + " , ".join(f'[ rdfs:label "{esc(o)}" ; <http://www.w3.org/1999/02/22-rdf-syntax-ns#value> {i} ]' for i, o in enumerate(p["opts"]))
        port.append(x)
    open(f"{b}/plugin.ttl", "w", encoding="utf-8").write(pre + f'<{uri}> a {"lv2:DelayPlugin" if fx else "lv2:MIDIPlugin" if mfx else "lv2:InstrumentPlugin"}, lv2:Plugin, doap:Project ; doap:name "{esc(j["name"])}" ; doap:maintainer [ foaf:name "Schwung" ] ; rdfs:comment "Autor: {esc(j.get("author", "unbekannt"))}" ; lv2:requiredFeature urid:map ; lv2:port ' + " , ".join(f"[ {x} ; lv2:index {i} ]" for i, x in enumerate(port)) + " .\n")
    return b, len(ps), slow

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("modules", nargs="+"); a.add_argument("--out", default=os.path.expanduser("~/.lv2")); a.add_argument("--sidechain", action="store_true", help="feed the module's line input from the Sidechain Send plugin"); a = a.parse_args(); os.makedirs(a.out, exist_ok=True); bad = 0
    for m in a.modules:
        with tempfile.TemporaryDirectory() as t:
            try:
                d = m
                if os.path.isfile(m):
                    with tarfile.open(m) as f: f.extractall(t, filter="data")
                    d = next(r for r, _, fs in os.walk(t) if "module.json" in fs)
                b, n, slow = convert(os.path.abspath(d), a.out, a.sidechain); print(f"OK      {os.path.basename(b)}  ({n} Parameter{', lädt nach' if slow else ''})")
            except (RuntimeError, OSError, StopIteration, KeyError, ValueError) as e: bad = 1; print(f"FEHLER  {m}: {e}", file=sys.stderr)
    sys.exit(bad)
if __name__ == "__main__": main()
