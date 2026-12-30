"""musicpi measure: what every plugin, effect and page costs on this Pi, one at a time.

  musicpi measure                  everything that has not been measured yet, unattended
  musicpi measure WORD ...         only what has one of these words in its name or kind
                                   (synth, effect, midi, master, stepfx, channel, page)
  musicpi measure --again          forget the old numbers and begin anew
  musicpi measure --report         only write the report again

The DAW stops meanwhile and starts again afterwards. Every plugin runs in a
process of its own, so one that crashes or hangs is noted and the next one
follows. Stop with Ctrl+C at any time; the next run goes on from there.
"""
import html, json, os, re, shutil, signal, subprocess, sys, threading, time

HOME = os.path.expanduser("~")
FOLDER = os.path.join(HOME, "maschinepi/measure")
RESULTS, REPORT = os.path.join(FOLDER, "results.json"), os.path.join(FOLDER, "report.html")
STATUS = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "musicpi-audio.json")
SERVICE = "maschinepi.service"
LIMIT = int(os.environ.get("MUSICPI_MEASURE_LIMIT", "150"))          # seconds for one plugin


class Stop(Exception): pass


def load(path, other):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return other


def save(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f: f.write(text)
    os.replace(path + ".new", path)


def quiet(*a):
    try: r = subprocess.run(a, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired): return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def daw():
    """The command that starts the DAW, as a list."""
    if os.environ.get("MUSICPI_DAW"): return os.environ["MUSICPI_DAW"].split()
    m = re.search(r"path=([^ ;]+)", quiet("systemctl", "show", "-p", "ExecStart", "--value", SERVICE))
    p = m[1] if m else shutil.which("maschinepi") or "/usr/local/bin/maschinepi"
    if not os.path.exists(p): raise Stop("The DAW was not found.")
    return [p]


def lines(text):
    for l in text.splitlines():
        if l.startswith("MEASURE "):
            try: yield json.loads(l[8:])
            except ValueError: pass


def ask(what, block, rate, limit=LIMIT):
    """(numbers, what went wrong)"""
    p = subprocess.Popen([*daw(), "--measure", what, str(block), str(rate)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)
    try: out, _ = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); p.communicate()
        return {}, "hangs"
    except BaseException:
        os.killpg(p.pid, signal.SIGKILL); p.communicate()
        raise
    found = list(lines(out.decode("utf-8", "replace")))
    if what == "list": return found, ""
    if p.returncode < 0: return found[-1] if found else {}, "crashes (" + signal.Signals(-p.returncode).name + ")"
    if not found: return {}, "gives no answer"
    return found[-1], found[-1].get("problem", "")


# ── The Pi ──────────────────────────────────────────────────────────────

def number(path):
    try:
        with open(path) as f: return int(f.read())
    except (OSError, ValueError): return 0
def heat(): return number("/sys/class/thermal/thermal_zone0/temp") / 1000
def throttled():
    m = re.search(r"0x([0-9a-f]+)", quiet("vcgencmd", "get_throttled"))
    return int(m[1], 16) if m else 0
def model():
    try:
        with open("/proc/device-tree/model") as f: return f.read().strip("\0\n ")
    except OSError: return os.uname().machine


class Machine:
    """The DAW out of the way, the processor at one speed, and all of it back at the end."""
    GOVERNOR = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"

    def __enter__(self):
        self.ran = quiet("systemctl", "is-active", SERVICE) == "active"
        self.root = self.ran or os.path.exists(self.GOVERNOR)
        self.done = threading.Event()
        self.before = ""
        if self.root:
            # Asked once now, so that nobody has to be there at the end
            if subprocess.run(["sudo", "-v"]).returncode: raise Stop("Without the password the DAW cannot be stopped and started.")
            threading.Thread(target=self.stay, daemon=True).start()
        if self.ran: subprocess.run(["sudo", "systemctl", "stop", SERVICE])
        try:
            with open(self.GOVERNOR) as f: self.before = f.read().strip()
        except OSError: pass
        if self.before and self.before != "performance": self.governor("performance")
        return self

    def stay(self):
        while not self.done.wait(50): subprocess.run(["sudo", "-n", "-v"], capture_output=True)

    def governor(self, to):
        subprocess.run(["sudo", "sh", "-c", f"for f in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do echo {to} > $f; done"], capture_output=True)

    def __exit__(self, *_):
        self.done.set()
        if self.before and self.before != "performance": self.governor(self.before)
        if self.ran: subprocess.run(["sudo", "systemctl", "start", SERVICE]); print("The DAW is running again.")


def cool():
    """A hot Pi slows down, and then the numbers are worth nothing."""
    if heat() < 76: return
    print(f"  {heat():.0f} degrees, waiting until it has cooled down ...", flush=True)
    for _ in range(60):
        time.sleep(3)
        if heat() < 68: return


# ── What the numbers mean ───────────────────────────────────────────────

GRADES = ["light", "good", "heavy", "too much", "broken"]
NAMES = dict(light="leicht", good="gut", heavy="schwer", broken="geht nicht") | {"too much": "zu schwer"}


def share(r, key, what="mean"): return (r.get(key) or {}).get(what, 0)
def load_of(r):
    """Percent of one core in ordinary use: eight notes, or music going through."""
    return share(r, "music") if r.get("music") else max(share(r, "four"), share(r, "eight"))


def grade(r):
    if r.get("wrong") or r.get("broken"): return "broken"
    if r.get("kind") == "page": ms = r.get("draw_ms", 0); return "light" if ms < 5 else "good" if ms < 12 else "heavy" if ms < 25 else "too much"
    v = load_of(r)
    late = sum(share(r, k, "late") for k in ("music", "one", "four", "eight"))
    if v >= 35 or late > 5: return "too much"
    return "light" if v < 6 else "good" if v < 15 else "heavy"


def at_once(r):
    """How many fit on three cores with a third in reserve; one plugin never spreads over two."""
    v = max(load_of(r), 0.05)
    return min(99, int(65 / v) * 3)


def remarks(r):
    n = []
    if r.get("wrong"): return [dict(hangs="hängt").get(r["wrong"], r["wrong"].replace("crashes", "stürzt ab").replace("gives no answer", "gibt keine Antwort"))]
    if r.get("kind") == "page": return ["Fehler: " + r["problem"]] if r.get("problem") else []
    v = load_of(r)
    if r.get("broken"): n.append("liefert ungültige Werte (NaN)")
    if r.get("kind") in ("synth", "effect") and r.get("peak_db", 0) < -80: n.append("kein Ton, braucht vielleicht Samples oder ein Preset")
    if r.get("peak_db", 0) > 9: n.append(f"sehr laut (+{r['peak_db']:.0f} dB)")
    if share(r, "after") > 4 and share(r, "after") > 0.6 * v: n.append("rechnet in der Stille weiter")
    if share(r, "turned") > 1.7 * v and share(r, "turned") > 10: n.append(f"manche Einstellungen kosten {share(r, 'turned'):.0f} %")
    high = max(share(r, k, "high") for k in ("music", "one", "four", "eight"))
    if high > 60 and high > 2.5 * v: n.append(f"Spitzen bis {high:.0f} %")
    if r.get("load_ms", 0) > 4000: n.append(f"lädt {r['load_ms'] / 1000:.0f} s")
    if r.get("ram_mb", 0) > 120: n.append(f"{r['ram_mb']:.0f} MB Speicher")
    if r.get("latency_ms", 0) > 3: n.append(f"{r['latency_ms']:.0f} ms Latenz")
    return n


def lessons(all):
    """What could be changed in the DAW, going by the numbers."""
    sound = [r for r in all if r.get("kind") in ("synth", "effect") and not r.get("wrong")]
    out = []
    awake = [r for r in sound if share(r, "after") > 2 and share(r, "after") > 0.5 * load_of(r)]
    if awake:
        middle = sum(share(r, "after") for r in awake) / len(awake)
        out.append(f"{len(awake)} von {len(sound)} Plugins rechnen in der Stille weiter, im Mittel {middle:.0f} % eines Kerns. Würde die DAW stille Plugins schlafen legen, wäre das frei.")
    peaks = [r for r in sound if max(share(r, k, "high") for k in ("music", "one", "four", "eight")) > 80 and load_of(r) < 35]
    if peaks: out.append(f"{len(peaks)} Plugins sind im Mittel in Ordnung, haben aber Spitzen über 80 % eines Blocks: " + ", ".join(r["name"] for r in peaks[:8]) + ". Dort hilft ein größerer Puffer.")
    pages = [r for r in all if r.get("kind") == "page" and r.get("draw_ms", 0) > 12]
    if pages: out.append("Diese Seiten zeichnen langsam: " + ", ".join(f"{r['name'][5:]} ({r['draw_ms']:.0f} ms)" for r in pages) + ".")
    master = {r["id"]: load_of(r) for r in all if r.get("kind") == "master"}
    if master.get("master:all"): out.append(f"Alle drei Master-Effekte zusammen kosten {master['master:all']:.1f} % eines Kerns" + (", das meiste davon " + max((v, k) for k, v in master.items() if k not in ("master:all", "master:off"))[1].split(":")[1].capitalize() if len(master) > 2 else "") + ".")
    slow = [r for r in sound if r.get("load_ms", 0) > 4000]
    if slow: out.append(f"{len(slow)} Plugins brauchen länger als vier Sekunden zum Laden: " + ", ".join(r["name"] for r in slow[:8]) + ".")
    if any(r.get("realtime") is False for r in all): out.append("Die Messung lief ohne Echtzeit-Rechte. Die Mittelwerte stimmen, die Spitzen sind eher zu hoch.")
    if any(r.get("throttled") for r in all): out.append("Der Pi wurde zwischendurch gedrosselt (Hitze oder zu schwaches Netzteil). Betroffene Zeilen sind markiert, bitte nach dem Abkühlen wiederholen.")
    return out


KINDS = [("master", "Master-Effekte"), ("channel", "Eingebaut, je Kanal"), ("stepfx", "StepFX"), ("synth", "Synths"), ("effect", "Effekte"), ("midi", "MIDI-Effekte"), ("page", "Seiten auf dem Display")]
STYLE = """:root{color-scheme:dark}body{margin:0;background:#110812;color:#f3e6f0;font:15px/1.5 system-ui,sans-serif}main{max-width:1080px;margin:auto;padding:32px 20px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 8px;color:#ff9ccf}p,li{color:#d9c3d6}small{color:#b496b3}table{border-collapse:collapse;width:100%}th{text-align:left;font-size:12px;color:#b496b3;font-weight:500;cursor:pointer}
td,th{padding:6px 10px 6px 0;border-bottom:1px solid #3a2440;vertical-align:top}td.n{font-variant-numeric:tabular-nums;white-space:nowrap}.bar{display:inline-block;height:8px;border-radius:4px;background:#e07fbd;vertical-align:middle;margin-right:8px;min-width:2px}
.g{display:inline-block;padding:1px 9px;border-radius:9px;font-size:12px;background:#3a2440}.light,.good{background:#7a2f63}.heavy{background:#6b4870}.too,.broken{background:#ff4f8f;color:#1a0a14}.sum{display:flex;gap:26px;flex-wrap:wrap;margin:18px 0}.sum b{display:block;font-size:26px}.wrap{overflow-x:auto}"""
SCRIPT = """document.querySelectorAll('th').forEach(h=>h.onclick=()=>{const t=h.closest('table'),i=[...h.parentNode.children].indexOf(h),d=h.d=-(h.d||1),b=t.tBodies[0];
[...b.rows].sort((x,y)=>{const k=r=>r.cells[i].dataset.v??r.cells[i].textContent;const a=k(x),c=k(y);return d*(isNaN(a)||isNaN(c)?a.localeCompare(c):c-a)}).forEach(r=>b.append(r))})"""


def report(data):
    e = html.escape
    rows = list(data["results"].values())
    sound = [r for r in rows if r.get("kind") in ("synth", "effect", "midi")]
    parts = [f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width"><title>MusicPI: Messung</title><style>{STYLE}</style></head><body><main>
<h1>Was kostet was?</h1><small>{e(data.get('model', ''))}, {data.get('block')} Samples bei {data.get('rate', 0) / 1000:g} kHz, {e(data.get('when', ''))}. Prozent eines Kerns, der Pi hat vier.</small><div class="sum">"""]
    for g in GRADES: parts.append(f"<div><b>{sum(grade(r) == g for r in sound)}</b>{NAMES[g]}</div>")
    parts.append("</div><p>Leicht: unter 6 %. Gut: unter 15 %. Schwer: unter 35 %. Darüber, oder wenn Blöcke zu spät fertig werden: zu schwer. Gemessen bei Synths mit vier und acht Noten, bei Effekten mit Musik. Ob ein Plugin gut klingt, misst das nicht.</p>")
    l = lessons(rows)
    if l: parts.append("<h2>Was sich an der DAW lohnen würde</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in l) + "</ul>")
    for kind, title in KINDS:
        those = sorted((r for r in rows if r.get("kind") == kind), key=lambda r: (grade(r) == "broken", r.get("draw_ms", 0) if kind == "page" else load_of(r)))
        if not those: continue
        parts.append(f"<h2>{title}</h2><div class=wrap><table><thead><tr>")
        heads = ["Name", "Urteil", "Zeichnen", "langsamstes"] if kind == "page" else ["Name", "Urteil", "Last", "in Stille", "teuerste Einstellung", "gleichzeitig", "Speicher"]
        parts.append("".join(f"<th>{h}</th>" for h in heads + ["Bemerkung"]) + "</tr></thead><tbody>")
        for r in those:
            g = grade(r)
            parts.append(f"<tr><td>{e(r['name'])}</td><td data-v={GRADES.index(g)}><span class='g {g}'>{NAMES[g]}</span></td>")
            if kind == "page": parts.append(f"<td class=n data-v={r.get('draw_ms', 0):.3f}>{r.get('draw_ms', 0):.1f} ms</td><td class=n data-v={r.get('draw_worst_ms', 0):.3f}>{r.get('draw_worst_ms', 0):.1f} ms</td>")
            elif r.get("wrong"): parts.append("<td></td><td></td><td></td><td></td><td></td>")
            else:
                v = load_of(r)
                dear = f"{share(r, 'turned'):.1f} %" if r.get('turned') else ''
                parts.append(f"<td class=n data-v={v:.3f}><i class=bar style='width:{min(v, 100) * .9:.0f}px'></i>{v:.1f} %</td><td class=n data-v={share(r, 'after'):.3f}>{share(r, 'after'):.1f} %</td>"
                             f"<td class=n data-v={share(r, 'turned'):.3f}>{dear}</td><td class=n data-v={at_once(r)}>{'über 90' if at_once(r) > 90 else at_once(r)}</td><td class=n data-v={r.get('ram_mb', 0):.1f}>{r.get('ram_mb', 0):.0f} MB</td>")
            parts.append(f"<td>{e(', '.join(remarks(r) + (['gedrosselt gemessen'] if r.get('throttled') else [])))}</td></tr>")
        parts.append("</tbody></table></div>")
    parts.append(f"</main><script>{SCRIPT}</script></body></html>")
    return "".join(parts)


def main(a):
    if "-h" in a or "--help" in a: print(__doc__.strip()); return 0
    data = load(RESULTS, {})
    if "--report" in a:
        if not data.get("results"): raise Stop("Nothing has been measured yet.")
        save(REPORT, report(data)); print(REPORT); return 0
    again = "--again" in a
    words = [x.lower() for x in a if not x.startswith("--")]
    now = load(STATUS, {})
    block, rate = int(now.get("buffer") or 256), float(now.get("rate") or 48000)
    print("Reading what there is ...", flush=True)
    items, _ = ask("list", block, rate, 120)
    if not items: raise Stop("This DAW cannot measure yet. First: musicpi update daw")
    chosen = [i for i in items if not words or any(w in (i["name"] + " " + i["kind"] + " " + i["id"].split(":")[0]).lower().split() or w in i["name"].lower() for w in words)]
    if not chosen: raise Stop("Nothing is called that.")
    old = data.get("results", {}) if data.get("block") == block and data.get("rate") == rate and not (again and not words) else {}
    here = {i["id"] for i in items}
    data = dict(model=model(), block=block, rate=rate, results={k: v for k, v in old.items() if k in here})
    todo = [i for i in chosen if again or words or i["id"] not in data["results"] or data["results"][i["id"]].get("throttled")]
    if not todo: print("Everything has been measured. Anew: musicpi measure --again")
    else:
        print(f"{len(todo)} to measure, about {max(1, round(len(todo) * 25 / 60))} minutes. The DAW stops meanwhile: save your project first.")
        if sys.stdin.isatty(): input("Enter begins, Ctrl+C leaves everything as it is. ")
        try:
            with Machine():
                for n, i in enumerate(todo, 1):
                    cool()
                    was = throttled() & 0xf
                    r, wrong = ask(i["id"], block, rate)
                    r = {**i, **r}
                    if wrong: r["wrong"] = wrong
                    if (throttled() & 0xf) or was: r["throttled"] = True
                    r["heat"] = round(heat())
                    data["results"][i["id"]] = r; data["when"] = time.strftime("%d.%m.%Y %H:%M")
                    save(RESULTS, json.dumps(data, indent=1, ensure_ascii=False))
                    what = wrong or (f"{r.get('draw_ms', 0):.1f} ms" if r["kind"] == "page" else f"{load_of(r):5.1f} %")
                    print(f"  {n:3}/{len(todo)}  {i['name'][:34]:34} {what:>12}  {grade(r)}", flush=True)
        except KeyboardInterrupt: print("\nStopped. The next run goes on from here.")
    save(REPORT, report(data))
    host = os.uname().nodename
    print(f"\nReport: {REPORT}\nOn your computer: scp {os.environ.get('USER', 'pi')}@{host}.local:maschinepi/measure/report.html .\nThe numbers for looking into it further: maschinepi/measure/results.json")
    return 0
