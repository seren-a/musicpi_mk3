"""MK3-Protokoll: HID-Eingaben, LEDs und Display-Pakete.

Quelle der Protokolldaten und der Dekodierung: Machinista
(github.com/photogeen/machinista, app/mk3_protocol.py, GPL-3.0-or-later),
hier gekürzt und umgebaut.
"""
import ctypes as C
import ctypes.util
import fcntl
import os
import struct
from pathlib import Path

VENDOR, PRODUCT = 0x17CC, 0x1600
WIDTH, HEIGHT = 480, 272
PAD_SLOTS = (12, 13, 14, 15, 8, 9, 10, 11, 4, 5, 6, 7, 0, 1, 2, 3)

BUTTON_BITS = {
    0: 'MASTER PUSH', 2: 'MASTER UP', 3: 'MASTER RIGHT', 4: 'MASTER DOWN', 5: 'MASTER LEFT',
    6: 'SHIFT', 7: 'DISPLAY 8', **{8 + i: 'GROUP ' + c for i, c in enumerate('ABCDEFGH')},
    16: 'NOTES', 17: 'VOLUME', 18: 'SWING', 19: 'TEMPO', 20: 'NOTE REPEAT', 21: 'LOCK',
    24: 'PAD MODE', 25: 'KEYBOARD', 26: 'CHORDS', 27: 'STEP', 28: 'FIXED VEL', 29: 'SCENE',
    30: 'PATTERN', 31: 'EVENTS', 33: 'VARIATION', 34: 'DUPLICATE', 35: 'SELECT', 36: 'SOLO',
    37: 'MUTE', 38: 'PITCH', 39: 'MOD', 40: 'PERFORM', 41: 'RESTART', 42: 'ERASE', 43: 'TAP',
    44: 'FOLLOW', 45: 'PLAY', 46: 'REC', 47: 'STOP', 48: 'MACRO', 49: 'SETTINGS',
    50: 'PAGE RIGHT', 51: 'SAMPLING', 52: 'MIXER', 53: 'PLUG-IN', 56: 'CHANNEL',
    57: 'ARRANGER', 58: 'BROWSE', 59: 'PAGE LEFT', 60: 'FILE', 61: 'AUTO',
    **{64 + i: f'DISPLAY {i + 1}' for i in range(7)}, 71: 'MASTER TOUCH',
    **{72 + i: f'KNOB {8 - i} TOUCH' for i in range(8)},
}
LED_NAMES = (
    'CHANNEL', 'PLUG-IN', 'ARRANGER', 'MIXER', 'BROWSE', 'SAMPLING', 'PAGE LEFT', 'PAGE RIGHT',
    'FILE', 'SETTINGS', 'AUTO', 'MACRO', *(f'DISPLAY {i}' for i in range(1, 9)),
    'VOLUME', 'SWING', 'NOTE REPEAT', 'TEMPO', 'LOCK', 'PITCH', 'MOD', 'PERFORM', 'NOTES',
    *(f'GROUP {c}' for c in 'ABCDEFGH'), 'RESTART', 'ERASE', 'TAP', 'FOLLOW', 'PLAY', 'REC',
    'STOP', 'SHIFT', 'FIXED VEL', 'PAD MODE', 'KEYBOARD', 'CHORDS', 'STEP', 'SCENE', 'PATTERN',
    'EVENTS', 'VARIATION', 'DUPLICATE', 'SELECT', 'SOLO', 'MUTE',
    'MASTER UP', 'MASTER LEFT', 'MASTER RIGHT', 'MASTER DOWN',
)
COLOUR_SLOTS = {5, *range(29, 37), 41, 42, *range(58, 62)}

# Farbtöne der MK3-Palette, falls das Gerät seine Palette nicht liefert
# (Slot 1..16 rundherum ab Rot, Slot 17 Weiß).
FALLBACK_PALETTE = [(0, 0, 0), (127, 0, 0), (127, 20, 0), (127, 55, 0), (127, 85, 0), (127, 120, 0),
                    (75, 127, 0), (0, 127, 0), (0, 127, 60), (0, 120, 127), (0, 60, 127),
                    (0, 0, 127), (50, 0, 127), (85, 0, 127), (127, 0, 110), (127, 0, 60),
                    (127, 127, 127)]


def find_hidraw():
    for hid in sorted(Path('/sys/class/hidraw').glob('hidraw*')):
        try:
            if f'HID_ID=0003:0000{VENDOR:04X}:0000{PRODUCT:04X}' in (hid / 'device/uevent').read_text():
                return '/dev/' + hid.name
        except OSError:
            continue
    return None


def open_hid(path):
    return os.open(path, os.O_RDWR | os.O_NONBLOCK | os.O_NOCTTY)


def read_palette(fd):
    """Farbtabelle aus dem Gerät (Feature-Report 0xFE)."""
    data = bytearray([0xFE]) + bytearray(208)
    n = fcntl.ioctl(fd, (3 << 30) | (209 << 16) | (ord('H') << 8) | 7, data, True)
    if n != len(data):
        raise OSError('Palette unvollständig')
    return [tuple(data[1 + i * 12 + 6:1 + i * 12 + 9]) for i in range(17)]


def display_packet(pixels, display):
    if len(pixels) != WIDTH * HEIGHT * 2:
        raise ValueError('falsche Bildgröße')
    return (bytes((0x84, 0, display, 0x60, 0, 0, 0, 0)) + struct.pack('>HHHH', 0, 0, WIDTH, HEIGHT)
            + struct.pack('>I', WIDTH * HEIGHT // 2) + pixels + b'\x03\x00\x00\x00\x40\x00\x00\x00')


def led_reports(values):
    if len(values) != 103:
        raise ValueError('falsche LED-Anzahl')
    return bytes([0x80] + list(values[:62])), bytes([0x81] + list(values[62:]))


class Decoder:
    """HID-Reports → Ereignisse (dict mit kind, name, value)."""

    def __init__(self):
        self.buttons = 0
        self.counters = None
        self.strip = 0
        self.active = set()
        self.contacts = set()

    def decode(self, data):
        if len(data) == 42 and data[0] == 1:
            return self._controls(data)
        if len(data) == 64 and data[0] == 2:
            return self._pads(data)
        return []

    def _controls(self, data):
        current = int.from_bytes(data[1:11], 'little')
        counters = [data[11] & 15] + list(struct.unpack_from('<8H', data, 12))
        if any(v > 999 for v in counters[1:]):
            return []
        events = [dict(kind='button', name=name, value=int(bool(current & (1 << bit))))
                  for bit, name in BUTTON_BITS.items() if (current ^ self.buttons) & (1 << bit)]
        self.buttons = current
        if self.counters is not None:
            for i, (value, old) in enumerate(zip(counters, self.counters)):
                modulus = 16 if i == 0 else 1000
                delta = (value - old + modulus // 2) % modulus - modulus // 2
                if delta and abs(delta) != modulus // 2:
                    events.append(dict(kind='encoder', index=i, value=delta))
        self.counters = counters
        strip = struct.unpack_from('<H', data, 30)[0]
        if strip != self.strip:
            events.append(dict(kind='strip', value=min(1024, strip)))
            self.strip = strip
        return events

    def _pads(self, data):
        events = []
        for i in range(1, 64, 3):
            raw, kind_low, value = data[i:i + 3]
            if raw == kind_low == value == 0 and i > 1:
                break
            if raw > 15:
                continue
            kind = kind_low & 0xF0
            value = ((kind_low & 15) << 8) | value
            slot = PAD_SLOTS[raw]
            if kind == 0x00 and value:
                self.contacts.add(slot)
                events.append(dict(kind='pad_contact', slot=slot, raw=value))
            elif kind == 0x10:
                self.active.add(slot)
                events.append(dict(kind='pad_on', slot=slot, raw=value))
            elif kind in (0x20, 0x30):
                self.active.discard(slot)
                self.contacts.discard(slot)
                events.append(dict(kind='pad_off', slot=slot, raw=0))
            elif kind == 0x40 and (slot in self.active or slot in self.contacts):
                events.append(dict(kind='pad_pressure', slot=slot, raw=value))
        return events


class PadTrigger:
    """Auch leichte Schläge auslösen: Das Gerät meldet sie nur als Kontakt."""

    def __init__(self, threshold=14):
        self.threshold = threshold
        self.sounding = set()

    def process(self, ev):
        slot, raw, kind = ev['slot'], ev['raw'], ev['kind']
        if kind == 'pad_off':
            if slot in self.sounding:
                self.sounding.remove(slot)
                return ('off', slot, 0)
        elif slot in self.sounding:
            if kind == 'pad_pressure':
                return ('pressure', slot, raw)
        elif raw >= self.threshold:
            self.sounding.add(slot)
            return ('on', slot, raw)
        return None


class DisplayUSB:
    """Nur das Display-Interface (5) der MK3, Audio und MIDI bleiben beim System."""

    def __init__(self):
        self.lib = C.CDLL(ctypes.util.find_library('usb-1.0') or 'libusb-1.0.so.0')
        self.context, self.handle, self.claimed = C.c_void_p(), None, False
        sig = {'init': ([C.POINTER(C.c_void_p)], C.c_int), 'exit': ([C.c_void_p], None),
               'open_device_with_vid_pid': ([C.c_void_p, C.c_uint16, C.c_uint16], C.c_void_p),
               'close': ([C.c_void_p], None), 'claim_interface': ([C.c_void_p, C.c_int], C.c_int),
               'release_interface': ([C.c_void_p, C.c_int], C.c_int),
               'bulk_transfer': ([C.c_void_p, C.c_ubyte, C.c_void_p, C.c_int, C.POINTER(C.c_int),
                                  C.c_uint], C.c_int),
               'error_name': ([C.c_int], C.c_char_p)}
        for name, (args, result) in sig.items():
            fn = getattr(self.lib, 'libusb_' + name)
            fn.argtypes, fn.restype = args, result
        self._check(self.lib.libusb_init(C.byref(self.context)))
        try:
            self.handle = self.lib.libusb_open_device_with_vid_pid(self.context, VENDOR, PRODUCT)
            if not self.handle:
                raise OSError('Maschine MK3 nicht gefunden (USB)')
            self._check(self.lib.libusb_claim_interface(self.handle, 5))
            self.claimed = True
        except BaseException:
            self.close()
            raise

    def _check(self, value):
        if value < 0:
            raise OSError(self.lib.libusb_error_name(value).decode())

    def send(self, packet):
        done = C.c_int()
        self._check(self.lib.libusb_bulk_transfer(self.handle, 4, C.create_string_buffer(packet, len(packet)),
                                                  len(packet), C.byref(done), 300))
        if done.value != len(packet):
            raise OSError('Display-Übertragung unvollständig')

    def close(self):
        if self.handle:
            if self.claimed:
                self.lib.libusb_release_interface(self.handle, 5)
            self.lib.libusb_close(self.handle)
            self.handle = None
        if self.context:
            self.lib.libusb_exit(self.context)
            self.context = C.c_void_p()
