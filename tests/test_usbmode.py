"""musicpi usb and musicpi bluetooth on a pretend Raspberry Pi."""
import configparser, os, shutil, subprocess, sys, tempfile
T = tempfile.mkdtemp(); R, H, B = T + "/root", T + "/home", T + "/bin"; LOG = T + "/log"
for d in (R + "/boot/firmware", R + "/proc/device-tree", R + "/etc/modules-load.d", R + "/etc/modprobe.d", R + "/etc/bluetooth", H, B): os.makedirs(d)
STORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../store")
def w(p, s, x=False):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f: f.write(s)
    if x: os.chmod(p, 0o755)
def r(p):
    with open(p) as f: return f.read()
C, Z, MODEL = R + "/boot/firmware/config.txt", R + "/etc/bluetooth/main.conf", R + "/proc/device-tree/model"
CONFIG = "# mine\n[cm5]\ndtoverlay=dwc2,dr_mode=host\n\n# musicpi realtime: begin\n[all]\nkernel=kernel8_rt.img\n# musicpi realtime: end\n"
w(C, CONFIG); w(MODEL, "Raspberry Pi 4 Model B Rev 1.5\0")
for n in ("systemctl", "reboot"): w(f"{B}/{n}", f'#!/bin/sh\necho "{n} $*" >> {LOG}\n', True)
E = {**os.environ, "HOME": H, "MUSICPI_TEST": "1", "MUSICPI_YES": "1", "MUSICPI_RT_ROOT": R, "PATH": B + ":" + os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1"}
def m(*a, ok=True):
    p = subprocess.run([sys.executable, STORE + "/musicpi.py", *a], capture_output=True, text=True, env=E)
    assert (p.returncode == 0) == ok, (a, p.returncode, p.stdout, p.stderr); assert "Traceback" not in p.stderr, p.stderr
    return p.stdout

assert "only power" in m("usb"); m("usb", "power", ok=False)
w(MODEL, "QEMU"); m("usb", "device", ok=False); w(MODEL, "Raspberry Pi 4 Model B Rev 1.5\0"); assert r(C) == CONFIG
assert "5V pins" in m("usb", "device")
t = r(C); assert t.startswith(CONFIG) and t.endswith("[all]\ndtoverlay=dwc2,dr_mode=peripheral\n# musicpi usb: end\n"), t
assert r(R + "/etc/modules-load.d/musicpi-usb.conf").split()[-2:] == ["dwc2", "g_midi"] and r(LOG).strip() == "reboot"
m("usb", "device", ok=False); assert "after the next restart" in m("usb")
w(R + "/sys/class/udc/fe980000.usb/state", "configured\n"); assert "computer is connected" in m("usb")
w(R + "/sys/class/udc/fe980000.usb/state", "not attached\n"); assert "no computer" in m("usb")
m("usb", "power"); assert r(C) == CONFIG and not os.listdir(R + "/etc/modprobe.d"), r(C)

m("bluetooth", "fast", ok=False)
for before in ("[General]\nName=Pi\n\n[LE]\n# defaults\n#MinConnectionInterval=\nMaxConnectionInterval=40\nAutoconnecttimeout=5\n\n[Policy]\nAutoEnable=true\n", "[General]\nName=Pi\n"):
    w(Z, before); m("bluetooth", "fast"); once = r(Z); assert "already" in m("bluetooth", "fast") and r(Z) == once
    c = configparser.ConfigParser(comment_prefixes="#", strict=True); c.optionxform = str; c.read_string(once)
    assert (c["LE"]["MinConnectionInterval"], c["LE"]["MaxConnectionInterval"], c["General"]["Name"]) == ("6", "12", "Pi"), once
    assert "fast" in m("bluetooth")
    m("bluetooth", "normal"); assert r(Z) == before, r(Z)
assert "restart bluetooth" in r(LOG)
shutil.rmtree(T); print("alles gut")
