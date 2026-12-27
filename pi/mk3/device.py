"""Maschine MK3 mit der Schnittstelle von push2_python.Push2.

Die Bridge glaubt, eine Push 2 zu bedienen: Eingaben der MK3 werden zu den
MIDI-Nachrichten der Push, deren LED-Nachrichten zu MK3-LEDs.
"""
import os
import select
import threading
import time

import mido
import push2_python
from push2_python.push2_map import push2_map
from push2_python.pads import Push2Pads
from push2_python.buttons import Push2Buttons
from push2_python.encoders import Push2Encoders
from push2_python.touchstrip import Push2TouchStrip

from . import protocol as P
from . import themes

# MK3-Taste → Taste der Push 2 (Name in push2_python)
BUTTONS = {
    'SHIFT': 'Shift', 'PLAY': 'Play', 'REC': 'Record', 'RESTART': 'Fixed Length',
    'TAP': 'Metronome', 'AUTO': 'Automate', 'ERASE': 'Delete', 'DUPLICATE': 'Duplicate',
    'MIXER': 'Mix', 'PLUG-IN': 'Browse', 'BROWSE': 'Add Device', 'SAMPLING': 'Clip',
    'MACRO': 'Device', 'ARRANGER': 'Master', 'FILE': 'Add Track', 'SETTINGS': 'Setup',
    'PAGE LEFT': 'Left', 'PAGE RIGHT': 'Right', 'MUTE': 'Mute', 'SOLO': 'Solo',
    'NOTE REPEAT': 'Repeat', 'FIXED VEL': 'Accent', 'SCENE': 'Session', 'PATTERN': 'New',
    'VOLUME': 'User', 'SELECT': 'Select',
}
# Für die LEDs: Farbe der Push-Palette, bis die Bridge eigene Werte setzt
PALETTE = {0: (0, 0, 0), 1: (40, 40, 40), 3: (255, 255, 255), 4: (255, 0, 0), 9: (255, 110, 0),
           13: (255, 220, 0), 21: (0, 255, 0), 26: (0, 255, 0), 37: (0, 200, 200), 45: (0, 0, 255),
           48: (0, 80, 255), 57: (160, 50, 220), 122: (255, 255, 255), 127: (255, 0, 0)}
XY = (0, 2, 5, 7)
# Navigation: je Zeile ein Steuerkreuz der Push (links, runter, hoch, rechts)
NAV = [[(1, 0), (2, 1), (0, 1), (1, 2)], [(1, 5), (2, 6), (0, 6), (1, 7)],
       [(6, 0), (7, 1), (5, 1), (6, 2)], [(6, 5), (7, 6), (5, 6), (6, 7)]]


class Hardware:
    """Die echte MK3: Eingaben lesen, LEDs und Displays schreiben."""

    def __init__(self):
        path = P.find_hidraw()
        if not path:
            raise OSError('Maschine MK3 nicht gefunden (HID)')
        self.fd = P.open_hid(path)
        try:
            self.palette = P.read_palette(self.fd)
        except OSError:
            self.palette = P.FALLBACK_PALETTE
        self.usb = P.DisplayUSB()

    def read(self):
        if select.select([self.fd], [], [], 0.2)[0]:
            return os.read(self.fd, 64)
        return None

    def leds(self, reports):
        for report in reports:
            os.write(self.fd, report)

    def display(self, side, pixels):
        self.usb.send(P.display_packet(pixels, side))


class Display:
    """Stellt `push.display` dar. Ein eigener Thread schickt nur geänderte Bilder."""

    def __init__(self, push):
        self.push = push
        self.last = [None, None]
        self.pending = None
        self.cond = threading.Condition()
        threading.Thread(target=self._run, daemon=True).start()

    def configure_display(self):
        pass

    def display_frame(self, frame, input_format=None):
        with self.cond:
            self.pending = frame
            self.cond.notify()

    def _run(self):
        while True:
            with self.cond:
                self.cond.wait_for(lambda: self.pending is not None)
                frame, self.pending = self.pending, None
            try:
                for side in (0, 1):
                    if frame.wire[side] != self.last[side]:
                        self.push.hw.display(side, frame.wire[side])
                        self.last[side] = frame.wire[side]
            except Exception as error:
                self.push.fail(error)
                return


class MK3Push(push2_python.Push2):
    def __init__(self, hardware=None, use_user_midi_port=False, **_):
        self.hw = hardware or Hardware()
        self.push2_map = push2_map
        self.pads, self.buttons = Push2Pads(self), Push2Buttons(self)
        self.encoders, self.touchstrip = Push2Encoders(self), Push2TouchStrip(self)
        self.midi_in_port = self.midi_out_port = None
        self.on_failure = None
        self.controller = None        # setzt extras.install
        self.hook = None              # hook(name, pressed) → True, wenn erledigt
        self.led_override = lambda: {}
        self.pad_colours = lambda: {}
        self.palette = dict(PALETTE)
        self.cc, self.pad = {}, {}
        self.strip_level, self.strip_auto = 0.0, True
        self.curve = None
        self.knob_rest = [0] * 9
        self.decoder, self.trigger = P.Decoder(), P.PadTrigger()
        self.shift = False
        self.shift_pads = set()
        self.held = {}
        self.last_reports = None
        self.display = Display(self)
        self.running = True

    # ── von der Bridge erwartet ──
    def midi_is_configured(self):
        return True

    def configure_midi(self, *_, **__):
        pass

    configure_midi_in = configure_midi_out = configure_midi

    def start_io(self):
        threading.Thread(target=self._read_loop, daemon=True).start()
        threading.Thread(target=self._led_loop, daemon=True).start()

    def fail(self, error):
        if self.running:
            self.running = False
            print(f'  ✗ Maschine MK3 getrennt: {error}', flush=True)
            if self.on_failure:
                self.on_failure()

    def on_midi_message(self, message):
        for part in (self.pads, self.buttons, self.encoders, self.touchstrip):
            if part.on_midi_message(message):
                return

    # ── LEDs: Push-Nachrichten merken ──
    def send_midi_to_push(self, msg):
        if msg.type == 'control_change':
            self.cc[msg.control] = msg.value
        elif msg.type == 'note_on':
            self.pad[msg.note] = msg.velocity
        elif msg.type == 'pitchwheel':
            self.strip_level = (msg.pitch + 8192) / 16383
        elif msg.type == 'sysex' and len(msg.data) > 6:
            cmd, d = msg.data[5], msg.data[6:]
            if cmd == 0x03 and len(d) >= 7:
                self.palette[d[0]] = tuple(d[i] | (d[i + 1] << 7) for i in (1, 3, 5))
            elif cmd == 0x20 and len(d) >= 17:
                self.curve = self.curve or [0] * 128
                self.curve[d[0]:d[0] + 16] = d[1:17]
            elif cmd == 0x17:
                self.strip_auto = not (d[0] & 1)

    def rgb(self, index):
        return self.palette.get(index, (150, 150, 150))

    def nearest(self, rgb):
        """RGB → LED-Wert der MK3 (Farbe*4 + Helligkeit)."""
        top = max(rgb)
        if top < 12:
            return 0
        normal = [v * 127 / top for v in rgb]
        if min(normal) > 100:
            slot = 16
        else:
            slot = min(range(1, 16), key=lambda i: sum((self.hw.palette[i][c] - normal[c]) ** 2
                                                       for c in range(3)))
        return slot * 4 + (2 if top >= 120 else 1 if top >= 50 else 0)

    def _button_level(self, name):
        info = self.buttons.button_names_index
        cc = info.get(BUTTONS.get(name))
        if cc is None or cc not in self.cc:
            return (0, 0, 0)
        value = self.cc[cc]
        if self.buttons.button_map[cc]['Color']:
            return self.rgb(value)
        return (value * 2,) * 3

    def led_values(self):
        special = self.led_override()
        out = []
        for i, name in enumerate(P.LED_NAMES):
            if name in special:
                rgb = special[name]
            elif name.startswith('DISPLAY '):
                rgb = self.rgb(self.cc.get(101 + int(name[-1]), 0))
            elif name.startswith('GROUP '):
                rgb = self.rgb(self.cc.get(20 + ord(name[-1]) - 65, 0))
            else:
                rgb = self._button_level(name)
            if i in P.COLOUR_SLOTS:
                out.append(self.nearest(rgb))
            else:
                top = max(rgb)
                out.append(127 if top > 140 else 20 if top > 0 else 0)
        lit = round(self.strip_level * 24)
        bar = self.strip_level > 0
        out += [self.nearest(themes.current['accent']) if bar and i <= lit else 0 for i in range(25)]
        colours = self.pad_colours()
        for raw in range(16):
            index = self.pad.get(self.pad_note(P.PAD_SLOTS[raw]), 0)
            out.append(self.nearest(colours.get(index) or self.rgb(index)))
        return out

    def _led_loop(self):
        while self.running:
            try:
                reports = P.led_reports(self.led_values())
                if reports != self.last_reports:
                    self.hw.leds(reports)
                    self.last_reports = reports
            except BlockingIOError:
                pass
            except OSError as error:
                self.fail(error)
            time.sleep(0.04)

    # ── Eingaben ──
    def pad_note(self, slot):
        """Pad 0..15 (unten links beginnend) → Padnummer der Push."""
        up, col = divmod(slot, 4)
        st = getattr(self.controller, 'state', None)
        if st is not None and st.mode == 'xy':
            return 36 + XY[up] * 8 + XY[col]
        if st is not None and st.nav_active:
            row, c = NAV[3 - up][col]
            return 36 + (7 - row) * 8 + c
        return 36 + up * 8 + col

    def _read_loop(self):
        while self.running:
            try:
                data = self.hw.read()
            except BlockingIOError:
                continue
            except OSError as error:
                self.fail(error)
                return
            if data:
                self.feed(data)

    def feed(self, data):
        for event in self.decoder.decode(data):
            try:
                self.handle(event)
            except Exception as error:
                print(f'  ⚠ Eingabe {event}: {error!r}', flush=True)

    def _cc(self, number, value):
        self.on_midi_message(mido.Message('control_change', control=number, value=value))

    def press(self, push_name, pressed):
        self._cc(self.buttons.button_names_index[push_name], 127 if pressed else 0)

    def velocity(self, raw):
        level = max(1, min(127, round(raw * 127 / 2000)))
        if self.curve:
            # Kurventabelle der Push: 32 g je Schritt, volle Stärke bei 1300 g
            level = self.curve[max(1, min(127, round(5 + level / 127 * 36)))]
        return max(1, min(127, level))

    def handle(self, ev):
        kind = ev['kind']
        if kind == 'button':
            self._button(ev['name'], bool(ev['value']))
        elif kind == 'encoder':
            self._encoder(ev['index'], ev['value'])
        elif kind == 'strip':
            self._strip(ev['value'])
        elif kind.startswith('pad_'):
            hit = self.trigger.process(ev)
            if hit:
                self._pad(*hit)

    def _button(self, name, pressed):
        if name == 'SHIFT':
            self.shift = pressed
        if self.hook and self.hook(name, pressed):
            return
        if name.startswith('DISPLAY '):
            self._cc(101 + int(name[-1]), 127 if pressed else 0)
        elif name.startswith('GROUP '):
            self._cc(20 + ord(name[-1]) - 65, 127 if pressed else 0)
        elif name.startswith('KNOB '):
            self.on_midi_message(mido.Message('note_on', note=int(name[5]) - 1,
                                              velocity=127 if pressed else 0))
        elif name in BUTTONS:
            self.press(BUTTONS[name], pressed)

    def _encoder(self, index, delta):
        if index == 0:                      # großes Rad, gerastet
            if self.hook and self.hook('WHEEL', delta):
                return
            number, ticks = 15, delta       # „Swing“ = Regler unter der Maus
        else:                               # 1000 Schritte je Umdrehung, Push 2 hat etwa 210
            self.knob_rest[index] += delta * 210
            ticks = int(self.knob_rest[index] / 1000)
            self.knob_rest[index] -= ticks * 1000
            number = 70 + index
            if not ticks:
                return
        ticks = max(-63, min(63, ticks))
        self._cc(number, ticks if ticks > 0 else 128 + ticks)

    def _strip(self, value):
        note = mido.Message('note_on', note=12, velocity=127 if value else 0)
        if value:
            level = (value - 1) / 1023
            if self.strip_auto:
                self.strip_level = level
            self.on_midi_message(note)
            self.on_midi_message(mido.Message('pitchwheel', pitch=int(level * 16383) - 8192))
        else:
            mode = getattr(getattr(self.controller, 'state', None), 'touchstrip_mode', 'pitchbend')
            if mode == 'pitchbend':
                self.on_midi_message(mido.Message('pitchwheel', pitch=0))
                self.strip_level = 0.0
            self.on_midi_message(note)

    def _pad(self, kind, slot, raw):
        if kind == 'on' and self.shift:
            self.shift_pads.add(slot)
            if self.hook:
                self.hook(f'SHIFT PAD {slot + 1}', True)
            return
        if slot in self.shift_pads:
            if kind == 'off':
                self.shift_pads.discard(slot)
            return
        if kind == 'on':
            note = self.held[slot] = self.pad_note(slot)
            self.on_midi_message(mido.Message('note_on', note=note, velocity=self.velocity(raw)))
        elif kind == 'off':
            self.on_midi_message(mido.Message('note_off', note=self.held.pop(slot, self.pad_note(slot))))
        elif slot in self.held:
            pressure = min(127, round((raw / 4095) ** .55 * 127))
            self.on_midi_message(mido.Message('polytouch', note=self.held[slot], value=pressure))

