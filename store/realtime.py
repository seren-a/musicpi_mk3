"""musicpi realtime: a kernel for the sound, tried out safely and measured.

  musicpi realtime                 what runs now, and the measurements so far
  musicpi realtime test [SECONDS]  measure (60 s; play your set meanwhile)
  musicpi realtime on              measure, install the real-time kernel, start it once
  musicpi realtime keep            it works: use it from now on
  musicpi realtime off             back to the ordinary kernel

"on" starts the new kernel for one single time. If the Pi does not come up,
unplug it and plug it in again: then the old one runs, as if nothing had been.
"""
import contextlib, glob, json, multiprocessing, os, re, resource, shutil, subprocess, sys, tempfile, time

HOME, HERE = os.path.expanduser("~"), os.path.dirname(os.path.realpath(__file__))
ROOT = os.environ.get("MUSICPI_RT_ROOT", "")          # a pretend system, for the test
PACKAGE, KERNEL, INITRAMFS = "linux-image-rpi-v8-rt", "kernel8_rt.img", "initramfs8_rt"
BEGIN, END = "# musicpi realtime: begin", "# musicpi realtime: end"
NOTES = os.path.join(HOME, "maschinepi/realtime.json")
TUNE, UNIT = "/usr/local/sbin/musicpi-rt-tune", "/etc/systemd/system/musicpi-realtime.service"
USB = 90     # above the audio callback (88) and the helpers (85)

TUNE_TEXT = f"""#!/bin/sh
# From "musicpi realtime": the interrupts of the USB sound card come before everything that calculates.
# On an ordinary kernel these threads do not exist, then this does nothing.
for t in /proc/[0-9]*; do
  read -r name 2>/dev/null < "$t/comm" || continue
  case "$name" in irq/*xhci*|irq/*dwc*|irq/*usb*) chrt -f -p {USB} "${{t#/proc/}}" && echo "$name: {USB}";; esac
done
exit 0
"""
UNIT_TEXT = f"""[Unit]
Description=MusicPI: USB interrupts before everything else
After=sound.target

[Service]
Type=oneshot
ExecStart={TUNE}
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
"""


class Stop(Exception): pass


def path(p): return ROOT + p
def read(p, other=""):
    try:
        with open(path(p), encoding="utf-8", errors="replace") as f: return f.read()
    except OSError: return other


def root(*a, **k):
    """One command as root. In the test as it is."""
    r = subprocess.run([*([] if ROOT or os.getuid() == 0 else ["sudo"]), *a], **k)
    if r.returncode: raise Stop(f"That did not work: {' '.join(a[:3])}")
    return r


def put(p, text, mode="644"):
    """Writes a file as root, whole or not at all: beside it first, onto the card, then renamed."""
    with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f: f.write(text)
    try:
        root("cp", f.name, path(p) + ".new"); root("chmod", mode, path(p) + ".new")
        root("sync", "-f", path(p) + ".new"); root("mv", "-f", path(p) + ".new", path(p)); root("sync", "-f", os.path.dirname(path(p)))
    finally: os.unlink(f.name)


def boot():
    for d in ("/boot/firmware", "/boot"):
        if os.path.exists(path(d + "/config.txt")): return d
    raise Stop("No config.txt found. This is for a Raspberry Pi with Raspberry Pi OS or the MusicPI image.")


def model(): return read("/proc/device-tree/model").strip("\0\n ")
def running(): return read("/sys/kernel/realtime").strip() == "1"
def release(): return read("/proc/sys/kernel/osrelease").strip()
def without(text): return re.sub(rf"\n*{re.escape(BEGIN)}.*?{re.escape(END)}\n?", "\n", text, flags=re.S)
def with_kernel(text):
    return without(text).rstrip("\n") + f"\n\n{BEGIN}\n[all]\nkernel={KERNEL}\n{END}\n"


def notes():
    try:
        with open(NOTES) as f: return json.load(f)
    except (OSError, ValueError): return []


# ---- measuring ----
def daw():
    """What the DAW says about its sound, if it runs and has said so just now."""
    f = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}", "musicpi-audio.json")
    try:
        with open(f) as h: d = json.load(h)
        return d if time.time() - d["time"] < 10 else None
    except (OSError, ValueError, KeyError): return None


def busy(folder, end):
    """Work as in everyday life: calculating, moving memory, a little of it onto the card."""
    a = bytearray(8 << 20)
    while time.time() < end:
        for _ in range(20): a[:4 << 20] = a[4 << 20:]
        sum(i * i for i in range(60000))
        if folder:
            with open(os.path.join(folder, "load"), "wb") as f: f.write(a[:256 << 10]); f.flush(); os.fsync(f.fileno())
            time.sleep(.25)


def measure(seconds):
    probe = [os.path.join(HERE, "bin/rtprobe"), str(seconds), "80"]
    if resource.getrlimit(resource.RLIMIT_RTPRIO)[0] < 80 and os.getuid(): probe.insert(0, "sudo")
    if probe[0] == "sudo" and subprocess.run(["sudo", "-v"]).returncode: raise Stop("Measuring needs your password.")
    before = daw(); highest = before["load"] if before else 0
    print(f"Measuring for {seconds} seconds with work in the background" + (", and what the DAW does ..." if before else ". The DAW is not running, so only the system is measured ..."), flush=True)
    with tempfile.TemporaryDirectory(dir=HOME) as folder:
        end = time.time() + seconds
        work = [multiprocessing.Process(target=busy, args=(folder if i == 0 else None, end), daemon=True) for i in range(os.cpu_count() or 1)]
        for w in work: w.start()
        try:
            p = subprocess.Popen(probe, stdout=subprocess.PIPE, text=True)
            while p.poll() is None:
                time.sleep(.5)
                if d := daw(): highest = max(highest, d["highest"])
            r = json.loads(p.stdout.read())
        except ValueError: raise Stop("The measurement did not work.")
        finally:
            for w in work: w.terminate(); w.join()
    after = daw()
    n = dict(when=time.strftime("%Y-%m-%d %H:%M"), kernel=release(), realtime=running(), seconds=seconds, max=r["max"], p9999=r["p9999"], valid=r["realtime"])
    if before and after and before["pid"] == after["pid"] and not after["silent"]:
        n.update(buffer=after["buffer"], rate=after["rate"], load=round(highest, 3), dropouts=after["dropouts"] - before["dropouts"], playing=before["playing"] and after["playing"])
    os.makedirs(os.path.dirname(NOTES), exist_ok=True)
    with open(NOTES + ".new", "w") as f: json.dump((notes() + [n])[-40:], f, indent=1)
    os.replace(NOTES + ".new", NOTES)
    return n


def row(n):
    s = f"  {n['when']}  {'real-time' if n['realtime'] else 'ordinary ':9}  latest {n['max']:5} us  (99.99 %: {n['p9999']} us)"
    if "dropouts" in n: s += f"  DAW {'playing' if n.get('playing') else 'idle'}: {n['dropouts']} dropouts, load up to {round(n['load'] * 100)} %, {n['buffer']} samples"
    return s if n.get("valid", True) else s + "  (without the right to real time, not comparable)"


def show(n):
    print(row(n))
    b = n.get("buffer") or 64; block = b / (n.get("rate") or 48000) * 1e6
    print(f"  A block of {b} samples lasts {round(block)} us. The system alone took up to {round(100 * n['max'] / block)} % of that.")


# ---- what runs ----
def threads():
    """Name and real-time priority of what makes the sound."""
    want = {"pipewire": "PipeWire", "maschinepi": "DAW"}; out = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            with open(d + "/comm") as f: name = f.read().strip()
            if name.startswith("irq/") and re.search("xhci|dwc|usb", name): out.setdefault("USB interrupts", []).append(rt(d + "/stat"))
            if name in want: out.setdefault(want[name], []).extend(rt(t + "/stat") for t in glob.glob(d + "/task/*"))
        except OSError: pass
    return {k: max(v) for k, v in out.items()}


def rt(stat):
    with open(stat) as f: return int(f.read().rsplit(")", 1)[1].split()[37])


def status():
    print(f"{model() or 'Not a Raspberry Pi'}, kernel {release()}: {'real-time' if running() else 'ordinary'}")
    with contextlib.suppress(Stop):
        d = boot(); kept = BEGIN in read(d + "/config.txt"); trying = BEGIN in read(d + "/tryboot.txt")
        print("  " + ("The real-time kernel is set for every start." if kept else "The real-time kernel runs for this once. If all is well: musicpi realtime keep" if running() else
                      "The real-time kernel is prepared: musicpi realtime on starts it once." if trying else "The ordinary kernel is set. musicpi realtime on tries the other one."))
    for k, v in sorted(threads().items(), key=lambda x: -x[1]): print(f"  {k}: " + (f"priority {v}" if v else "without real time" + (" (musicpi realtime on puts that right after a restart)" if k == "PipeWire" else "")))
    if d := daw(): print(f"  DAW: {d['buffer']} samples, load {round(d['load'] * 100)} %, {d['dropouts']} dropouts since it was started" if not d["silent"] else "  DAW: no sound card")
    if n := notes(): print("Measured:"); [print(row(x)) for x in n[-8:]]


# ---- changing it ----
def yes(question):
    if os.environ.get("MUSICPI_YES"): return True
    if not sys.stdin.isatty(): return False
    return input(question + " [Y/n] ").strip().lower() not in ("n", "no", "nein")


def restart(once):
    print("Save your project first.")
    if not yes("Restart now?"): print('Later: sudo reboot' + (' "0 tryboot"' if once else "")); return
    root("reboot", *(["0 tryboot"] if once else []))


def on(seconds=30):
    if running(): raise Stop("The real-time kernel is running already." + ("" if BEGIN in read(boot() + "/config.txt") else " To keep it: musicpi realtime keep"))
    if not re.search(r"Raspberry Pi (4|400|5|500|Compute Module [45])", model()): raise Stop("This needs a Raspberry Pi 4 or 5. In a virtual machine it would show nothing: the Mac decides there who calculates when.")
    d = boot(); config = read(d + "/config.txt")
    odd = [l for l in config.splitlines() if re.match(r"\s*(initramfs|os_prefix|ramfsfile|tryboot_a_b)\b", l)]
    if odd: raise Stop(f"config.txt has a setting that this program does not know its way around: {odd[0].strip()}. Nothing was changed.")
    if (t := read(d + "/tryboot.txt")) and BEGIN not in t: raise Stop(f"There is a {d}/tryboot.txt from something else. Nothing was changed.")
    for place, need in ((d, 60), ("/", 600)):
        if (free := shutil.disk_usage(path(place)).free >> 20) < need: raise Stop(f"Too little room on {place}: {free} MB free, {need} MB are needed. Nothing was changed.")
    if not any(not n["realtime"] for n in notes()) and yes(f"Measure the ordinary kernel first, {seconds} seconds, to have something to compare with?"): show(measure(seconds))

    print("Looking for the kernel ...")
    root("apt-get", "update", "-qq")
    r = subprocess.run(["apt-get", "-s", "install", PACKAGE], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
    if r.returncode: raise Stop(f"The package {PACKAGE} was not found. It comes from the Raspberry Pi package source. Nothing was changed.")
    if gone := re.findall(r"^Remv (\S+)", r.stdout, re.M): raise Stop(f"Installing it would remove {', '.join(gone)}. Nothing was changed.")
    if not yes(f"Install {PACKAGE}? The ordinary kernel stays."): raise Stop("Nothing was changed.")
    root("apt-get", "install", "-y", PACKAGE)
    if not os.path.exists(path(f"{d}/{KERNEL}")): raise Stop(f"{d}/{KERNEL} is missing after the installation. The Pi goes on starting as before.")
    if re.search(r"^\s*auto_initramfs\s*=\s*1", config, re.M) and not os.path.exists(path(f"{d}/{INITRAMFS}")): raise Stop(f"{d}/{INITRAMFS} is missing after the installation. The Pi goes on starting as before.")

    # PipeWire may only ask for real time as a member of its group
    user = os.environ.get("USER") or os.path.basename(HOME)
    if not ROOT and subprocess.run(["getent", "group", "pipewire"], capture_output=True).returncode == 0 and "pipewire" not in subprocess.run(["id", "-nG"], capture_output=True, text=True).stdout.split(): root("usermod", "-aG", "pipewire", user)
    put(TUNE, TUNE_TEXT, "755"); put(UNIT, UNIT_TEXT); root("systemctl", "daemon-reload"); root("systemctl", "enable", "musicpi-realtime.service")
    put(d + "/tryboot.txt", with_kernel(config))
    print("""
Ready. The next start uses the new kernel ONCE.
  All well?               musicpi realtime test, then: musicpi realtime keep
  It does not come up?    unplug it, plug it in again: the old kernel starts.""")
    restart(True)


def keep():
    if not running(): raise Stop("The real-time kernel is not running. First: musicpi realtime on")
    d = boot(); config = read(d + "/config.txt")
    if BEGIN in config: print("It is set already."); return
    if not read(d + "/config.txt.musicpi"): put(d + "/config.txt.musicpi", config)
    put(d + "/config.txt", with_kernel(config)); root("rm", "-f", path(d + "/tryboot.txt"))
    print("From now on the Pi starts with the real-time kernel. Back: musicpi realtime off")


def off():
    d = boot(); config = read(d + "/config.txt")
    if BEGIN in config: put(d + "/config.txt", without(config).rstrip("\n") + "\n")
    root("rm", "-f", path(d + "/tryboot.txt"))
    if os.path.exists(path(UNIT)): root("systemctl", "disable", "musicpi-realtime.service"); root("rm", "-f", path(UNIT), path(TUNE)); root("systemctl", "daemon-reload")
    print(f"The next start uses the ordinary kernel. The other one stays installed; to remove it: sudo apt remove {PACKAGE} 'linux-image-*-rpi-v8-rt'")
    if running(): restart(False)


def main(a):
    cmd, rest = (a[0], a[1:]) if a else ("status", [])
    if cmd == "status": status()
    elif cmd == "test":
        if rest and not rest[0].isdigit(): raise Stop("For example: musicpi realtime test 300")
        show(measure(max(5, min(int(rest[0]) if rest else 60, 86400))))
        old = [n for n in notes()[:-1] if n["realtime"] != running()]
        if old: print("The other kernel, last time:"); print(row(old[-1]))
    elif cmd in ("on", "keep", "off"): dict(on=on, keep=keep, off=off)[cmd]()
    else: print(__doc__.strip())
    return 0
