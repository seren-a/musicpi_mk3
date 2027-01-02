#!/usr/bin/env python3
"""musicpi: get, update and remove the synths, effects and the DAW of a MusicPI.

  musicpi list [synths|effects|midi|installed|updates]
  musicpi search WORD
  musicpi info ID
  musicpi install ID ...          several at once, or: all, synths, effects, midi
  musicpi choose                  tick what you want in a list, then get it all at once
  musicpi update [ID ...]         without an ID: every installed plugin that has a newer version
  musicpi update daw              the DAW itself (asks for your password)
  musicpi remove ID ...
  musicpi refresh                 fetch the lists again
  musicpi realtime                the real-time kernel: try it, measure it, keep it or not
  musicpi usb                     the USB-C socket as a MIDI instrument for a Mac or iPad, and back
  musicpi bluetooth fast          quicker answers from Bluetooth instruments
  musicpi measure                 what every plugin and effect costs on this Pi, unattended
  musicpi tags komplete.db3       take over the sample tags from the Maschine software
  musicpi source [add URL | remove NAME]   the URL of a repo or of one of its branches; add --first: this one wins

Plugins come straight from their authors. The lists say which version was tried
and the checksum of exactly that file; anything else is refused. Plugins go to
~/.lv2 and ~/.vst3, your own samples, ROMs and presets stay in ~/Schwung.
"""
import concurrent.futures, contextlib, fcntl, hashlib, html, json, os, re, shutil, subprocess, sys, tarfile, tempfile, time, urllib.error, urllib.request, zlib

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.environ.get("MUSICPI_ROOT") or os.path.join(HOME, ".local/share/musicpi")
LV2, VST3, DATA = os.path.join(HOME, ".lv2"), os.path.join(HOME, ".vst3"), os.path.join(HOME, "Schwung")
KINDS = dict(synths="synth", synth="synth", effects="effect", effect="effect", midi="midi")
JSON = False


class Stop(Exception):
    """Something the person can understand and act on."""


def say(**k):
    if JSON: print(json.dumps(k), flush=True)
    elif k.get("text"): print(k["text"], flush=True)


def step(id, what, part=None):
    """Progress: one JSON line each for the DAW, one line that changes for a terminal."""
    if JSON: print(json.dumps(dict(id=id, step=what, part=part)), flush=True)
    elif sys.stdout.isatty(): print(f"\r  {what}{'' if part is None else f' {round(part * 100)} %':6}   ", end="", flush=True)


def load(path, other):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return other


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f: json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(path + ".new", path)


def at(name): return os.path.join(ROOT, name)
def sources(): return load(at("sources.json"), [])
def installed(): return load(at("installed.json"), {})


@contextlib.contextmanager
def alone():
    """Two installs at the same time would get in each other's way."""
    os.makedirs(ROOT, exist_ok=True)
    with open(at("lock"), "w") as f:
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: raise Stop("Another install is still running.")
        shutil.rmtree(at("tmp"), ignore_errors=True)      # from an install that was stopped half way
        yield


def fetch(url, file=None, tell=None, limit=600 << 20):
    if not url.startswith("https://") and not os.environ.get("MUSICPI_TEST"): raise Stop(f"Not a safe address: {url}")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "musicpi", "Cache-Control": "no-cache"}), timeout=30) as r:
            total, got, sha = int(r.headers.get("Content-Length") or 0), 0, hashlib.sha256()
            out = open(file, "wb") if file else None; parts = []
            try:
                while block := r.read(1 << 17):
                    got += len(block); sha.update(block)
                    if got > limit: raise Stop("The file is much larger than expected.")
                    out.write(block) if out else parts.append(block)
                    if tell and total: tell(got / total)
            finally:
                if out: out.close()
            return sha.hexdigest() if file else b"".join(parts)
    except urllib.error.HTTPError as e: raise Stop(f"{url}: {'not there' if e.code == 404 else f'answer {e.code}'}")
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e: raise Stop(f"No connection ({getattr(e, 'reason', e)}).")


# ── Lists ───────────────────────────────────────────────────────────────

def refresh():
    problems = []
    for s in sources():
        try:
            c = json.loads(fetch(s["url"], limit=20 << 20))
            if c.get("format") != 1 or not isinstance(c.get("plugins"), list): raise ValueError
            save(at(f"cache/{s['name']}.json"), dict(base=s["url"].rsplit("/", 1)[0], when=time.time(), plugins=c["plugins"]))
        except Stop as e: problems.append(f"{s['name']}: {e}")
        except ValueError: problems.append(f"{s['name']}: the list is damaged")
    if problems and len(problems) == len(sources()): raise Stop(problems[0].split(": ", 1)[1])
    return problems


def age():
    """Seconds since the oldest list was fetched."""
    return time.time() - min((load(at(f"cache/{s['name']}.json"), {}).get("when", 0) for s in sources()), default=0)


def clean(p):
    """Names from a list end up in paths, so they are checked first."""
    ok = all(isinstance(p.get(k), str) for k in ("id", "name", "kind", "version", "url", "sha256", "format"))
    ok = ok and re.fullmatch(r"[\w.-]+", p["id"]) and re.fullmatch(r"[0-9a-f]{64}", p["sha256"])
    ok = ok and all(re.fullmatch(r"[\w][\w .-]*", x) for x in [*p.get("bundles", []), *p.get("folders", []), *([p["bundle"]] if "bundle" in p else [])])
    return bool(ok)


def packages():
    """id -> package. The first source that has a plugin wins."""
    r = {}
    for s in sources():
        c = load(at(f"cache/{s['name']}.json"), None)
        for p in (c or {}).get("plugins", []):
            if isinstance(p, dict) and clean(p) and p["id"] not in r:
                url = p["url"] if "://" in p["url"] else c["base"] + "/" + p["url"]
                r[p["id"]] = {**p, "url": url, "source": s["name"]}
    return r


def bundles(p): return p.get("bundles") or [p["bundle"]] if p.get("bundles") or p.get("bundle") else []
def place(name): return os.path.join(VST3 if name.endswith(".vst3") else LV2, name)


def version_here(p, have):
    if p["id"] in have: return have[p["id"]]["version"]
    if p["kind"] == "app": return ""
    b = bundles(p)                      # from an older package, before there was a list
    if b and all(os.path.isdir(place(x)) for x in b):
        return load(os.path.join(place(b[0]), "module/module.json"), {}).get("version") or "?"
    return ""


def identifiers(p):
    """What the DAW knows an installed plugin by: the URI for LV2, the path for VST3."""
    r = []
    for b in bundles(p):
        if b.endswith(".vst3"): r.append(place(b)); continue
        with contextlib.suppress(OSError):
            with open(os.path.join(place(b), "manifest.ttl"), encoding="utf-8", errors="replace") as f:
                r += re.findall(r"<([^<>\s]+)>\s+(?:a|rdf:type)\s+lv2:Plugin\b", f.read())
    return r


def overview():
    have = installed()
    r = []
    for p in packages().values():
        v = version_here(p, have)
        r.append({**p, "installed": v, "update": bool(v) and v != p["version"], **({"loads": identifiers(p)} if v and p["kind"] != "app" else {})})
    return sorted(r, key=lambda p: p["name"].lower())


# ── Installing ──────────────────────────────────────────────────────────

def unpack(file, to):
    """Only plain files, folders and links that stay inside."""
    root = os.path.realpath(to)
    with tarfile.open(file) as t:
        good, total = [], 0
        for m in t.getmembers():
            path = os.path.realpath(os.path.join(root, m.name)); total += m.size
            if not (path + os.sep).startswith(root + os.sep) or not (m.isfile() or m.isdir() or m.issym() or m.islnk()): raise Stop("The archive holds something it should not.")
            if m.issym() and not (os.path.realpath(os.path.join(os.path.dirname(path), m.linkname)) + os.sep).startswith(root + os.sep): raise Stop("The archive holds a link that leads outside.")
            if m.islnk() and not (os.path.realpath(os.path.join(root, m.linkname)) + os.sep).startswith(root + os.sep): raise Stop("The archive holds a link that leads outside.")
            m.mode = (m.mode & 0o755) | 0o600 | (0o100 if m.isdir() else 0); m.uid = m.gid = os.getuid() and m.uid; good.append(m)
        if total > 2 << 30: raise Stop("The archive is too large.")
        for m in good: t.extract(m, root, set_attrs=not m.issym())


def files_in(folder):
    r = []
    for d, dirs, names in os.walk(folder):
        r += [os.path.relpath(os.path.join(d, n), folder) for n in [*names, *(x for x in dirs if os.path.islink(os.path.join(d, x)))]]
    return sorted(r)


def convert(p, folder, out):
    """Schwung module -> LV2 plugin, with the module's own list of parameters."""
    d = next((r for r, _, f in os.walk(folder) if "module.json" in f), None)
    if d is None: raise Stop("There is no module in the archive.")
    cmd = [sys.executable, os.path.join(HERE, "schwung2lv2.py"), "--out", out, *(["--sidechain"] if p.get("sidechain") else []), d]
    r = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "SCHWUNG_LV2_BUILD": os.path.join(HERE, "bin")})
    if r.returncode: raise Stop("The module does not start here: " + (r.stderr.strip().split("\n")[-1] or "no reason given")[:200])


def own_folders(p, bundle):
    """ROMs, SoundFonts and so on live in ~/Schwung/<id>/ and are linked into the plugin."""
    for f in p.get("folders", []):
        inside, mine = os.path.join(bundle, "module", f), os.path.join(DATA, p["id"], f); os.makedirs(mine, exist_ok=True)
        if os.path.isdir(inside) and not os.path.islink(inside):
            for rel in files_in(inside):
                to = os.path.join(mine, rel)
                if not os.path.lexists(to): os.makedirs(os.path.dirname(to), exist_ok=True); shutil.copy2(os.path.join(inside, rel), to)
            shutil.rmtree(inside)
        if not os.path.lexists(inside): os.makedirs(os.path.dirname(inside), exist_ok=True); os.symlink(mine, inside)


def swap(new, target, known):
    """Puts the new bundle in place in one go. Files somebody added to the old one come along."""
    os.makedirs(os.path.dirname(target), exist_ok=True); old = None
    if os.path.lexists(target):
        if known is not None:
            for rel in files_in(target):
                here, there = os.path.join(target, rel), os.path.join(new, rel)
                if rel not in known and not os.path.lexists(there) and not os.path.islink(here):
                    with contextlib.suppress(OSError): os.makedirs(os.path.dirname(there), exist_ok=True); shutil.copy2(here, there)
        old = tempfile.mkdtemp(dir=at("tmp")); os.rename(target, os.path.join(old, "x"))
    try: os.rename(new, target)
    except OSError:
        if old: os.rename(os.path.join(old, "x"), target)
        raise
    if old: shutil.rmtree(old, ignore_errors=True)


def newest_glibc():
    try: return tuple(map(int, os.confstr("CS_GNU_LIBC_VERSION").split()[1].split(".")))
    except (ValueError, AttributeError, OSError): return (0, 0)


class Ahead:
    """Fetches the next few files while one is being installed. The network is the slow part."""
    def __init__(self, todo, at_once=4):
        self.todo, self.pool, self.files = todo, concurrent.futures.ThreadPoolExecutor(at_once), {}
        self.keep, self.stop = at_once, False
    def tell(self, _):
        if self.stop: raise Stop("Stopped.")
    def look(self, i):
        for p in self.todo[i:i + self.keep]:
            if p["id"] not in self.files:
                os.makedirs(at("tmp"), exist_ok=True); file = os.path.join(at("tmp"), p["id"] + ".ahead")
                self.files[p["id"]] = (file, self.pool.submit(fetch, p["url"], file, self.tell))
    def get(self, id):
        """The file and its checksum, or None if it has to be fetched the ordinary way."""
        file, job = self.files.get(id, (None, None))
        if job is None: return None
        try:
            while True:
                try: return file, job.result(timeout=.5)
                except concurrent.futures.TimeoutError: step(id, "Downloading")
        except Exception: return None
    def drop(self, id):
        if id in self.files:
            with contextlib.suppress(OSError): os.remove(self.files[id][0])
    def close(self):
        self.stop = True; self.pool.shutdown(wait=True, cancel_futures=True)
        for id in self.files: self.drop(id)


ahead = None


def install(p):
    id = p["id"]
    if os.uname().machine != "aarch64" and not os.environ.get("MUSICPI_TEST"): raise Stop("Plugins are for 64-bit ARM, this is something else.")
    if p.get("glibc") and tuple(map(int, p["glibc"].split("."))) > newest_glibc(): raise Stop(f"Needs a newer system (glibc {p['glibc']}).")
    os.makedirs(at("tmp"), exist_ok=True)
    if shutil.disk_usage(ROOT).free < 4 * p.get("size", 0) + (50 << 20): raise Stop("Not enough free space on the card.")
    with tempfile.TemporaryDirectory(dir=at("tmp")) as t:
        file = os.path.join(t, "file"); last = [0.0]
        def tell(x):
            if x - last[0] >= .04 or x == 1: last[0] = x; step(id, "Downloading", x)
        step(id, "Downloading", 0)
        early = ahead.get(id) if ahead else None
        if early: os.replace(early[0], file)
        if (early[1] if early else fetch(p["url"], file, tell)) != p["sha256"]:
            raise Stop("The file is not the one that was tested, so it was not installed. A newer version may be out; try again after the list has caught up.")
        step(id, "Installing"); os.makedirs(t + "/x"); unpack(file, t + "/x")
        if p["kind"] == "app": return app(p, t + "/x")
        out = t + "/x"
        if p["format"] == "schwung": out = t + "/lv2"; convert(p, t + "/x", out)
        if any(not os.path.isdir(os.path.join(out, b)) for b in bundles(p)) or not bundles(p): raise Stop("The archive does not hold what the list says.")
        have = installed(); before = have.get(id, {}).get("files", {}); files = {}
        for b in bundles(p):
            new = os.path.join(out, b); files[b] = files_in(new)
            for d, _, names in os.walk(new):
                for n in names:                    # helper programs
                    f = os.path.join(d, n)
                    if not os.path.islink(f):
                        with open(f, "rb") as h:
                            if h.read(4) == b"\x7fELF": os.chmod(f, 0o755)
            if p["format"] == "schwung":
                with open(os.path.join(new, "module", "SOURCE.txt"), "w") as f: f.write(f"{p['name']} {p['version']} by {p.get('author', '?')}\n{p.get('page', '')}\n{p['url']}\nLicence: {p.get('license', '?')}\n")
                files[b] += ["module/SOURCE.txt", "presets.txt"]; own_folders(p, new)
            swap(new, place(b), before.get(b))
            if p["format"] == "schwung": step(id, "Reading presets"); preset_names(place(b))
    if id.startswith("monomodule"): monomachine()
    have = installed(); have[id] = dict(version=p["version"], bundles=bundles(p), files=files, source=p["source"], when=int(time.time())); save(at("installed.json"), have)


def monomachine():
    """Monomodule asks for Elektron's OS file in a file dialog, which a MusicPI cannot show. So it looks in one fixed place."""
    want = os.path.join(DATA, "monomodule/os/Elektron_SFX6-60_OS1.32B.syx"); os.makedirs(os.path.dirname(want), exist_ok=True)
    f = os.path.join(HOME, ".config/Shnolk/Monomachine/settings.xml")
    if not os.path.exists(f):
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8") as h: h.write(f'<?xml version="1.0" encoding="UTF-8"?>\n\n<MonomachineSettings osPath="{html.escape(want)}"/>\n')


def app(p, folder):
    """The DAW brings its own script; the store replaces itself."""
    if p["id"] == "store":
        src = os.path.join(folder, "store")
        if not os.path.exists(os.path.join(src, "musicpi.py")): raise Stop("The archive does not hold what the list says.")
        for rel in files_in(src):
            to = os.path.join(HERE, rel); os.makedirs(os.path.dirname(to), exist_ok=True); shutil.copy2(os.path.join(src, rel), to + ".new"); os.chmod(to + ".new", 0o755 if rel == "musicpi.py" or rel.startswith("bin/") else 0o644); os.replace(to + ".new", to)
        fresh_bridge()
    else:
        if JSON or not sys.stdin.isatty() and not os.environ.get("MUSICPI_TEST"): raise Stop("The DAW cannot replace itself while it runs. In a terminal: musicpi update daw")
        if subprocess.run(["bash", os.path.join(folder, "installieren.sh"), "--nur-daw"]).returncode: raise Stop("The DAW was not changed.")
    have = installed(); have[p["id"]] = dict(version=p["version"], bundles=[], source=p["source"], when=int(time.time())); save(at("installed.json"), have)


def fresh_bridge():
    """A repaired bridge has to reach the plugins that are already there."""
    new = os.path.join(HERE, "bin/bridge.so")
    if not os.path.isdir(LV2) or not os.path.exists(new): return
    for b in os.listdir(LV2):
        f = os.path.join(LV2, b, "bridge.so")
        if b.startswith("schwung-") and os.path.exists(f):
            with open(f, "rb") as x, open(new, "rb") as y: same = x.read() == y.read()
            if not same: shutil.copy2(new, f + ".new"); os.replace(f + ".new", f)


def preset_names(bundle):
    """Goes through the presets of a module once and writes down what they are called, for the list in the DAW. An empty file: it has none."""
    d, to = os.path.join(bundle, "module"), os.path.join(bundle, "presets.txt"); lines = []
    keys = [("preset", "preset_count", "preset_name")]
    def walk(x):
        for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else []: walk(v)
        if isinstance(x, dict) and all(isinstance(x.get(k), str) for k in ("list_param", "count_param", "name_param")):
            t = (x["list_param"], x["count_param"], x["name_param"])
            if t not in keys: keys.append(t)
    with contextlib.suppress(Exception):
        with open(os.path.join(d, "module.json"), encoding="utf-8") as f: walk(json.load(f))
        with open(os.path.join(bundle, "dsp_name"), encoding="utf-8") as f: so = f.read().strip()
        r = subprocess.run([*os.environ.get("SCHWUNG_LV2_RUN", "").split(), os.path.join(HERE, "bin/presetnames"), d, so, *[k for t in keys for k in t]], capture_output=True, timeout=120)
        rows = [x.split("\t") for x in r.stdout.decode(errors="replace").split("\n") if x.count("\t") == 2]
        for key, _, _ in keys:
            mine = [x for x in rows if x[0] == key]
            # One name for many is not a name but a module that is slow, or shy
            if len(mine) > 1 and 2 * len({x[2] for x in mine if x[2]}) > len(mine): lines += mine
    with contextlib.suppress(OSError):
        with open(to + ".new", "w", encoding="utf-8") as f: f.write("".join("\t".join(x) + "\n" for x in lines))
        os.replace(to + ".new", to)
    return len(lines)


def missing_names():
    """For plugins that were installed before there were lists."""
    n, todo = 0, [f for b in (sorted(os.listdir(LV2)) if os.path.isdir(LV2) else []) for f in [os.path.join(LV2, b)]
                  if b.startswith("schwung-") and os.path.isdir(os.path.join(f, "module")) and not os.path.exists(os.path.join(f, "presets.txt"))]
    for i, f in enumerate(todo):
        if JSON: say(name="Preset names", step="Reading them once", part=i / len(todo))
        n += preset_names(f)
    return n


def remove(p):
    have = installed(); names = have.get(p["id"], {}).get("bundles") or bundles(p)
    if p["kind"] == "app": raise Stop("To go back to the original DAW: bash zurueck-zum-original.sh")
    if not any(os.path.lexists(place(b)) for b in names): raise Stop(f"{p['name']} is not installed.")
    os.makedirs(at("tmp"), exist_ok=True); gone = tempfile.mkdtemp(dir=at("tmp"))
    for i, b in enumerate(names):
        if os.path.lexists(place(b)): os.rename(place(b), os.path.join(gone, str(i)))
    shutil.rmtree(gone, ignore_errors=True)
    if have.pop(p["id"], None): save(at("installed.json"), have)


# ── Commands ────────────────────────────────────────────────────────────

def pick(words, everything):
    r = []
    for w in words:
        if w == "all": r += [p for p in everything if p["kind"] != "app"]
        elif w in KINDS: r += [p for p in everything if p["kind"] == KINDS[w]]
        else:
            hit = [p for p in everything if p["id"].lower() == w.lower()] or [p for p in everything if p["name"].lower() == w.lower()]
            if not hit:
                near = [p["id"] for p in everything if w.lower() in (p["id"] + " " + p["name"]).lower()][:5]
                raise Stop(f"There is no plugin called {w}." + (f" Did you mean: {', '.join(near)}?" if near else ""))
            r += hit
    return list({p["id"]: p for p in r}.values())


def many(todo, act, done):
    global ahead
    if act is install and len(todo) > 1:
        ahead = Ahead(todo)
        try: return each(todo, act, done)
        finally: ahead.close(); ahead = None
    return each(todo, act, done)


def each(todo, act, done):
    bad = []
    for i, p in enumerate(todo):
        if ahead: ahead.look(i)
        head = f"[{i + 1}/{len(todo)}] " if len(todo) > 1 else ""
        say(id=p["id"], name=p["name"], number=i + 1, of=len(todo), text=f"{head}{p['name']} {p['version'] if act is install else ''}".rstrip())
        try: act(p)
        except Stop as e: bad.append(p["name"]); say(id=p["id"], failed=str(e), text=f"\r  Failed: {e}"); continue
        except Exception as e:      # one bad plugin must not stop the others
            why = "The archive is damaged." if isinstance(e, (tarfile.TarError, EOFError, zlib.error)) else f"{type(e).__name__}: {e}"
            bad.append(p["name"]); say(id=p["id"], failed=why, text=f"\r  Failed: {why}"); continue
        note = "".join(f"\n  Needs: {x}" for x in [p.get("needs")] if x) + (f"\n  Also: sudo apt install {p['apt']}" if p.get("apt") else "") if act is install else ""
        say(id=p["id"], ok=done, needs=p.get("needs", ""), text=f"\r  {done}.                {note}")
    say(finished=True, failed_count=len(bad), done_count=len(todo) - len(bad), text=f"{len(todo) - len(bad)} of {len(todo)} {done.lower()}." + (f" Failed: {', '.join(bad)}" if bad else "") if len(todo) > 1 else "")
    return 1 if bad else 0


def choose(everything):
    """A list to tick things in. Returns the ids, or None if the person left it."""
    import curses, locale
    locale.setlocale(locale.LC_ALL, "")
    parts = [("Synths", "synth"), ("Effects", "effect"), ("MIDI effects", "midi")]
    have = [p for p in everything if p["kind"] != "app"]
    if not have: raise Stop("The lists are empty. Try: musicpi refresh")

    def run(w):
        with contextlib.suppress(curses.error): curses.curs_set(0)
        with contextlib.suppress(curses.error): curses.use_default_colors(); curses.init_pair(1, curses.COLOR_MAGENTA, -1)
        pink = curses.color_pair(1) if curses.has_colors() else 0
        w.keypad(True); on, row, top, word, typing = set(), 0, 0, "", False
        with contextlib.suppress(curses.error): curses.mousemask(curses.BUTTON1_PRESSED | curses.BUTTON1_CLICKED | curses.BUTTON4_PRESSED | getattr(curses, "BUTTON5_PRESSED", 0)); curses.mouseinterval(0)
        while True:
            rows = []
            for title, kind in parts:
                hit = [p for p in have if p["kind"] == kind and word.lower() in " ".join(str(p.get(k, "")) for k in ("id", "name", "about", "author", "group")).lower()]
                if hit: rows += [(title, kind, hit), *hit]
            h, b = w.getmaxyx(); space = max(1, h - 4)
            row = max(0, min(row, len(rows) - 1)); top = max(0, min(max(top, row - space + 1), row, max(0, len(rows) - space)))
            if row == 1: top = 0
            def put(y, x, t, a=0):
                with contextlib.suppress(curses.error): w.addnstr(y, x, t, max(0, b - x - 1), a)
            w.erase()
            size = sum(p.get("size", 0) for p in have if p["id"] in on) / 1e6
            put(0, 0, "Which plugins do you want?", pink | curses.A_BOLD); put(0, 29, f"{len(on)} chosen" + (f", {size:.1f} MB" if on else ""))
            put(1, 0, f"Search: {word}_" if typing else f"Search: {word}  (Esc clears)" if word else "")
            for y, x in enumerate(rows[top:top + space]):
                here = curses.A_REVERSE if top + y == row else 0
                if isinstance(x, tuple):
                    n = sum(p["id"] in on or bool(p["installed"]) for p in x[2])
                    put(y + 2, 0, f"[{'x' if n == len(x[2]) else '-' if n else ' '}] {x[0]} ({len(x[2])})".ljust(b), here | pink | curses.A_BOLD)
                else:
                    mark = "=" if x["installed"] else "x" if x["id"] in on else " "
                    put(y + 2, 0, f"  [{mark}] {x['name'][:22]:22} {x.get('size', 0) / 1e6:5.1f} MB  {x.get('about', '')}".ljust(b), here)
            if not rows: put(2, 2, "Nothing by that name.")
            put(h - 1, 0, "Arrows move   Space ticks   a everything   / search   Enter get them   q none", pink)
            w.refresh(); k = w.getch()
            def flip(items):
                items = {p["id"] for p in items if not p["installed"]}
                if items <= on: on.difference_update(items)
                else: on.update(items)
            def tick():
                if rows: flip(rows[row][2] if isinstance(rows[row], tuple) else [rows[row]])
            if k == curses.KEY_MOUSE:
                with contextlib.suppress(curses.error):
                    _, mx, my, _, what = curses.getmouse()
                    if what & curses.BUTTON4_PRESSED: row -= 3
                    elif what & getattr(curses, "BUTTON5_PRESSED", 0): row += 3
                    elif 0 <= my - 2 < space and top + my - 2 < len(rows): row = top + my - 2; tick()
            elif k == curses.KEY_UP: row -= 1
            elif k == curses.KEY_DOWN: row += 1
            elif k == curses.KEY_PPAGE: row -= space
            elif k == curses.KEY_NPAGE: row += space
            elif k == curses.KEY_HOME: row = 0
            elif k == curses.KEY_END: row = len(rows)
            elif k in (10, 13, curses.KEY_ENTER):
                if typing: typing = False
                else: return [p["id"] for p in have if p["id"] in on]
            elif k == 27: word, typing = "", False
            elif typing and k in (8, 127, curses.KEY_BACKSPACE): word = word[:-1]
            elif typing and 32 <= k < 127: word += chr(k); row = 0
            elif k == ord(" "): tick(); row += not isinstance(rows[row], tuple) if rows else 0
            elif k in (ord("a"), ord("A")): flip([p for x in rows if isinstance(x, tuple) for p in x[2]])
            elif k == ord("/"): typing = True
            elif k in (ord("q"), ord("Q")): return None
    os.environ.setdefault("ESCDELAY", "25")
    try: return curses.wrapper(run)
    except curses.error as e: raise Stop(f"This terminal cannot show the list ({e}). musicpi list shows everything, musicpi install ID gets it.")


def table(rows):
    for title, kind in (("Synths", "synth"), ("Effects", "effect"), ("MIDI effects", "midi"), ("System", "app")):
        r = [p for p in rows if p["kind"] == kind]
        if not r: continue
        print(f"\n{title}")
        for p in r:
            state = f"update {p['installed']} > {p['version']}" if p["update"] else f"installed {p['installed']}" if p["installed"] else p["version"]
            print(f"  {p['id']:20} {p['name'][:22]:22} {state:24} {p.get('about', '')[:70]}")
    if not rows: print("Nothing here.")


def main(a):
    global JSON
    if "--json" in a: JSON = True; a = [x for x in a if x != "--json"]
    cmd, rest = (a[0], a[1:]) if a else ("help", [])
    if cmd in ("help", "-h", "--help"): print(__doc__.strip()); return 0
    if os.getuid() == 0 and not os.environ.get("MUSICPI_TEST"): raise Stop("Please run it without sudo.")
    if cmd == "realtime":
        import realtime
        try: return realtime.main(rest)
        except realtime.Stop as e: raise Stop(str(e))
    if cmd in ("usb", "bluetooth"):
        import usbmode
        try: return usbmode.main(cmd, rest)
        except usbmode.Stop as e: raise Stop(str(e))
    if cmd == "measure":
        import measure
        try: return measure.main(rest)
        except measure.Stop as e: raise Stop(str(e))
    if cmd == "names":                  # the DAW asks for this by itself
        with alone(): n = missing_names()
        say(finished=True, text=f"{n} preset names read."); return 0
    if cmd == "source":
        s = sources()
        first = "--first" in rest; rest = [x for x in rest if x != "--first"]
        if len(rest) == 2 and rest[0] == "add":
            url = rest[1]; m = re.fullmatch(r"(?:https://)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/tree/([\w./-]+?))?/?", url)
            if m: url = f"https://raw.githubusercontent.com/{m[1]}/{m[2]}/{m[3] or 'HEAD'}/catalog.json"
            name = re.sub(r"[^\w-]", "-", (m[3] or m[2]) if m else [x for x in url.split("/")[2:-1] if x not in ("main", "master")][-1])
            new = [dict(name=name, url=url)]; old = [x for x in s if x["name"] != name]; save(at("sources.json"), new + old if first else old + new); refresh(); print(f"Added: {name}")
        elif len(rest) == 2 and rest[0] == "remove": save(at("sources.json"), [x for x in s if x["name"] != rest[1]]); print("Removed. Installed plugins stay.")
        else: [print(f"  {x['name']:20} {x['url']}") for x in s]
        return 0
    if cmd == "tags":
        if not rest: raise Stop("Which file? musicpi tags komplete.db3")
        return maschine_tags(rest[0], rest[1] if len(rest) > 1 else os.path.join(HOME, "maschinepi/sample-tags.tsv"))
    if cmd == "refresh" or not packages():
        with alone(): problems = refresh()
        for x in problems: say(warning=x, text=f"Not reached: {x}")
        if cmd == "refresh": say(finished=True, text=f"{len(packages())} entries, {sum(p['update'] for p in overview())} updates."); return 0
    # An old list points to files that a newer version has replaced. Without a network, what is there has to do.
    if cmd in ("install", "update") and rest or cmd in ("list", "search", "info", "choose") and not JSON and age() > 6 * 3600:
        with contextlib.suppress(Stop), alone(): refresh()
    everything = overview()
    if cmd == "list":
        w = rest[0] if rest else ""
        rows = [p for p in everything if not w or w == "installed" and p["installed"] or w == "updates" and p["update"] or KINDS.get(w) == p["kind"]]
        if JSON: print(json.dumps(rows, ensure_ascii=False))
        else: table(rows)
    elif cmd == "choose":               # --save FILE only writes the ids down, for the installer
        if JSON or not sys.stdin.isatty() or not sys.stdout.isatty(): raise Stop("The list needs a terminal. Otherwise: musicpi install ID ...")
        ids = choose(everything)
        if rest[:1] == ["--save"] and len(rest) == 2:
            with open(rest[1], "w") as f: f.write("\n".join(ids or []))
        elif ids:
            with alone(): return many(pick(ids, everything), install, "Installed")
        else: say(text="Nothing chosen.")
    elif cmd == "search" and rest:
        w = " ".join(rest).lower(); table([p for p in everything if w in " ".join(str(p.get(k, "")) for k in ("id", "name", "about", "author", "group")).lower()])
    elif cmd == "info" and rest:
        for p in pick(rest, everything):
            print(f"{p['name']} {p['version']}  ({p['id']})\n  {p.get('about', '')}\n  by {p.get('author', '?')}, {p.get('license', '?')}, {p.get('page', '')}\n  installed: {p['installed'] or 'no'}, test run: {p.get('test', '?')}, {p.get('size', 0) / 1e6:.1f} MB, from {p['source']}")
            if p.get("needs"): print(f"  needs: {p['needs']}")
    elif cmd in ("install", "update", "remove"):
        if cmd == "update" and not rest:
            with alone(): refresh()
            everything = overview(); todo = [p for p in everything if p["update"] and p["id"] != "daw"]
            todo.sort(key=lambda p: p["id"] != "store")
            if any(p["update"] and p["id"] == "daw" for p in everything): say(text="There is a new DAW: musicpi update daw")
            if not todo: say(finished=True, failed_count=0, text="Everything is up to date."); return 0
        elif not rest: raise Stop(f"Which one? For example: musicpi {cmd} plaits")
        else: todo = pick(rest, everything)
        if cmd == "install" and len(todo) > 1: todo = [p for p in todo if not p["installed"] or p["update"]]
        with alone(): return many(todo, remove if cmd == "remove" else install, "Removed" if cmd == "remove" else "Installed")
    else: raise Stop("I do not know that command. musicpi help shows them all.")
    return 0


GENERIC = {"loops", "one shots", "one-shots", "full", "combo", "other", "loop", ""}
TYPES = {"vocal": "Vocals", "sound effects": "FX", "sound fx": "FX", "multi-fx": "FX", "drum": "Drums"}


def maschine_tags(path, out):
    """Maschine keeps its tags in a database, not in the samples. One line each: name, folders, size,
    loop or one-shot, type, subtype, tempo. The DAW finds the samples again by name and size."""
    import sqlite3, unicodedata
    if not os.path.isfile(path): raise Stop(f"Not there: {path}")
    st = os.stat(path)
    try:
        db = sqlite3.connect(f"file:{urllib.request.pathname2url(os.path.abspath(path))}?mode=ro&immutable=1", uri=True)
        db.text_factory = lambda b: b.decode("utf-8", "replace")
        tags = {}
        for i, a, b in db.execute("select x.sound_info_id, c.category, c.subcategory from k_sound_info_category x join k_category c on c.id = x.category_id"):
            tags.setdefault(i, []).append((a or "", b or ""))
        rows = db.execute("select id, file_name, file_size, device_type_flags, tempo from k_sound_info where lower(file_ext) in ('wav', 'aif', 'aiff', 'flac', 'mp3', 'ogg')").fetchall()
    except sqlite3.Error as e: raise Stop(f"This is no database of Maschine 2 or 3, or it is not complete: {e}")
    lines, tagged, clean = [f"#maschine 1 {int(st.st_mtime)} {st.st_size}"], 0, lambda s: re.sub(r"[\t\r\n]", " ", s).strip()
    for i, file, size, flags, tempo in rows:
        kind, sub = "", ""
        # Several tags: the most telling one. "Loops" and "One Shots" say nothing new.
        mine = sorted(tags.get(i, []), key=lambda t: (t[0].lower() in GENERIC, t[1].lower() in GENERIC, t))
        if mine:
            kind, sub = mine[0]
            if sub.lower() in GENERIC: sub = ""
            if kind.lower() in GENERIC: kind, sub = sub, ""
            kind = TYPES.get(kind.lower(), kind)
        folder, _, name = file.replace("\\", "/").rpartition("/")
        what = "L" if flags & 8 else "O" if flags & 4 else ""
        if any(w.lower() in ("loop", "loops") for t in tags.get(i, []) for w in t): what = "L"
        elif i not in tags and what == "O": what = ""      # Maschine calls everything it knows nothing about a one-shot
        if not what and not kind: continue
        tagged += bool(kind)
        for form in {unicodedata.normalize(f, name + "\n" + "/".join(folder.split("/")[-4:])) for f in ("NFC", "NFD")}:   # a Mac takes letters like ä apart
            n, f = form.split("\n")
            lines.append("\t".join((clean(n.lower()), clean(f), str(size), what, clean(kind), clean(sub), str(round(tempo or 0)))))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out + ".new", "w", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")
    os.replace(out + ".new", out)
    say(finished=True, text=f"{len(rows)} samples, {tagged} of them with tags.")
    return 0


if __name__ == "__main__":
    # The DAW runs in real time; whatever it starts must not get in the way of the sound.
    with contextlib.suppress(OSError, AttributeError): os.sched_setscheduler(0, os.SCHED_OTHER, os.sched_param(0))
    with contextlib.suppress(OSError): os.nice(19)
    os.umask(0o022)
    try: sys.exit(main(sys.argv[1:]))
    except Stop as e:
        say(finished=True, error=str(e), text=str(e)); sys.exit(1)
    except KeyboardInterrupt: print("\nStopped."); sys.exit(130)
