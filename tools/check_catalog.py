#!/usr/bin/env python3
"""Is the catalogue of a branch in order?   check_catalog.py FOLDER
Looks at the entries, and at the size and checksum of every file that lies in the branch itself."""
import hashlib, json, os, sys, tarfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "store")); sys.dont_write_bytecode = True
import musicpi
root = sys.argv[1]; bad = []; seen = {}
c = json.load(open(os.path.join(root, "catalog.json"), encoding="utf-8")); used = set()
if c.get("format") != 1: bad.append("format is not 1")
for p in c["plugins"]:
    id = p.get("id", "?")
    if id in seen: bad.append(f"{id}: twice")
    seen[id] = p
    if not musicpi.clean(p): bad.append(f"{id}: something is missing or not allowed"); continue
    if p["kind"] not in ("synth", "effect", "midi", "app"): bad.append(f"{id}: unknown kind {p['kind']}")
    if "://" in p["url"]:
        if not p["url"].startswith("https://"): bad.append(f"{id}: not https")
        continue
    f = os.path.join(root, p["url"]); used.add(os.path.normpath(f))
    if not os.path.exists(f): bad.append(f"{id}: {p['url']} is missing"); continue
    data = open(f, "rb").read()
    if len(data) != p["size"] or hashlib.sha256(data).hexdigest() != p["sha256"]: bad.append(f"{id}: {p['url']} is not the file in the list, please use pack.py")
    names = {n.split("/")[0] for n in tarfile.open(f).getnames()}
    bad += [f"{id}: {b} is not in the archive" for b in p.get("bundles", []) if b not in names]
for d in ("dist", "packages"):
    for n in sorted(os.listdir(os.path.join(root, d))) if os.path.isdir(os.path.join(root, d)) else []:
        if n.endswith(".tar.gz") and os.path.normpath(os.path.join(root, d, n)) not in used: bad.append(f"{d}/{n}: in no list")
print("\n".join(bad) or f"{len(seen)} entries, all in order"); sys.exit(bool(bad))
