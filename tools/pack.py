#!/usr/bin/env python3
"""Packs something of our own and enters it into a catalogue.

  pack.py REPO ID VERSION KIND "Name" "What it is" FOLDER|BUNDLE ... [--needs TEXT] [--license L] [--page URL] [--author A] [--group G] [--test T] [--app]
"""
import argparse, hashlib, json, os, re, subprocess, sys, tarfile
a = argparse.ArgumentParser(); [a.add_argument(x) for x in ("repo", "id", "version", "kind", "name", "about")]; a.add_argument("paths", nargs="+"); a.add_argument("--app", action="store_true")
for x in ("needs", "license", "page", "author", "group", "test"): a.add_argument("--" + x, default="")
a = a.parse_args(); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from refresh import newest_glibc, overview
sub = "dist" if a.app else "packages"; os.makedirs(os.path.join(a.repo, sub), exist_ok=True); name = f"{sub}/{a.id}-{a.version}.tar.gz"; f = os.path.join(a.repo, name)
def plain(i): i.uid = i.gid = 0; i.uname = i.gname = ""; i.mtime = 1767225600; return None if "__pycache__" in i.name else i
with tarfile.open(f, "w:gz", compresslevel=9) as t:
    for p in a.paths: t.add(p.rstrip("/"), os.path.basename(p.rstrip("/")), filter=plain)
for old in os.listdir(os.path.join(a.repo, sub)):
    if re.fullmatch(re.escape(a.id) + r"-[\d.]+\.tar\.gz", old) and old != os.path.basename(name): os.remove(os.path.join(a.repo, sub, old))
data = open(f, "rb").read(); g = max((newest_glibc(p) for p in a.paths), key=lambda v: tuple(map(int, v.split("."))))
c = os.path.join(a.repo, "catalog.json"); j = json.load(open(c)) if os.path.exists(c) else dict(format=1, name="MusicPI", plugins=[])
e = dict(id=a.id, name=a.name, kind="app" if a.app else a.kind, group="" if a.app else a.kind, about=a.about, author=a.author or "seren.a", version=a.version, url=name, sha256=hashlib.sha256(data).hexdigest(), size=len(data),
         page=a.page or "https://github.com/seren-a/musicpi_mk3/tree/musicpi-daw", license=a.license or "GPL-3.0", format="package", test=a.test or "see README")
if not a.app: e["bundles"] = [os.path.basename(p.rstrip("/")) for p in a.paths]
if g != "0.0": e["glibc"] = g
if a.needs: e["needs"] = a.needs
if not a.app: e["group"] = a.group or {"synth": "macro-hybrid", "effect": "utility"}.get(a.kind, "")
j["plugins"] = sorted([x for x in j["plugins"] if x["id"] != a.id] + [e], key=lambda p: p["name"].lower()); json.dump(j, open(c, "w"), indent=1, ensure_ascii=False)
if not a.app: overview(a.repo, j)
print(name, f"{len(data) / 1e6:.1f} MB, glibc {g}")
