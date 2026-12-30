#!/usr/bin/env python3
"""
MK3 Hardware Emulator

Emulates the Native Instruments Maschine MK3 controller.
Connects to MusicPI app via TCP socket on port 9999.
HTTP automation API on port 9998.

Usage:
  python3 emulator.py [--port PORT] [--api-port API_PORT]
"""

import pygame
import socket
import select
import struct
import json
import sys
import os
import time
import threading
import io
import math
import argparse
import colorsys
from http.server import HTTPServer, BaseHTTPRequestHandler

try:
    import mido
    HAS_MIDO = True
except ImportError:
    HAS_MIDO = False

# ── Protocol constants ────────────────────────────────────────────────

MSG_BUTTON  = 0x01
MSG_PAD     = 0x02
MSG_KNOB    = 0x03
MSG_STEPPER = 0x04
MSG_TOUCHSTRIP = 0x05
MSG_DISPLAY     = 0x10
MSG_LED_MONO    = 0x11
MSG_LED_INDEXED = 0x12
MSG_POINTER = 0x06
MSG_POINTER_AREAS = 0x13

DISPLAY_W, DISPLAY_H = 480, 272
PAD_MIN_PRESSURE = 0x0101
PAD_MAX_PRESSURE = 0x0FFF
TOUCHSTRIP_MAX_POSITION = 0x03FF

# ── LED color mapping (matches UiTheme.h ledIndexToColour) ───────────

def led_index_to_rgb(index):
    if 4 <= index <= 67:
        offset = index - 4
        hue = (offset // 4) / 16.0
        brightness = 0.55 + (offset % 4) * 0.15
        red, green, blue = colorsys.hsv_to_rgb(hue, 0.75, brightness)
        return (int(red * 255), int(green * 255), int(blue * 255))
    return {
        76: (92, 86, 76),
        77: (170, 160, 145),
        78: (255, 244, 220),
    }.get(index, PAD_EMPTY)

# ── MK3 physical layout ──────────────────────────────────────────────

D_BUTTONS = ["d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8"]

LEFT_COL = [
    ("channelMidi", "plugin"),
    ("arranger", "mixer"),
    ("browserPlugin", "sampling"),
    ("arrowLeft", "arrowRight"),
    ("fileSave", "settings"),
    ("auto", "macroSet"),
]

MODE_ROW = ["fixedVel", "padMode", "keyboard", "chords", "step"]

ENCODER_MODE_BUTTONS = ["volume", "swing", "tempo"]
PERFORMANCE_BUTTONS = ["noteRepeatArp", "lock"]

BELOW_NAV = ["pitch", "mod", "performFxSelect", "notes"]

GROUPS = [["g1", "g2", "g3", "g4"], ["g5", "g6", "g7", "g8"]]

PAD_SIDE_COL = ["scene", "pattern", "events", "variationNavigate",
                "duplicateDouble", "select", "solo", "muteChoke"]

TRANSPORT = [
    ["restartLoop", "eraseReplace", "tapMetro", "followGrid"],
    ["play", "recCountIn", "stop", "shift"],
]

KNOB_NAMES = ["k1", "k2", "k3", "k4", "k5", "k6", "k7", "k8"]
UTILITY_KNOB_NAMES = ["micInGain", "headphoneVolume", "masterVolume"]
ALL_KNOB_NAMES = KNOB_NAMES + UTILITY_KNOB_NAMES
LIST_ONLY = 78   # colour of the NAV arrows, see EmulatorGui.knob_under
KNOB_MAX_VALUES = {
    **{name: 999 for name in KNOB_NAMES},
    "micInGain": 4095,
    "headphoneVolume": 4095,
    "masterVolume": 4095,
}
REAR_PANEL_KNOB_LAYOUT = ["headphoneVolume", "masterVolume", "micInGain"]

LABELS = {
    "channelMidi": "CHANNEL", "plugin": "PLUG-IN",
    "arranger": "ARRANGER", "mixer": "MIXER",
    "browserPlugin": "BROWSER", "sampling": "SAMPLE",
    "arrowLeft": "◀", "arrowRight": "▶",
    "fileSave": "FILE", "settings": "SETTINGS",
    "auto": "AUTO", "macroSet": "MACRO",
    "fixedVel": "FIX VEL", "padMode": "PAD MODE",
    "keyboard": "KEYS", "chords": "CHORDS", "step": "STEP",
    "volume": "VOLUME", "noteRepeatArp": "NOTE RP",
    "swing": "SWING", "lock": "LOCK", "tempo": "TEMPO",
    "pitch": "PITCH", "mod": "MOD",
    "performFxSelect": "PERFORM", "notes": "NOTES",
    "scene": "SCENE", "pattern": "PATTERN", "events": "EVENTS",
    "variationNavigate": "VAR/NAV", "duplicateDouble": "DUP",
    "select": "SELECT", "solo": "SOLO", "muteChoke": "MUTE",
    "restartLoop": "RESTART", "eraseReplace": "ERASE",
    "tapMetro": "TAP", "followGrid": "FOLLOW",
    "play": "▶ PLAY", "recCountIn": "● REC",
    "stop": "■ STOP", "shift": "SHIFT",
    "g1": "A", "g2": "B", "g3": "C", "g4": "D",
    "g5": "E", "g6": "F", "g7": "G", "g8": "H",
    "micInGain": "MIC GAIN", "headphoneVolume": "PHONES", "masterVolume": "MASTER",
    "microphoneConnected": "MIC IN", "pedalConnected": "PEDAL TIP",
    "pedalSwitch": "PEDAL RING",
}

KEY_TO_BUTTON = {
    pygame.K_SPACE: "play", pygame.K_s: "stop", pygame.K_r: "recCountIn",
    pygame.K_LSHIFT: "shift", pygame.K_RSHIFT: "shift",
    pygame.K_p: "pattern", pygame.K_m: "mixer",
    pygame.K_a: "arranger", pygame.K_b: "browserPlugin",
    pygame.K_RETURN: "navPush", pygame.K_KP_ENTER: "navPush",
    pygame.K_LEFT: "navLeft", pygame.K_RIGHT: "navRight", pygame.K_CAPSLOCK: "select",
    pygame.K_F1: "d1", pygame.K_F2: "d2", pygame.K_F3: "d3", pygame.K_F4: "d4",
    pygame.K_F5: "d5", pygame.K_F6: "d6", pygame.K_F7: "d7", pygame.K_F8: "d8",
}

KEY_TO_PAD = {
    pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3,
    pygame.K_5: 4, pygame.K_6: 5, pygame.K_7: 6, pygame.K_8: 7,
    pygame.K_q: 8, pygame.K_w: 9, pygame.K_e: 10, pygame.K_t: 11,
    pygame.K_y: 12, pygame.K_u: 13, pygame.K_i: 14, pygame.K_o: 15,
}

HARDWARE_BUTTON_NAMES = set(D_BUTTONS + MODE_ROW + PAD_SIDE_COL + BELOW_NAV)
HARDWARE_BUTTON_NAMES.update(name for pair in LEFT_COL for name in pair if name)
HARDWARE_BUTTON_NAMES.update(ENCODER_MODE_BUTTONS)
HARDWARE_BUTTON_NAMES.update(PERFORMANCE_BUTTONS)
HARDWARE_BUTTON_NAMES.update(name for row in GROUPS for name in row)
HARDWARE_BUTTON_NAMES.update(name for row in TRANSPORT for name in row)
HARDWARE_BUTTON_NAMES.update({
    "navPush", "navTouch", "navUp", "navRight", "navDown", "navLeft",
    "pedalConnected", "pedalSwitch", "microphoneConnected",
})
HARDWARE_BUTTON_NAMES.update(f"knobTouch{i}" for i in range(1, 9))

# ── Colors ────────────────────────────────────────────────────────────

BG_COLOR = (20, 22, 26)
BTN_OFF = (50, 55, 62)
BTN_PRESSED = (180, 190, 210)
PAD_EMPTY = (45, 55, 63)

# MK3 pad events and LED names (p1-p16) use the same bottom-to-top numbering:
#   p13 p14 p15 p16   (top row)
#   p9  p10 p11 p12
#   p5  p6  p7  p8
#   p1  p2  p3  p4    (bottom row)
TEXT_COLOR = (200, 200, 200)
TEXT_DIM = (130, 135, 145)
KNOB_BG = (40, 44, 50)
KNOB_FG = (120, 130, 145)
SCREEN_BORDER = (60, 65, 72)
GROUP_EMPTY = (35, 42, 50)

# ── Emulator state ───────────────────────────────────────────────────

class EmulatorState:
    def __init__(self):
        self.lock = threading.Lock()
        self.client_socket = None
        self.connected = False

        # Dual screens (0=left, 1=right)
        self.display_surfaces = [
            pygame.Surface((DISPLAY_W, DISPLAY_H)),
            pygame.Surface((DISPLAY_W, DISPLAY_H)),
        ]
        for s in self.display_surfaces:
            s.fill((0, 0, 0))
        self.display_dirty = True
        self.display_version = 0
        self.waiting_frames = {}
        self.changes = 0          # anything the window shows

        self.led_brightness = {}
        self.led_indexed = {}
        self.pointer_areas = []     # where the program takes the mouse itself: display, x, y, width, height
        self.pad_colors = [PAD_EMPTY] * 16
        self.group_colors = [GROUP_EMPTY] * 8
        self.knob_positions = {
            name: (KNOB_MAX_VALUES[name] + 1) // 2 for name in ALL_KNOB_NAMES
        }
        self.stepper_position = 0
        self.button_inputs = {name: False for name in HARDWARE_BUTTON_NAMES}
        self.pad_pressures = [0] * 16
        self.pad_pressed = [False] * 16
        self.touchstrip_positions = [0]

        self.recording = False
        self.record_dir = None
        self.record_frame_count = 0
        self.record_start_time = 0

    def reset_led_state(self):
        """Clear all LED state — called on new connection so stale state doesn't persist."""
        self.pointer_areas = []
        with self.lock:
            self.led_brightness.clear()
            self.led_indexed.clear()
            self.pad_colors = [PAD_EMPTY] * 16
            self.group_colors = [GROUP_EMPTY] * 8

    def get_button_brightness(self, name):
        with self.lock:
            return self.led_brightness.get(name, 0)

    def get_pad_color(self, index):
        with self.lock:
            return self.pad_colors[index] if 0 <= index < 16 else PAD_EMPTY

    def get_group_color(self, index):
        with self.lock:
            return self.group_colors[index] if 0 <= index < 8 else GROUP_EMPTY

    def get_indexed_color(self, name):
        with self.lock:
            return led_index_to_rgb(self.led_indexed.get(name, 0))

    def get_button_input(self, name):
        with self.lock:
            return self.button_inputs.get(name, False)

    def get_pad_pressure(self, index):
        with self.lock:
            return self.pad_pressures[index] if 0 <= index < 16 else 0

    def get_pad_pressed(self, index):
        with self.lock:
            return self.pad_pressed[index] if 0 <= index < 16 else False

    def set_led_brightness(self, name, brightness):
        with self.lock:
            self.led_brightness[name] = brightness
            self.changes += 1

    def set_led_indexed(self, name, color_index):
        with self.lock:
            self.led_indexed[name] = color_index
            self.changes += 1
            rgb = led_index_to_rgb(color_index)
            for i in range(16):
                if name == f"p{i+1}":
                    self.pad_colors[i] = rgb
            for i in range(8):
                if name == f"g{i+1}":
                    self.group_colors[i] = GROUP_EMPTY if color_index < 4 else rgb

    def apply_knob_input(self, name, requested_delta):
        """Apply a virtual movement and return the HID callback delta/value."""
        with self.lock:
            previous = self.knob_positions.get(
                name, (KNOB_MAX_VALUES[name] + 1) // 2)
            if name in KNOB_NAMES:
                pos = (previous + requested_delta) % 1000
            else:
                pos = max(0, min(KNOB_MAX_VALUES[name], previous + requested_delta))
            self.knob_positions[name] = pos
            actual_delta = pos - previous
            if name in KNOB_NAMES and actual_delta > 500:
                actual_delta -= 1000
            elif name in KNOB_NAMES and actual_delta < -500:
                actual_delta += 1000
            return actual_delta, pos

    def apply_knob_delta(self, name, delta):
        """Update a knob and return its raw hardware-report position."""
        return self.apply_knob_input(name, delta)[1]

    def apply_stepper_delta(self, direction):
        """Advance the MK3's 4-bit navigation encoder position."""
        with self.lock:
            self.stepper_position = (self.stepper_position + (1 if direction > 0 else -1)) % 16
            return self.stepper_position

    def record_input_packet(self, packet):
        """Track virtual hardware state even while the application is offline."""
        if len(packet) < 5:
            return
        msg_type, payload_length = struct.unpack(">BI", packet[:5])
        payload = packet[5:]
        if len(payload) != payload_length:
            return

        with self.lock:
            if msg_type == MSG_BUTTON and len(payload) >= 2:
                name_length = payload[0]
                if len(payload) == name_length + 2:
                    name = payload[1:1 + name_length].decode("ascii", errors="ignore")
                    if name in self.button_inputs and payload[-1] in (0, 1):
                        self.button_inputs[name] = payload[-1] != 0
            elif msg_type == MSG_PAD and len(payload) == 4:
                pad, pressed, pressure = struct.unpack(">BBH", payload)
                if (1 <= pad <= 16 and pressed in (0, 1)
                        and pressure <= PAD_MAX_PRESSURE
                        and (not pressed or pressure >= PAD_MIN_PRESSURE)):
                    self.pad_pressed[pad - 1] = bool(pressed)
                    self.pad_pressures[pad - 1] = pressure
            elif msg_type == MSG_KNOB and len(payload) >= 5:
                name_length = payload[0]
                if len(payload) == name_length + 5:
                    name = payload[1:1 + name_length].decode("ascii", errors="ignore")
                    _, absolute = struct.unpack(">hH", payload[1 + name_length:])
                    if (name in self.knob_positions
                            and absolute <= KNOB_MAX_VALUES[name]):
                        self.knob_positions[name] = absolute
            elif msg_type == MSG_STEPPER and len(payload) == 2:
                _, position = struct.unpack(">bB", payload)
                if position <= 15:
                    self.stepper_position = position
            elif msg_type == MSG_TOUCHSTRIP and len(payload) == 4:
                finger, touching, position = struct.unpack(">BBH", payload)
                if (finger == 1 and touching in (0, 1)
                        and bool(touching) == (position != 0)):
                    self.touchstrip_positions[finger - 1] = position

    def input_snapshot_packets(self):
        """Build the initial report state seen when hardware is connected."""
        with self.lock:
            pressed_buttons = sorted(
                name for name, pressed in self.button_inputs.items() if pressed)
            pad_pressures = list(self.pad_pressures)
            pad_pressed = list(self.pad_pressed)
            knob_positions = dict(self.knob_positions)
            stepper_position = self.stepper_position
            touchstrip_positions = list(self.touchstrip_positions)

        packets = [pack_button(name, True) for name in pressed_buttons]
        packets.extend(
            pack_pad(index + 1, pressure, True)
            for index, pressure in enumerate(pad_pressures) if pad_pressed[index])
        packets.extend(
            pack_knob(name, 0, knob_positions[name]) for name in ALL_KNOB_NAMES)
        packets.append(pack_stepper(1, stepper_position))
        packets.extend(
            pack_touchstrip(finger + 1, position != 0, position)
            for finger, position in enumerate(touchstrip_positions))
        return packets

    def update_display(self, screen_index, rgb565_data):
        if screen_index not in (0, 1):
            return
        with self.lock:
            self.waiting_frames[screen_index] = rgb565_data
            self.changes += 1
            if self.recording:
                self.take_frames()

    def take_frames(self):
        """Turns the newest picture of each display into a surface. Called with the lock held."""
        for screen_index, rgb565_data in list(self.waiting_frames.items()):
            del self.waiting_frames[screen_index]
            # The MK3 stream is big-endian RGB565; the surface wants it the other way round.
            data = bytearray(DISPLAY_W * DISPLAY_H * 2)
            data[0::2] = rgb565_data[1:len(data):2]
            data[1::2] = rgb565_data[0:len(data):2]
            raw = pygame.Surface((DISPLAY_W, DISPLAY_H), 0, 16, (0xF800, 0x07E0, 0x001F, 0))
            for y in range(DISPLAY_H if raw.get_pitch() != DISPLAY_W * 2 else 0):
                raw.get_buffer().write(bytes(data[y * DISPLAY_W * 2:(y + 1) * DISPLAY_W * 2]), y * raw.get_pitch())
            if raw.get_pitch() == DISPLAY_W * 2:
                raw.get_buffer().write(bytes(data))
            self.display_surfaces[screen_index].blit(raw, (0, 0))
            self.display_version += 1
            self.display_dirty = True

            if self.recording and self.record_dir:
                combined = pygame.Surface((DISPLAY_W * 2, DISPLAY_H))
                combined.blit(self.display_surfaces[0], (0, 0))
                combined.blit(self.display_surfaces[1], (DISPLAY_W, 0))
                path = os.path.join(self.record_dir, f"frame_{self.record_frame_count:06d}.png")
                pygame.image.save(combined, path)
                self.record_frame_count += 1

    def get_screenshot_png(self):
        with self.lock:
            self.take_frames()
            combined = pygame.Surface((DISPLAY_W * 2, DISPLAY_H))
            combined.blit(self.display_surfaces[0], (0, 0))
            combined.blit(self.display_surfaces[1], (DISPLAY_W, 0))
            buf = io.BytesIO()
            pygame.image.save(combined, buf, "screenshot.png")
            return buf.getvalue()

    def get_state_json(self):
        with self.lock:
            return {
                "connected": self.connected,
                "led_brightness": dict(self.led_brightness),
                "led_indexed": dict(self.led_indexed),
                "pad_colors": [list(c) for c in self.pad_colors],
                "recording": self.recording,
            }

# ── Protocol helpers ─────────────────────────────────────────────────

def pack_message(msg_type, payload):
    return struct.pack(">BI", msg_type, len(payload)) + payload

def pack_button(name, pressed):
    if name not in HARDWARE_BUTTON_NAMES:
        raise ValueError(f"unknown MK3 button: {name}")
    if not isinstance(pressed, bool):
        raise ValueError("MK3 button state must be boolean")
    nb = name.encode("ascii")
    return pack_message(MSG_BUTTON, struct.pack(">B", len(nb)) + nb + struct.pack(">B", 1 if pressed else 0))

def pack_pad(index, pressure, pressed=None):
    if not isinstance(index, int) or isinstance(index, bool) or not 1 <= index <= 16:
        raise ValueError(f"invalid MK3 pad: {index}")
    if not isinstance(pressure, int) or isinstance(pressure, bool):
        raise ValueError("MK3 pad pressure must be an integer")
    if not 0 <= pressure <= PAD_MAX_PRESSURE:
        raise ValueError("MK3 pad pressure exceeds the active report range")
    if pressed is None:
        pressed = pressure != 0
    if not isinstance(pressed, bool):
        raise ValueError("MK3 pad state must be boolean")
    if pressed and pressure < PAD_MIN_PRESSURE:
        raise ValueError("MK3 pad press is below the physical pressure gate")
    return pack_message(
        MSG_PAD, struct.pack(">BBH", index, 1 if pressed else 0, pressure))

def pack_knob(name, delta, absolute=0):
    if name not in ALL_KNOB_NAMES:
        raise ValueError(f"unknown MK3 knob: {name}")
    delta_limit = 2048 if name in KNOB_NAMES else 32768
    if (not isinstance(delta, int) or isinstance(delta, bool)
            or not isinstance(absolute, int) or isinstance(absolute, bool)
            or not -delta_limit <= delta <= min(delta_limit, 32767)
            or not 0 <= absolute <= KNOB_MAX_VALUES[name]):
        raise ValueError("MK3 knob values exceed the hardware report range")
    nb = name.encode("ascii")
    return pack_message(MSG_KNOB, struct.pack(">B", len(nb)) + nb + struct.pack(">hH", delta, absolute))

def pack_stepper(direction, position):
    if (not isinstance(direction, int) or isinstance(direction, bool)
            or not isinstance(position, int) or isinstance(position, bool)
            or direction not in (-1, 1) or not 0 <= position <= 15):
        raise ValueError("invalid MK3 stepper event")
    return pack_message(MSG_STEPPER, struct.pack(">bB", direction, position & 0x0F))

def pack_touchstrip(finger, touching, position):
    if (not isinstance(finger, int) or isinstance(finger, bool)
            or not isinstance(touching, bool)
            or not isinstance(position, int) or isinstance(position, bool)
            or finger != 1 or not 0 <= position <= TOUCHSTRIP_MAX_POSITION):
        raise ValueError("invalid MK3 touchstrip event")
    if bool(touching) != (position != 0):
        raise ValueError("touchstrip position zero is the release state")
    return pack_message(
        MSG_TOUCHSTRIP,
        struct.pack(">BBH", finger, 1 if touching else 0, position),
    )

def pack_pointer(kind, screen, x, y, amount=0.0):
    """kind: 0 down, 1 move, 2 up, 3 wheel. The mouse itself, for what can be dragged on a display."""
    word = lambda v: max(-32768, min(32767, int(round(v))))
    return pack_message(MSG_POINTER, struct.pack(">BBhhh", kind, screen, word(x), word(y), word(amount * 100)))

# ── TCP server ───────────────────────────────────────────────────────

class TcpServer:
    def __init__(self, state, port=9999):
        self.state = state
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind(("0.0.0.0", port))
        self.server_socket.listen(1)
        self.server_socket.setblocking(False)
        self.read_buf = bytearray()
        self.send_lock = threading.Lock()
        self.closed = False
        print(f"[TCP] Listening on port {port}")

    def start(self):
        """Reads in a thread of its own. The program sends whole pictures and waits
        until they are taken, so a slow window must not be what takes them."""
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while not self.closed:
            try:
                if self.state.connected: self._read()
                else: self._accept()
            except (OSError, ValueError):
                if self.closed: return
                if self.state.connected: self._disconnect()

    def _accept(self):
        if not select.select([self.server_socket], [], [], 0.2)[0]:
            return
        client, addr = self.server_socket.accept()
        client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        client.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
        client.settimeout(2.0)
        self.state.reset_led_state()
        self.read_buf = bytearray()
        # A real MK3 produces a complete input report immediately on
        # connection. Send the same state snapshot so the application
        # can baseline absolute controls without inventing a turn.
        with self.send_lock:
            client.sendall(b"".join(self.state.input_snapshot_packets()))
            with self.state.lock:
                self.state.client_socket = client
                self.state.connected = True
                self.state.changes += 1
        print(f"[TCP] App connected from {addr}")

    def _read(self):
        client = self.state.client_socket
        if client is None or not select.select([client], [], [], 0.2)[0]:
            return
        data = client.recv(1 << 20)
        if not data:
            self._disconnect()
            return
        buf = self.read_buf
        buf += data
        at = 0
        while len(buf) - at >= 5:
            msg_type, payload_len = struct.unpack_from(">BI", buf, at)
            if payload_len > 300000:
                buf.clear(); return
            if len(buf) - at < 5 + payload_len:
                break
            self._process_message(msg_type, bytes(memoryview(buf)[at + 5:at + 5 + payload_len]))
            at += 5 + payload_len
        if at:
            del buf[:at]

    def send(self, data):
        self.state.record_input_packet(data)
        if not self.state.connected:
            return
        try:
            with self.send_lock:
                self.state.client_socket.sendall(data)
        except (AttributeError, OSError):
            self._disconnect()

    def _disconnect(self):
        print("[TCP] App disconnected")
        with self.state.lock:
            if self.state.client_socket:
                try: self.state.client_socket.close()
                except OSError: pass
            self.state.client_socket = None
            self.state.connected = False
            self.state.changes += 1

    def _process_message(self, msg_type, payload):
        if msg_type == MSG_DISPLAY:
            if len(payload) < 1: return
            screen_index = payload[0]
            pixel_data = payload[1:]
            if len(pixel_data) >= DISPLAY_W * DISPLAY_H * 2:
                self.state.update_display(screen_index, pixel_data)
        elif msg_type == MSG_LED_MONO:
            if len(payload) < 2: return
            nl = payload[0]
            if len(payload) < 1 + nl + 1: return
            name = payload[1:1+nl].decode("ascii", errors="replace")
            self.state.set_led_brightness(name, payload[1+nl])
        elif msg_type == MSG_LED_INDEXED:
            if len(payload) < 2: return
            nl = payload[0]
            if len(payload) < 1 + nl + 1: return
            name = payload[1:1+nl].decode("ascii", errors="replace")
            self.state.set_led_indexed(name, payload[1+nl])
        elif msg_type == MSG_POINTER_AREAS:
            self.state.pointer_areas = [struct.unpack_from(">BHHHH", payload, i) for i in range(0, len(payload) - 8, 9)]

    def close(self):
        self.closed = True
        self._disconnect()
        self.server_socket.close()

# ── HTTP automation API ──────────────────────────────────────────────

def make_api_handler(state, tcp_server):
    class ApiHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args): pass

        def _json(self, data, status=200):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read(self):
            n = int(self.headers.get("Content-Length", 0))
            return json.loads(self.rfile.read(n)) if n else {}

        def do_GET(self):
            if self.path == "/screenshot":
                png = state.get_screenshot_png()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(png)))
                self.end_headers()
                self.wfile.write(png)
            elif self.path == "/state":
                self._json(state.get_state_json())
            elif self.path == "/health":
                self._json({"status": "ok", "connected": state.connected})
            else:
                self._json({"error": "not found"}, 404)

        def do_POST(self):
            try: data = self._read()
            except: self._json({"error": "invalid JSON"}, 400); return

            if self.path == "/button":
                name = data.get("name", "")
                pressed = data.get("pressed", True)
                if name not in HARDWARE_BUTTON_NAMES or not isinstance(pressed, bool):
                    self._json({"error": "unknown MK3 button"}, 400); return
                tcp_server.send(pack_button(name, pressed))
                self._json({"ok": True})
            elif self.path == "/pad":
                idx = data.get("index", 0)
                pressed = data.get("pressed", True)
                pressure = data.get("pressure", 4000 if pressed else 0)
                if (not isinstance(idx, int) or isinstance(idx, bool)
                        or not 1 <= idx <= 16):
                    self._json({"error": "pad index must be 1-16"}, 400); return
                if (not isinstance(pressure, int) or isinstance(pressure, bool)
                        or not 0 <= pressure <= PAD_MAX_PRESSURE):
                    self._json({"error": "pad pressure must be 0-4095"}, 400); return
                if not isinstance(pressed, bool):
                    self._json({"error": "pad pressed must be boolean"}, 400); return
                if pressed and pressure < PAD_MIN_PRESSURE:
                    self._json({"error": "pressed pad pressure must be 257-4095"}, 400); return
                tcp_server.send(pack_pad(idx, pressure, pressed))
                self._json({"ok": True})
            elif self.path == "/knob":
                name = data.get("name", "k1")
                delta = data.get("delta", 1)
                delta_limit = 2048 if name in KNOB_NAMES else 32768
                if (name not in ALL_KNOB_NAMES or not isinstance(delta, int)
                        or isinstance(delta, bool)
                        or not -delta_limit <= delta <= min(delta_limit, 32767)):
                    self._json({"error": "invalid MK3 knob event"}, 400); return
                actual_delta, absolute = state.apply_knob_input(name, delta)
                if actual_delta != 0:
                    tcp_server.send(pack_knob(name, actual_delta, absolute))
                self._json({"ok": True})
            elif self.path == "/stepper":
                direction = data.get("direction", 1)
                if not isinstance(direction, int) or isinstance(direction, bool) or direction not in (-1, 1):
                    self._json({"error": "stepper direction must be -1 or 1"}, 400); return
                position = state.apply_stepper_delta(direction)
                tcp_server.send(pack_stepper(direction, position))
                self._json({"ok": True})
            elif self.path == "/touchstrip":
                finger = data.get("finger", 1)
                touching = data.get("touching", True)
                position = data.get("position", 512 if touching else 0)
                if (not isinstance(finger, int) or isinstance(finger, bool)
                        or finger != 1 or not isinstance(touching, bool)
                        or not isinstance(position, int) or isinstance(position, bool)
                        or not 0 <= position <= TOUCHSTRIP_MAX_POSITION):
                    self._json({"error": "invalid MK3 touchstrip event"}, 400); return
                if bool(touching) != (position != 0):
                    self._json({"error": "position zero is the release state"}, 400); return
                tcp_server.send(pack_touchstrip(finger, touching, position))
                self._json({"ok": True})
            elif self.path == "/record/start":
                with state.lock:
                    if state.recording:
                        self._json({"error": "already recording"}, 400); return
                    state.record_dir = os.path.join(os.path.dirname(__file__),
                        f"recordings/rec_{int(time.time())}")
                    os.makedirs(state.record_dir, exist_ok=True)
                    state.record_frame_count = 0
                    state.record_start_time = time.time()
                    state.recording = True
                self._json({"ok": True, "directory": state.record_dir})
            elif self.path == "/record/stop":
                with state.lock:
                    if not state.recording:
                        self._json({"error": "not recording"}, 400); return
                    state.recording = False
                    result = {"ok": True, "directory": state.record_dir,
                              "frames": state.record_frame_count,
                              "duration_seconds": time.time() - state.record_start_time}
                self._json(result)
            elif self.path == "/macro":
                actions = data.get("actions", [])
                threading.Thread(target=_run_macro, args=(state, tcp_server, actions), daemon=True).start()
                self._json({"ok": True, "actions": len(actions)})
            else:
                self._json({"error": "not found"}, 404)
    return ApiHandler

def _run_macro(state, tcp, actions):
    for a in actions:
        delay = a.get("delay", 0)
        if delay > 0: time.sleep(delay / 1000.0)
        t = a.get("type", "")
        if t == "button": tcp.send(pack_button(a["name"], a.get("pressed", True)))
        elif t == "pad": tcp.send(pack_pad(a["index"], a.get("pressure", 4000)))
        elif t == "knob":
            name = a["name"]
            delta = a.get("delta", 1)
            actual_delta, absolute = state.apply_knob_input(name, delta)
            if actual_delta != 0:
                tcp.send(pack_knob(name, actual_delta, absolute))
        elif t == "stepper":
            direction = a.get("direction", 1)
            tcp.send(pack_stepper(direction, state.apply_stepper_delta(direction)))
        elif t == "touchstrip":
            touching = a.get("touching", True)
            tcp.send(pack_touchstrip(
                a.get("finger", 1), touching,
                a.get("position", 512 if touching else 0)))
        elif t == "wait": time.sleep(a.get("ms", 100) / 1000.0)

# ── MIDI input (external controllers like AKAI MPD18) ────────────

class MidiInput:
    """Reads MIDI from an external controller and translates to MK3 pad messages."""

    # Notes 36-51 → pads 1-16 (standard GM drum mapping)
    NOTE_BASE = 36
    NOTE_COUNT = 16

    def __init__(self, tcp_server, channel=0, device_name="MPD18"):
        self.tcp = tcp_server
        self.channel = channel  # mido uses 0-indexed channels
        self.port = None

        if not HAS_MIDO:
            print("[MIDI] mido not installed — pip install mido python-rtmidi")
            return

        port_name = self._find_port(device_name)
        if port_name is None:
            print(f"[MIDI] No MIDI device matching '{device_name}' found")
            names = mido.get_input_names()
            if names:
                print(f"[MIDI] Available: {names}")
            return

        self.port = mido.open_input(port_name, callback=self._on_message)
        print(f"[MIDI] Listening on '{port_name}' channel {channel + 1}")

    def _find_port(self, device_name):
        names = mido.get_input_names()
        if not names:
            return None
        if device_name:
            for n in names:
                if device_name.lower() in n.lower():
                    return n
        return None

    def _on_message(self, msg):
        if msg.type == 'note_on' and msg.channel == self.channel and msg.velocity > 0:
            pad = msg.note - self.NOTE_BASE + 1  # 1-indexed
            if 1 <= pad <= self.NOTE_COUNT:
                pressure = PAD_MIN_PRESSURE + (
                    (msg.velocity - 1)
                    * (PAD_MAX_PRESSURE - PAD_MIN_PRESSURE) // 126)
                self.tcp.send(pack_pad(pad, pressure, True))
        elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
            if msg.channel == self.channel:
                pad = msg.note - self.NOTE_BASE + 1
                if 1 <= pad <= self.NOTE_COUNT:
                    self.tcp.send(pack_pad(pad, 0, False))

    def close(self):
        if self.port:
            self.port.close()

# ── GUI ──────────────────────────────────────────────────────────────

FONT_FILE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

class Painter:
    """Draws the layout at any window size. The layout keeps its own units; shapes
    and letters are drawn at the final size, so they stay sharp."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.scale, self.ox, self.oy = 1.0, 0, 0
        self.fonts, self.texts, self.images = {}, {}, {}

    def begin(self, screen):
        self.screen = screen
        sw, sh = screen.get_size()
        scale = max(0.2, min(sw / self.w, sh / self.h))
        if scale != self.scale:
            self.fonts, self.texts, self.images = {}, {}, {}
        self.scale = scale
        self.ox, self.oy = (sw - self.w * scale) / 2, (sh - self.h * scale) / 2

    def to_layout(self, pos):
        return ((pos[0] - self.ox) / self.scale, (pos[1] - self.oy) / self.scale)

    def _rect(self, r):
        x, y = round(self.ox + r.x * self.scale), round(self.oy + r.y * self.scale)
        return pygame.Rect(x, y, round(self.ox + r.right * self.scale) - x, round(self.oy + r.bottom * self.scale) - y)

    def rect(self, color, r, width=0, radius=0):
        pygame.draw.rect(self.screen, color, self._rect(r), width and max(1, round(width * self.scale)), border_radius=round(radius * self.scale))

    def circle(self, color, center, radius, width=0):
        pygame.draw.circle(self.screen, color, (round(self.ox + center[0] * self.scale), round(self.oy + center[1] * self.scale)),
                           round(radius * self.scale), width and max(1, round(width * self.scale)))

    def image(self, key, version, surface, r):
        """The version tells whether the picture has to be scaled again."""
        to = self._rect(r)
        if self.images.get(key, (None,))[0] != version:
            self.images[key] = (version, surface.copy() if to.size == surface.get_size() else pygame.transform.smoothscale(surface.convert(24), to.size))
        self.screen.blit(self.images[key][1], to)

    def _font(self, px):
        if px not in self.fonts:
            self.fonts[px] = pygame.font.Font(FONT_FILE, px) if os.path.exists(FONT_FILE) else pygame.font.SysFont("dejavusans,sans", px, bold=True)
        return self.fonts[px]

    def text(self, text, size, color, pos, align="center", fit=None):
        """pos: middle of the text, or of its left or right edge. fit: width it must not exceed. Returns its width."""
        key = (text, size, tuple(color), fit)
        if key not in self.texts:
            if len(self.texts) > 600: self.texts.clear()
            px = max(6, round(size * self.scale))
            while fit and px > 6 and self._font(px).size(text)[0] > fit * self.scale: px -= 1
            self.texts[key] = self._font(px).render(text, True, color)
        t = self.texts[key]
        x = self.ox + pos[0] * self.scale - {"left": 0, "center": t.get_width() / 2, "right": t.get_width()}[align]
        self.screen.blit(t, (round(x), round(self.oy + pos[1] * self.scale - t.get_height() / 2)))
        return t.get_width() / self.scale

def ink(color):
    """Letters that can be read on this colour."""
    light = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
    return (16, 18, 22) if light > 105 else (232, 234, 238)

class EmulatorGui:
    def __init__(self, state, tcp_server):
        self.state = state
        self.tcp = tcp_server

        M = 8
        btn_w, btn_h, btn_gap = 84, 30, 3
        status_h = 20  # reserved top bar for connection/help hints

        # ── Upper section: left column + dual screens ──
        lcol_x = M
        lcol_w = btn_w * 2 + btn_gap  # 115

        scr_x = lcol_x + lcol_w + M  # 131
        scr_gap = 4

        # D-button strip above screens
        d_y = M + status_h
        d_total_w = DISPLAY_W * 2 + scr_gap
        d_btn_w = d_total_w // 8 - btn_gap
        d_btn_h = 18
        self.d_rects = {}
        for i, name in enumerate(D_BUTTONS):
            self.d_rects[name] = pygame.Rect(scr_x + i * (d_btn_w + btn_gap), d_y, d_btn_w, d_btn_h)

        # Screens
        scr_top = d_y + d_btn_h + 4
        self.left_scr = pygame.Rect(scr_x, scr_top, DISPLAY_W, DISPLAY_H)
        self.right_scr = pygame.Rect(scr_x + DISPLAY_W + scr_gap, scr_top, DISPLAY_W, DISPLAY_H)

        # Left column buttons (alongside screens)
        self.button_rects = {}
        ly = scr_top
        for left_name, right_name in LEFT_COL:
            self.button_rects[left_name] = pygame.Rect(lcol_x, ly, btn_w, btn_h)
            self.button_rects[right_name] = pygame.Rect(lcol_x + btn_w + btn_gap, ly, btn_w, btn_h)
            ly += btn_h + btn_gap

        # Window width
        self.win_w = scr_x + DISPLAY_W * 2 + scr_gap + M

        # ── Knobs row (below screens) ──
        knob_top = scr_top + DISPLAY_H + M
        knob_sz = 44
        knob_spacing = d_total_w / 8
        self.knob_rects = {}
        for i, name in enumerate(KNOB_NAMES):
            kx = scr_x + int(i * knob_spacing + knob_spacing / 2) - knob_sz // 2
            self.knob_rects[name] = pygame.Rect(kx, knob_top, knob_sz, knob_sz)

        # ── Lower section ──
        lower_top = knob_top + knob_sz + 18 + M

        # Right side: mode row + pad column + pad grid
        pad_sz, pad_gap = 70, 6
        pad_grid_w = 4 * pad_sz + 3 * pad_gap
        pad_grid_x = self.win_w - pad_grid_w - M

        rcol_w = 84
        rcol_x = pad_grid_x - rcol_w - M

        # Mode row above pads
        mode_total = pad_grid_w + rcol_w + M
        mode_btn_w = mode_total // len(MODE_ROW) - btn_gap
        for i, name in enumerate(MODE_ROW):
            self.button_rects[name] = pygame.Rect(
                rcol_x + i * (mode_btn_w + btn_gap), lower_top, mode_btn_w, btn_h)

        # Pad grid (13-16 top, 1-4 bottom — matches physical MK3)
        pad_top = lower_top + btn_h + M
        self.pad_rects = {}
        for row in range(4):
            for col in range(4):
                pad_num = (3 - row) * 4 + col + 1
                self.pad_rects[pad_num] = pygame.Rect(
                    pad_grid_x + col * (pad_sz + pad_gap),
                    pad_top + row * (pad_sz + pad_gap),
                    pad_sz, pad_sz)

        # Right button column alongside pads
        pad_grid_h = 4 * (pad_sz + pad_gap) - pad_gap
        rcol_btn_h = pad_grid_h // 8 - 2
        ry = pad_top
        for name in PAD_SIDE_COL:
            self.button_rects[name] = pygame.Rect(rcol_x, ry, rcol_w, rcol_btn_h)
            ry += rcol_btn_h + 2

        # ── Lower left section ──
        small_btn_w = btn_w

        # 4-D encoder, with its mode-button column and performance buttons to
        # the right, matching the MK3 Edit and Performance zones.
        nav_cx = M + 42
        nav_cy = lower_top + 39
        self.nav_radius = 33
        self.nav_center = (nav_cx, nav_cy)
        self.stepper_rect = pygame.Rect(nav_cx - 35, nav_cy - 35, 70, 70)

        encoder_mode_x = nav_cx + self.nav_radius + M
        for i, name in enumerate(ENCODER_MODE_BUTTONS):
            self.button_rects[name] = pygame.Rect(
                encoder_mode_x, lower_top + i * (btn_h + btn_gap), btn_w, btn_h)

        performance_x = encoder_mode_x + btn_w + btn_gap
        performance_h = (3 * btn_h + 2 * btn_gap - btn_gap) // 2
        for i, name in enumerate(PERFORMANCE_BUTTONS):
            self.button_rects[name] = pygame.Rect(
                performance_x, lower_top + i * (performance_h + btn_gap),
                btn_w, performance_h)

        # Below nav: PITCH MOD PERFORM NOTES
        edit_zone_bottom = lower_top + 3 * btn_h + 2 * btn_gap
        bn_y = edit_zone_bottom + M
        for i, name in enumerate(BELOW_NAV):
            self.button_rects[name] = pygame.Rect(
                M + i * (small_btn_w + btn_gap), bn_y, small_btn_w, btn_h)

        # Touchstrip (25 individually addressable indexed LEDs)
        touch_y = bn_y + btn_h + M
        touch_w = 13
        touch_gap = 1
        self.touchstrip_rects = {}
        for i in range(25):
            self.touchstrip_rects[f"ts{i + 1}"] = pygame.Rect(
                M + i * (touch_w + touch_gap), touch_y, touch_w, 12)
        self.touchstrip_bounds = pygame.Rect(
            self.touchstrip_rects["ts1"].left,
            touch_y,
            self.touchstrip_rects["ts25"].right - self.touchstrip_rects["ts1"].left,
            12)

        # Groups
        grp_y = touch_y + 12 + M
        grp_w, grp_sz, grp_gap = btn_w, 38, 3
        self.group_rects = {}
        for ri, row in enumerate(GROUPS):
            for ci, name in enumerate(row):
                gx = M + ci * (grp_w + grp_gap)
                gy = grp_y + ri * (grp_sz + grp_gap)
                self.group_rects[name] = pygame.Rect(gx, gy, grp_w, grp_sz)
                self.button_rects[name] = pygame.Rect(gx, gy, grp_w, grp_sz)

        # Transport rows
        tr_y = grp_y + 2 * (grp_sz + grp_gap) + M
        for ri, row in enumerate(TRANSPORT):
            for ci, name in enumerate(row):
                self.button_rects[name] = pygame.Rect(
                    M + ci * (btn_w + btn_gap),
                    tr_y + ri * (btn_h + btn_gap),
                    btn_w, btn_h)

        # Rear-panel analogue controls and connection sensors are shown in a
        # separate strip below the top-panel controls. Their left-to-right
        # order follows the hardware as viewed facing the rear panel.
        utility_size = 38
        utility_top = pad_top + pad_grid_h - utility_size - 20
        utility_x, utility_step = M + 4 * (btn_w + btn_gap) + 30, 78
        for i, name in enumerate(REAR_PANEL_KNOB_LAYOUT):
            self.knob_rects[name] = pygame.Rect(
                utility_x + i * utility_step, utility_top,
                utility_size, utility_size)

        sensor_x, sensor_w = utility_x - 18, 80
        self.sensor_rects = {
            name: pygame.Rect(sensor_x + i * (sensor_w + btn_gap), utility_top - 36, sensor_w, 24)
            for i, name in enumerate(("microphoneConnected", "pedalConnected", "pedalSwitch"))
        }
        # Window height
        self.win_h = max(
            pad_top + pad_grid_h + M,
            tr_y + 2 * (btn_h + btn_gap) + M
        )

        self.status_h = status_h
        self.held_button = None
        self.drag_knob = None
        self.pointer_on = None       # the display the mouse is dragging on
        self.last_click = (0, 0, 0)
        self.knob_rests = {}
        self.wheel_rest = 0
        self.held_pad = -1
        self.held_touchstrip_fingers = set()
        self.last_touchstrip_positions = {}
        # knobTouch tracking: map knob name → timestamp of last scroll event
        self.knob_touch_active = {}
        self.knob_touch_timeout = 0.2  # seconds before auto-releasing knobTouch
        self.show_help = False
        self.paint = Painter(self.win_w, self.win_h)
        self.full_rect = pygame.Rect(self.win_w - 128, 2, 120, status_h)
        self.help_rect = pygame.Rect(self.full_rect.x - 88, 2, 80, status_h)

    def _btn_color(self, name):
        if name == "sampling":
            return self.state.get_indexed_color(name)
        brightness = self.state.get_button_brightness(name)
        if self.state.get_button_input(name):
            return BTN_PRESSED
        if brightness > 0:
            # Physical brightness steps top out at firmware value 7.
            t = min(brightness, 7) / 7.0
            return tuple(int(BTN_OFF[i] + (BTN_PRESSED[i] - BTN_OFF[i]) * t) for i in range(3))
        return BTN_OFF

    def release_expired_knob_touches(self):
        """Release knobTouch buttons that haven't been scrolled recently."""
        now = time.time()
        expired = [name for name, t in self.knob_touch_active.items()
                   if now - t > self.knob_touch_timeout]
        for name in expired:
            knob_num = name[1]
            self.tcp.send(pack_button(f"knobTouch{knob_num}", False))
            del self.knob_touch_active[name]

    def _touchstrip_position(self, point):
        if not self.touchstrip_bounds.collidepoint(point):
            return None
        usable_width = max(1, self.touchstrip_bounds.width - 1)
        relative_x = point[0] - self.touchstrip_bounds.left
        return 1 + round(relative_x * (TOUCHSTRIP_MAX_POSITION - 1) / usable_width)

    def first_size(self):
        """As large as the desktop allows, with room for the title bar and a panel."""
        w, h = pygame.display.get_desktop_sizes()[0]
        scale = min(w * 0.97 / self.win_w, (h - 90) / self.win_h, 2.0)
        return max(400, int(self.win_w * scale)), max(250, int(self.win_h * scale))

    def _button(self, name, rect, color, size=13, radius=3):
        g = self.paint
        g.rect(color, rect, radius=radius)
        g.text(LABELS.get(name, name[:7]), size, ink(color), rect.center, fit=rect.width - 6)

    def draw(self, screen):
        g = self.paint
        screen.fill(BG_COLOR)
        g.begin(screen)

        # Dual screens
        with self.state.lock:
            self.state.take_frames()
            version = self.state.display_version
            g.image(0, version, self.state.display_surfaces[0], self.left_scr)
            g.image(1, version, self.state.display_surfaces[1], self.right_scr)
        g.rect(SCREEN_BORDER, self.left_scr, 1)
        g.rect(SCREEN_BORDER, self.right_scr, 1)

        # Status bar (top row, above everything)
        y = self.full_rect.centery
        c = (0, 200, 80) if self.state.connected else (230, 90, 90)
        used = g.text("CONNECTED" if self.state.connected else "WAITING...", 12, c, (8, y), "left")
        if self.state.recording:
            g.text("● REC", 12, (255, 40, 40), (20 + used, y), "left")
        for rect, label in ((self.help_rect, "F10 Help"), (self.full_rect, "F11 Full screen")):
            g.rect(BTN_OFF, rect, radius=3)
            g.text(label, 12, ink(BTN_OFF), rect.center, fit=rect.width - 6)

        # D-buttons
        for name, rect in self.d_rects.items():
            color = self._btn_color(name)
            g.rect(color, rect, radius=2)
            g.text(name.upper(), 12, ink(color), rect.center)

        # Buttons (excluding groups, drawn separately)
        for name, rect in self.button_rects.items():
            if name not in self.group_rects:
                self._button(name, rect, self._btn_color(name))

        # Knobs
        for name, rect in self.knob_rects.items():
            g.circle(KNOB_BG, rect.center, rect.width / 2)
            g.circle(KNOB_FG, rect.center, rect.width / 2, 2)
            top = KNOB_MAX_VALUES[name] + 1
            turn = self.state.knob_positions[name] / top * 2 if name in KNOB_NAMES else self.state.knob_positions[name] / top * 0.75 - 0.375
            a = turn * 2 * math.pi
            g.circle(TEXT_COLOR, (rect.centerx + math.sin(a) * rect.width * 0.33, rect.centery - math.cos(a) * rect.width * 0.33), 3)
            g.text(LABELS.get(name, name.upper()), 12, TEXT_COLOR, (rect.centerx, rect.bottom + 10))

        # Connection sensors are latched report bits, not momentary buttons.
        for name, rect in self.sensor_rects.items():
            self._button(name, rect, BTN_PRESSED if self.state.get_button_input(name) else BTN_OFF, 12, 2)

        # Groups (colored)
        for name, rect in self.group_rects.items():
            color = self.state.get_group_color(int(name[1]) - 1)
            if self.state.get_button_input(name):
                color = tuple(min(255, c + 60) for c in color)
            self._button(name, rect, color, 17, 4)
            g.rect((70, 75, 82), rect, 1, 4)

        # Touchstrip
        for name, rect in self.touchstrip_rects.items():
            g.rect(self.state.get_indexed_color(name), rect, radius=1)

        # Pads
        for pad_num, rect in self.pad_rects.items():
            color = self.state.get_pad_color(pad_num - 1)
            if self.state.get_pad_pressed(pad_num - 1):
                color = tuple(min(255, c + 60) for c in color)
            g.rect(color, rect, radius=6)
            g.rect((80, 88, 96), rect, 1, 6)
            g.text(str(pad_num), 20, ink(color), rect.center)

        # Nav encoder
        cx, cy = self.nav_center
        g.circle(KNOB_BG, self.nav_center, self.nav_radius)
        g.circle(KNOB_FG, self.nav_center, self.nav_radius, 2)
        g.circle((55, 60, 68), self.nav_center, 14)
        g.text("NAV", 11, TEXT_COLOR, self.nav_center)

        # Four indexed nav LEDs around the encoder ring
        for name, x, y, glyph in (("navUp", cx, cy - 23, "▲"), ("navRight", cx + 23, cy, "▶"),
                                  ("navDown", cx, cy + 23, "▼"), ("navLeft", cx - 23, cy, "◀")):
            color = self.state.get_indexed_color(name)
            g.text(glyph, 12, TEXT_DIM if color == PAD_EMPTY else color, (x, y))

        # Help overlay
        if self.show_help:
            self._draw_help_overlay(screen)

    def _draw_help_overlay(self, screen):
        overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 225))
        screen.blit(overlay, (0, 0))

        lines = [
            ("KEYBOARD SHORTCUTS", True),
            ("", False),
            ("Buttons", True),
            ("Space        Play", False),
            ("S            Stop", False),
            ("R            Record", False),
            ("L Shift      Shift", False),
            ("R Shift      Shift", False),
            ("Caps Lock    Select", False),
            ("P            Pattern", False),
            ("M            Mixer", False),
            ("A            Arranger", False),
            ("B            Browser", False),
            ("Enter        Nav Push", False),
            ("F1-F4        Display L (D1-D4)", False),
            ("F5-F8        Display R (D5-D8)", False),
            ("", False),
            ("Pads", True),
            ("1-4          Pads 1-4", False),
            ("5-8          Pads 5-8", False),
            ("Q W E T      Pads 9-12", False),
            ("Y U I O      Pads 13-16", False),
            ("", False),
            ("Window", True),
            ("F11          Full screen on/off", False),
            ("", False),
            ("Navigation", True),
            ("Up/Down      Walk through lists (also wheel over a list)", False),
            ("Left/Right   Encoder pushed left/right", False),
            ("Enter        Encoder pressed", False),
            ("Drag / wheel Knob, or its value on a display", False),
            ("Scroll Nav   Stepper", False),
            ("", False),
            ("Press any key to close", True),
        ]

        x, y = 60, 40
        for text, bold in lines:
            if not text:
                y += 12
                continue
            if bold and y > self.win_h - 230 and x < 200:   # second column
                x, y = self.win_w // 2, 40
            if bold:
                self.paint.text(text, 18, (255, 255, 255), (x, y), "left")
            else:
                self.paint.text(text[:13].strip(), 15, (255, 176, 196), (x, y), "left")
                self.paint.text(text[13:], 15, (225, 225, 225), (x + 110, y), "left")
            y += 25

    def open_window(self, size=None):
        self.full = False
        return pygame.display.set_mode(size or self.first_size(), pygame.RESIZABLE)

    def toggle_full_screen(self):
        if self.full:
            self.open_window(self.windowed)
        else:
            self.windowed = pygame.display.get_surface().get_size()
            pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            self.full = True

    def display_point(self, pos, screen=None):
        """(display, x, y) in pixels of the display. With a display given also outside of it."""
        for i, r in enumerate((self.left_scr, self.right_scr)):
            if screen == i or screen is None and r.collidepoint(pos):
                return i, (pos[0] - r.x) * DISPLAY_W / r.w, (pos[1] - r.y) * DISPLAY_H / r.h
        return None

    def takes_mouse(self, pos):
        """The place on a display if the program can be handled with the mouse there."""
        at = self.display_point(pos)
        if at:
            for screen, x, y, w, h in self.state.pointer_areas:
                if screen == at[0] and x <= at[1] < x + w and y <= at[2] < y + h:
                    return at
        return None

    def knob_under(self, pos):
        """The knob whose value stands at this place of a display, or None over a list.
        The arrows around NAV are lit where there is a list, dim if it has knobs below."""
        for screen, first in ((self.left_scr, 1), (self.right_scr, 5)):
            if screen.collidepoint(pos):
                y = (pos[1] - screen.y) * DISPLAY_H / screen.h
                with self.state.lock:
                    lit = self.state.led_indexed.get("navUp", 0)
                    both = lit != 0 and lit != LIST_ONLY
                if y < 24 or lit and not (both and y >= 228):
                    return None
                return f"k{first + min(3, int((pos[0] - screen.x) * 4 / screen.w))}"
        return None

    def turn_knob(self, name, amount):
        """amount in units of the encoder; what is less than one is kept for the next time."""
        rest = self.knob_rests.get(name, 0.0)
        if rest * amount < 0:
            rest = 0.0
        rest += amount
        steps = int(rest)
        self.knob_rests[name] = rest - steps
        if steps:
            delta, absolute = self.state.apply_knob_input(name, max(-400, min(400, steps)))
            if delta:
                self.tcp.send(pack_knob(name, delta, absolute))

    def step_nav(self, direction):
        self.tcp.send(pack_stepper(direction, self.state.apply_stepper_delta(direction)))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            pos = self.paint.to_layout(event.pos)
            if self.show_help:
                self.show_help = False
                return
            if event.button == 1 and self.help_rect.collidepoint(pos):
                self.show_help = True
                return
            if event.button == 1 and self.full_rect.collidepoint(pos):
                self.toggle_full_screen()
                return

            touchstrip_position = self._touchstrip_position(pos)
            if touchstrip_position is not None:
                if event.button == 1:
                    self.held_touchstrip_fingers.add(1)
                    self.last_touchstrip_positions[1] = touchstrip_position
                    self.tcp.send(pack_touchstrip(1, True, touchstrip_position))
                return

            if event.button == 1:
                for name, rect in self.sensor_rects.items():
                    if rect.collidepoint(pos):
                        active = not self.state.get_button_input(name)
                        self.tcp.send(pack_button(name, active))
                        return

                at = self.takes_mouse(pos)
                if at:
                    now = time.time()
                    twice = now - self.last_click[0] < 0.4 and abs(pos[0] - self.last_click[1]) + abs(pos[1] - self.last_click[2]) < 8
                    self.last_click = (0 if twice else now, pos[0], pos[1])
                    self.pointer_on = at[0]
                    self.tcp.send(pack_pointer(0, *at, 2 if twice else 1))
                    return
                under = self.knob_under(pos)
                for name, rect in self.knob_rects.items():
                    if rect.inflate(8, 8).collidepoint(pos) or name == under:
                        self.drag_knob, self.drag_from, self.drag_rest = name, pos, 0.0
                        if name in KNOB_NAMES:
                            self.held_button = f"knobTouch{name[1]}"
                            if name not in self.knob_touch_active:
                                self.tcp.send(pack_button(self.held_button, True))
                            self.knob_touch_active.pop(name, None)
                        return

            if event.button != 1:
                # Right click outside the touchstrip only has meaning on NAV.
                dx = pos[0] - self.nav_center[0]
                dy = pos[1] - self.nav_center[1]
                if dx*dx + dy*dy <= self.nav_radius * self.nav_radius:
                    self.held_button = "navTouch"
                    self.tcp.send(pack_button("navTouch", True))
                return

            for name, rect in self.d_rects.items():
                if rect.collidepoint(pos):
                    self.held_button = name
                    self.tcp.send(pack_button(name, True))
                    return

            # The labels on the displays work like the keys above them.
            for screen, first in ((self.left_scr, 1), (self.right_scr, 5)):
                if screen.collidepoint(pos) and pos[1] - screen.y < screen.h * 22 / 272:
                    self.held_button = f"d{first + min(3, int((pos[0] - screen.x) * 4 / screen.w))}"
                    self.tcp.send(pack_button(self.held_button, True))
                    return

            for name, rect in self.button_rects.items():
                if rect.collidepoint(pos):
                    self.held_button = name
                    self.tcp.send(pack_button(name, True))
                    return

            for pad_num, rect in self.pad_rects.items():
                if rect.collidepoint(pos):
                    self.held_pad = pad_num
                    self.tcp.send(pack_pad(pad_num, 4000))
                    return

            # The MK3 encoder is also a four-way switch. Use its centre for
            # navPush and the outer ring for the directional buttons.
            dx = pos[0] - self.nav_center[0]
            dy = pos[1] - self.nav_center[1]
            if dx*dx + dy*dy <= self.nav_radius * self.nav_radius:
                if dx*dx + dy*dy <= 14 * 14:
                    name = "navPush"
                elif abs(dx) > abs(dy):
                    name = "navRight" if dx > 0 else "navLeft"
                else:
                    name = "navDown" if dy > 0 else "navUp"
                self.held_button = name
                self.tcp.send(pack_button(name, True))
                return

        elif event.type == pygame.MOUSEBUTTONUP and event.button in (1, 3):
            if event.button == 1 and 1 in self.held_touchstrip_fingers:
                self.tcp.send(pack_touchstrip(1, False, 0))
                self.held_touchstrip_fingers.remove(1)
                self.last_touchstrip_positions.pop(1, None)
            self.drag_knob = None
            if event.button == 1 and self.pointer_on is not None:
                self.tcp.send(pack_pointer(2, *self.display_point(self.paint.to_layout(event.pos), self.pointer_on)))
                self.pointer_on = None
            if self.held_button:
                self.tcp.send(pack_button(self.held_button, False))
                self.held_button = None
            if self.held_pad > 0:
                self.tcp.send(pack_pad(self.held_pad, 0))
                self.held_pad = -1

        elif event.type == pygame.MOUSEWHEEL:
            pos = self.paint.to_layout(pygame.mouse.get_pos())
            at = self.takes_mouse(pos)
            if at:
                self.tcp.send(pack_pointer(3, *at, getattr(event, "precise_y", 0) or event.y))
                return
            under = self.knob_under(pos)
            for name, rect in self.knob_rects.items():
                if rect.collidepoint(pos) or name == under:
                    # Only the eight display encoders have capacitive touch.
                    if name in KNOB_NAMES:
                        knob_num = name[1]
                        touch_name = f"knobTouch{knob_num}"
                        if name not in self.knob_touch_active:
                            self.tcp.send(pack_button(touch_name, True))
                        self.knob_touch_active[name] = time.time()
                    self.turn_knob(name, (getattr(event, "precise_y", 0) or event.y) * (42 if name in KNOB_NAMES else 24))
                    return
            # Scroll on the nav encoder or over the displays = stepper
            dx = pos[0] - self.nav_center[0]
            dy = pos[1] - self.nav_center[1]
            if (dx*dx + dy*dy <= (self.nav_radius + 20) ** 2
                    or self.left_scr.collidepoint(pos) or self.right_scr.collidepoint(pos)):
                # A trackpad sends many small amounts, a wheel whole ones.
                amount = getattr(event, "precise_y", 0) or event.y
                if amount * self.wheel_rest < 0:
                    self.wheel_rest = 0
                self.wheel_rest += amount
                steps = int(self.wheel_rest)
                self.wheel_rest -= steps
                # Wheel-up is the counter-clockwise hardware direction, which
                # the MK3 driver reports as -1 (navigation up).
                for _ in range(min(abs(steps), 8)):
                    self.step_nav(-1 if steps > 0 else 1)
                return

        elif event.type == pygame.MOUSEMOTION and self.pointer_on is not None:
            self.tcp.send(pack_pointer(1, *self.display_point(self.paint.to_layout(event.pos), self.pointer_on)))

        elif event.type == pygame.MOUSEMOTION and self.drag_knob:
            # Up or right turns it up, wherever the mouse goes meanwhile
            pos = self.paint.to_layout(event.pos)
            way = (pos[0] - self.drag_from[0]) - (pos[1] - self.drag_from[1])
            self.drag_from = pos
            self.turn_knob(self.drag_knob, way * (1.5 if self.drag_knob in KNOB_NAMES else 4))

        elif event.type == pygame.MOUSEMOTION and self.held_touchstrip_fingers:
            pos = self.paint.to_layout(event.pos)
            position = self._touchstrip_position(pos)
            if position is not None:
                for finger in tuple(self.held_touchstrip_fingers):
                    if position != self.last_touchstrip_positions.get(finger):
                        self.last_touchstrip_positions[finger] = position
                        self.tcp.send(pack_touchstrip(finger, True, position))
                return

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F11:
                self.toggle_full_screen()
                return
            if event.key == pygame.K_F10:
                self.show_help = not self.show_help
                return
            if self.show_help:
                self.show_help = False
                return
            if event.key in KEY_TO_BUTTON:
                self.tcp.send(pack_button(KEY_TO_BUTTON[event.key], True))
                return
            if event.key in KEY_TO_PAD:
                self.tcp.send(pack_pad(KEY_TO_PAD[event.key] + 1, 4000))
                return
            if event.key == pygame.K_UP:
                self.step_nav(-1)
            elif event.key == pygame.K_DOWN:
                self.step_nav(1)
            elif event.key == pygame.K_PAGEUP or event.key == pygame.K_PAGEDOWN:
                for _ in range(7):
                    self.step_nav(-1 if event.key == pygame.K_PAGEUP else 1)

        elif event.type == pygame.KEYUP:
            if event.key in KEY_TO_BUTTON:
                self.tcp.send(pack_button(KEY_TO_BUTTON[event.key], False))
            elif event.key in KEY_TO_PAD:
                self.tcp.send(pack_pad(KEY_TO_PAD[event.key] + 1, 0))

# ── Main ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="MK3 Hardware Emulator")
    parser.add_argument("--port", type=int, default=9999)
    parser.add_argument("--api-port", type=int, default=9998)
    parser.add_argument("--headless", action="store_true",
                        help="Run without GUI (for CI/automated testing)")
    parser.add_argument("--midi-channel", type=int, default=0,
                        help="MIDI channel to listen on (0-15, default: 0)")
    parser.add_argument("--midi-device", type=str, default="MPD18",
                        help="MIDI device name substring (default: MPD18)")
    parser.add_argument("--no-midi", action="store_true",
                        help="Disable MIDI input")
    args = parser.parse_args()

    if args.headless:
        os.environ["SDL_VIDEODRIVER"] = "dummy"

    pygame.init()

    state = EmulatorState()
    tcp = TcpServer(state, port=args.port)

    midi = None
    if not args.no_midi:
        midi = MidiInput(tcp, channel=args.midi_channel, device_name=args.midi_device)

    if not args.headless:
        pygame.display.set_caption("MK3 Emulator")
        gui = EmulatorGui(state, tcp)
        gui.open_window()
    else:
        gui = None
        print(f"[headless] TCP :{args.port} | HTTP :{args.api_port} | no GUI")

    handler = make_api_handler(state, tcp)
    http = HTTPServer(("0.0.0.0", args.api_port), handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    if not args.headless:
        print(f"[HTTP] Automation API on port {args.api_port}")

    tcp.start()
    clock = pygame.time.Clock()
    running = True

    if args.headless:
        try:
            while running:
                time.sleep(0.5)
        except KeyboardInterrupt:
            running = False
    else:
        shown, last = None, 0.0
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                else:
                    gui.handle_event(event)
                    shown = None
            gui.release_expired_knob_touches()
            # Drawing is the expensive part in a VM, so only when there is something new
            now = time.time()
            if shown != state.changes or now - last > 0.5:
                shown, last = state.changes, now
                gui.draw(pygame.display.get_surface())
                pygame.display.flip()
            clock.tick(60)

    if midi:
        midi.close()
    tcp.close()
    http.shutdown()
    pygame.quit()

if __name__ == "__main__":
    main()
