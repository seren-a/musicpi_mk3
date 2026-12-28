"""musicpi realtime on a pretend Raspberry Pi: files in a folder, apt, systemctl and reboot only write down what they were asked."""
import json, os, shutil, subprocess, sys, tempfile, time
T = tempfile.mkdtemp(); R, H, B, X = T + "/root", T + "/home", T + "/bin", T + "/run"; LOG = T + "/log"
for d in (R + "/boot/firmware", R + "/proc/device-tree", R + "/proc/sys/kernel", R + "/sys/kernel", R + "/usr/local/sbin", R + "/etc/systemd/system", H, B, X): os.makedirs(d)
STORE = shutil.copytree(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../store"), T + "/store")
def w(p, s, x=False):
    with open(p, "w") as f: f.write(s)
    if x: os.chmod(p, 0o755)
def r(p):
    with open(p) as f: return f.read()
C, Y = R + "/boot/firmware/config.txt", R + "/boot/firmware/tryboot.txt"
CONFIG = "# mine\ndtparam=audio=on\nauto_initramfs=1\n[pi4]\narm_boost=1"
w(C, CONFIG); w(R + "/proc/device-tree/model", "Raspberry Pi 4 Model B Rev 1.5\0"); w(R + "/proc/sys/kernel/osrelease", "6.12.47+rpt-rpi-v8\n")
for n in ("systemctl", "reboot"): w(f"{B}/{n}", f'#!/bin/sh\necho "{n} $*" >> {LOG}\n', True)
APT = f'#!/bin/sh\necho "apt-get $*" >> {LOG}\n[ -e {T}/noapt ] && case "$*" in *-s*) exit 100;; esac\n[ -e {T}/remv ] && echo "Remv maschinepi [1]"\ncase "$*" in *-s*) exit 0;; "install -y "*) [ -e {T}/broken ] || touch {R}/boot/firmware/initramfs8_rt; touch {R}/boot/firmware/kernel8_rt.img;; esac\n'
w(B + "/apt-get", APT, True)
# the measuring program: answers at once
w(STORE + "/bin/rtprobe", '#!/bin/sh\nsleep 1\necho \'{"realtime": true, "locked": true, "samples": 9, "average": 9.0, "p9999": 80, "max": 210, "cores": [210]}\'\n', True)
E = {**os.environ, "HOME": H, "MUSICPI_TEST": "1", "MUSICPI_YES": "1", "MUSICPI_RT_ROOT": R, "XDG_RUNTIME_DIR": X, "PATH": B + ":" + os.environ["PATH"]}
def m(*a, ok=True):
    p = subprocess.run([sys.executable, STORE + "/musicpi.py", "realtime", *a], capture_output=True, text=True, env=E)
    assert (p.returncode == 0) == ok, (a, p.returncode, p.stdout, p.stderr); assert "Traceback" not in p.stderr, p.stderr
    return p.stdout
def untouched(): assert r(C) == CONFIG and not os.path.exists(Y)

assert "ordinary" in m() and "keep" in m("help")
m("keep", ok=False); m("nonsense?"); untouched()
# what must stop it before anything is changed
for name, undo in (("noapt", None), ("remv", None)):
    w(f"{T}/{name}", ""); m("on", ok=False); os.unlink(f"{T}/{name}"); untouched()
w(Y, "other"); assert "something else" in m("on", ok=False); os.unlink(Y)
w(C, CONFIG + "\nos_prefix=a/\n"); m("on", ok=False); w(C, CONFIG)
w(R + "/proc/device-tree/model", "QEMU"); m("on", ok=False); w(R + "/proc/device-tree/model", "Raspberry Pi 4 Model B Rev 1.5\0")
w(T + "/broken", ""); assert "initramfs8_rt is missing" in m("on", ok=False); os.unlink(T + "/broken"); os.unlink(R + "/boot/firmware/kernel8_rt.img"); untouched()
assert "reboot" not in r(LOG)
# once
o = m("on"); assert "ONCE" in o and r(C) == CONFIG
t = r(Y); assert t.startswith(CONFIG) and t.rstrip().endswith("[all]\nkernel=kernel8_rt.img\n# musicpi realtime: end"), t
assert r(LOG).strip().endswith("reboot 0 tryboot") and "enable musicpi-realtime" in r(LOG)
assert os.access(R + "/usr/local/sbin/musicpi-rt-tune", os.X_OK) and subprocess.run(["sh", "-n", R + "/usr/local/sbin/musicpi-rt-tune"]).returncode == 0
n = json.load(open(H + "/maschinepi/realtime.json")); assert len(n) == 1 and n[0]["max"] == 210 and not n[0]["realtime"], n
# it came up: measure beside a DAW that plays, keep, and once more changes nothing
w(R + "/sys/kernel/realtime", "1\n"); assert "keep" in m()
def says(d): w(X + "/musicpi-audio.json", json.dumps(dict(pid=1, time=time.time(), rate=48000, buffer=64, load=.4, highest=.55, dropouts=d, playing=True, silent=False)))
says(2); o = m("test", "5"); assert "0 dropouts, load up to 55 %" in o and "1333 us" in o and "other kernel" in o, o
m("on", ok=False); m("keep"); k = r(C); assert k == t and not os.path.exists(Y) and r(C + ".musicpi") == CONFIG; m("keep"); assert r(C) == k
# and back
m("off"); assert r(C) == CONFIG + "\n" and not os.path.exists(R + "/etc/systemd/system/musicpi-realtime.service"); m("off"); assert r(C) == CONFIG + "\n"
assert not [f for f in os.listdir(R + "/boot/firmware") if f.endswith(".new")]
shutil.rmtree(T); print("alles gut")
