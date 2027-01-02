"""musicpi usb: what the USB-C socket of the Pi is, and how fast Bluetooth answers.

  musicpi usb                    how it is now
  musicpi usb device             USB-C: the Pi is a MIDI instrument for a Mac, PC or iPad
  musicpi usb power              USB-C only for power again
  musicpi bluetooth fast         ask Bluetooth instruments every 7.5 to 15 ms, good for MIDI
  musicpi bluetooth normal       as it was

The big USB sockets are not touched by this: keyboards, the Maschine, the
Octatrack and sound cards stay there and work at the same time.
"""
import contextlib, os, re, subprocess
import realtime
from realtime import Stop, boot, model, path, put, read, root, yes

BEGIN, END = "# musicpi usb: begin", "# musicpi usb: end"
LOAD, OPTIONS = "/etc/modules-load.d/musicpi-usb.conf", "/etc/modprobe.d/musicpi-usb.conf"
BLUEZ = "/etc/bluetooth/main.conf"
FAST = dict(MinConnectionInterval=6, MaxConnectionInterval=12, ConnectionLatency=0)     # in steps of 1.25 ms


def without(text): return re.sub(rf"\n*{re.escape(BEGIN)}.*?{re.escape(END)}\n?", "\n", text, flags=re.S)
def with_device(text): return without(text).rstrip("\n") + f"\n\n{BEGIN}\n[all]\ndtoverlay=dwc2,dr_mode=peripheral\n{END}\n"


def connected():
    """Is there a computer on the USB-C socket? None: it is not a device."""
    d = path("/sys/class/udc")
    for u in sorted(os.listdir(d)) if os.path.isdir(d) else []: return read(f"/sys/class/udc/{u}/state").strip() == "configured"
    return None


def fast(text):
    """main.conf with our values in [LE]. What was there stays as a comment. Notes need lines of their own in this kind of file."""
    lines, out, section = slow(text).splitlines(), [], ""
    ours = ["# musicpi: begin", *(f"{k}={v}" for k, v in FAST.items()), "# musicpi: end"]
    for l in lines:
        new = re.match(r"\s*\[(\w+)\]", l)
        if new: section = new[1]
        if section == "LE" and (m := re.match(r"\s*(\w+)\s*=", l)) and m[1] in FAST: l = f"#musicpi# {l}"
        out.append(l)
        if new and section == "LE": out += ours
    if "# musicpi: begin" not in out: out += ["", "# musicpi: section", "[LE]", *ours]
    return "\n".join(out) + "\n"


def slow(text):
    text = re.sub(r"\n*# musicpi: section\n.*?# musicpi: end\n?", "\n", text, flags=re.S)
    text = re.sub(r"# musicpi: begin\n.*?# musicpi: end\n?", "", text, flags=re.S)
    return "\n".join(re.sub(r"^#musicpi# ", "", l) for l in text.splitlines()) + "\n"


def status():
    there = connected()
    with contextlib.suppress(Stop):
        on = BEGIN in read(boot() + "/config.txt")
        print("USB-C: " + ("a MIDI instrument, " + ("a computer is connected." if there else "no computer on it at the moment." if there is False else "after the next restart.") if on else
                           "after the next restart only power again." if there is not None else "only power. To make it a MIDI instrument: musicpi usb device"))
    print("Bluetooth: " + ("fast, 7.5 to 15 ms between two questions." if "# musicpi: end" in read(BLUEZ) else "normal. For MIDI clock better: musicpi bluetooth fast"))


def restart():
    print("Save your project first.")
    if yes("Restart now?"): root("reboot")
    else: print("Later: sudo reboot")


def device():
    if not re.search(r"Raspberry Pi (4|400|5|500|Zero 2|Compute Module [45])", model()): raise Stop("This needs a Raspberry Pi 4 or 5: only their USB-C socket can be an instrument.")
    d = boot(); config = read(d + "/config.txt")
    if BEGIN in config: raise Stop("It is set already. musicpi usb shows how it is.")
    for m in ("dwc2", "g_midi"):
        if not realtime.ROOT and subprocess.run(["/sbin/modinfo", m], capture_output=True).returncode: raise Stop(f"This kernel has no {m}. Nothing was changed.")
    print("""The USB-C socket becomes a MIDI instrument called MusicPI.
It stays the socket for power as well: then the Mac has to feed the Pi, the
Maschine and everything else on it. That is often too little. Better: power over
the 5V pins (HAT, UPS) or a splitter for data and power between the two.""")
    if not yes("Go on?"): raise Stop("Nothing was changed.")
    if not read(d + "/config.txt.musicpi"): put(d + "/config.txt.musicpi", config)
    put(OPTIONS, "options g_midi iProduct=MusicPI iManufacturer=MusicPI id=MusicPI\n")
    put(LOAD, "# From musicpi usb device\ndwc2\ng_midi\n")
    put(d + "/config.txt", with_device(config))
    print("Ready. After the restart it is in the DAW as well: SETTINGS, D3 Sync, \"Computer on USB-C\".")
    restart()


def power():
    d = boot(); config = read(d + "/config.txt")
    if BEGIN not in config: raise Stop("USB-C is only for power already.")
    put(d + "/config.txt", without(config).rstrip("\n") + "\n"); root("rm", "-f", path(LOAD), path(OPTIONS))
    print("After the restart USB-C is only for power.")
    restart()


def bluetooth(a):
    text = read(BLUEZ)
    if not a: status(); return
    if a[0] not in ("fast", "normal"): print(__doc__.strip()); return
    if not text: raise Stop(f"{BLUEZ} is missing. Is Bluetooth installed? sudo apt install bluez")
    new = fast(text) if a[0] == "fast" else slow(text)
    if new.rstrip("\n") == text.rstrip("\n"): print("It is like that already."); return
    put(BLUEZ, new); root("systemctl", "restart", "bluetooth")
    print("Done. Instruments that are connected come back by themselves within a few seconds." if a[0] == "fast" else "Done, as it was before.")


def main(cmd, a):
    if cmd == "bluetooth": bluetooth(a)
    elif not a: status()
    elif a[0] in ("device", "power"): dict(device=device, power=power)[a[0]]()
    else: print(__doc__.strip())
    return 0
