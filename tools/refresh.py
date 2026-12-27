#!/usr/bin/env python3
"""Checks every Schwung module and writes the catalogues of the two plugin repos.

  refresh.py --synths ../musicpi-synths --effects ../musicpi-effects [--only id,id] [--jobs 2]
  (one of the two is enough)

A module only gets into a catalogue, or gets a newer version there, after it was
downloaded from its author, turned into an LV2 plugin and run for a few seconds
under ARM emulation. The catalogue keeps the address and the checksum of exactly
the file that was tested. If a new version fails, the tested one stays.
Needs: python3, curl, git, qemu-aarch64-static, the aarch64 C library, numpy.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tarfile, tempfile, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); STORE = os.path.join(HERE, "..", "store")
CATALOG = "https://raw.githubusercontent.com/charlesvestal/schwung/main/module-catalog.json"
QEMU = ["qemu-aarch64-static", "-L", os.environ.get("ARM_ROOT", "/usr/aarch64-linux-gnu")]
KIND = dict(sound_generator="synth", audio_fx="effect", midi_fx="midi")
INFO = json.load(open(os.path.join(HERE, "extra-info.json")))      # files a module needs, side chain, licence

def fetch(url, file=None):
    r = subprocess.run(["curl", "-sSLf", "--retry", "2", "-m", "180", url] + (["-o", file] if file else []), capture_output=True)
    if r.returncode: raise RuntimeError(f"download failed: {url}")
    return r.stdout

def release(m):
    raw = json.loads(fetch(f"https://raw.githubusercontent.com/{m['github_repo']}/{m['default_branch']}/release.json"))
    r = raw.get("modules", {}).get(m["id"]) or raw.get(m["id"]) or raw
    if not isinstance(r, dict) or not r.get("download_url"): raise RuntimeError("release.json names no file")
    return str(r.get("version") or raw.get("version")), r["download_url"]

def newest_glibc(folder):
    top = (0, 0)
    for r, _, files in os.walk(folder):
        for f in files:
            p = os.path.join(r, f)
            if os.path.islink(p): continue
            with open(p, "rb") as h:
                if h.read(4) != b"\x7fELF": continue
                h.seek(0)
                for a, b in re.findall(rb"GLIBC_(\d+)\.(\d+)", h.read()): top = max(top, (int(a), int(b)))
    return "%d.%d" % top

def sound(bundle, log):
    """Three seconds with notes and the transport running."""
    import numpy as np
    out = bundle + ".f32"
    try: r = subprocess.run([*QEMU, os.path.join(HERE, "host"), bundle, out, "48000", "128", "3", "48"], capture_output=True, timeout=240, env={**os.environ, "PLAY": "1"})
    except subprocess.TimeoutExpired: return "hangs"
    log.append(r.stderr.decode(errors="replace")[-300:])
    if b"cpu" not in r.stdout: return "crash"
    a = np.fromfile(out, "<f4") if os.path.exists(out) else np.zeros(1)
    if a.size and not np.isfinite(a).all(): return "broken sound"
    return "sound" if a.size and float(np.abs(a).max()) > 1e-3 else "silent"

def check(m, old):
    t0 = time.time(); extra = INFO.get(m["id"], {}); base = {**old} if old else None
    try:
        version, url = release(m)
        if old and old.get("version") == version and old.get("url") == url: return m, old, "unchanged"
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "m.tar.gz"); fetch(url, f); data = open(f, "rb").read()
            os.makedirs(t + "/x"); tarfile.open(f).extractall(t + "/x", filter="data")
            d = next(r for r, _, fs in os.walk(t + "/x") if "module.json" in fs); mj = json.load(open(d + "/module.json"))
            glibc = newest_glibc(d)
            if tuple(map(int, glibc.split("."))) > (2, 36): raise RuntimeError(f"needs glibc {glibc}")
            r = subprocess.run([sys.executable, os.path.join(STORE, "schwung2lv2.py"), "--out", t + "/lv2", *(["--sidechain"] if extra.get("sidechain") else []), d], capture_output=True, text=True, timeout=600,
                               env={**os.environ, "SCHWUNG_LV2_BUILD": os.path.join(STORE, "bin"), "SCHWUNG_LV2_RUN": " ".join(QEMU)})
            if r.returncode: raise RuntimeError(r.stderr.strip().split("\n")[-1][:200])
            log = []; res = sound(f"{t}/lv2/schwung-{mj['id']}.lv2", log)
            if res in ("hangs", "crash", "broken sound"): raise RuntimeError(f"test run: {res} {log[-1] if log else ''}"[:200])
            new = dict(id=m["id"], name=m["name"], kind=KIND[m["component_type"]], group=m.get("subcategory", ""), about=m["description"], author=m["author"], version=version,
                       url=url, sha256=hashlib.sha256(data).hexdigest(), size=len(data), page="https://github.com/" + m["github_repo"], license=extra.get("license") or mj.get("license") or "see project page",
                       format="schwung", bundle=f"schwung-{mj['id']}.lv2", glibc=glibc, test=res)
            for k in ("needs", "folders", "sidechain", "apt"):
                if extra.get(k): new[k] = extra[k]
            if m.get("requires") and "needs" not in new: new["needs"] = m["requires"]
            return m, new, f"ok, {res}, {time.time()-t0:.0f} s"
    except Exception as e: return m, base, f"FAILED: {str(e)[:220]}"

def overview(folder, c):
    """PLUGINS.md: the list for people."""
    out = [f"# {c['name']}", "", "Made by the checker, do not edit. *Test* is what three seconds with notes gave under ARM emulation; *silent* often only means that samples, a ROM or a side chain are missing.", ""]
    for kind, title in (("synth", "Synths"), ("effect", "Effects"), ("midi", "MIDI effects")):
        r = [p for p in c["plugins"] if p["kind"] == kind]
        if r: out += [f"## {title} ({len(r)})", "", "| Plugin | What it is | Version | Test | Needs | Licence |", "|---|---|---|---|---|---|"] + ["| " + " | ".join(str(x).replace("|", "/") for x in (f"[{p['name']}]({p['page']}) `{p['id']}`", p["about"], p["version"], p.get("test", ""), p.get("needs", "") + (f" `sudo apt install {p['apt']}`" if p.get("apt") else ""), p["license"])) + " |" for p in r] + [""]
    open(os.path.join(folder, "PLUGINS.md"), "w").write("\n".join(out))

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--synths"); a.add_argument("--effects"); a.add_argument("--only", default=""); a.add_argument("--jobs", type=int, default=2); a = a.parse_args()
    cats = {}
    for kinds, folder, title in ((("synth",), a.synths, "Synths"), (("effect", "midi"), a.effects, "Effects")):
        if not folder: continue
        f = os.path.join(folder, "catalog.json"); c = json.load(open(f)) if os.path.exists(f) else dict(format=1, name=title, plugins=[])
        cats[kinds] = (f, c, {p["id"]: p for p in c["plugins"]})
    side = {k: v for ks, v in cats.items() for k in ks}; only = set(filter(None, a.only.split(",")))
    mods = [m for m in json.loads(fetch(CATALOG))["modules"] if KIND.get(m["component_type"]) in side and (not only or m["id"] in only)]
    fails = []
    def save():
        for f, c, by in cats.values():
            c["plugins"] = sorted(by.values(), key=lambda p: p["name"].lower()); json.dump(c, open(f + ".new", "w"), indent=1, ensure_ascii=False); os.replace(f + ".new", f)
    with ThreadPoolExecutor(a.jobs) as ex:
        for m, new, note in ex.map(lambda m: check(m, side[KIND[m["component_type"]]][2].get(m["id"])), mods):
            if new: side[KIND[m["component_type"]]][2][m["id"]] = new
            if note.startswith("FAILED"): fails.append(m["id"])
            if note != "unchanged": print(f"{m['id']:22} {note}", flush=True)
            save()
    save()
    for f, c, by in cats.values(): overview(os.path.dirname(f), c)
    print(f"{len(mods)} checked, {len(fails)} failed: {' '.join(fails)}")
if __name__ == "__main__": main()
