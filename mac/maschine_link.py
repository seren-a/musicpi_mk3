#!/usr/bin/env python3
"""Maschine Link: verbindet Cubase/Nuendo am Mac mit der MK3 am Raspberry Pi.

Legt vier virtuelle MIDI-Ports an und reicht deren Daten über das Netzwerk weiter.
"""
import json
import socket
import struct
import sys
import time
from pathlib import Path

import rtmidi
from coremidi_ids import pin_unique_id

TCP_PORT = 7390
FROM_CUBASE = {'NuendoBridge In': 0, 'BridgeNotes In': 3}
TO_CUBASE = {'NuendoBridge Out': 1, 'BridgeNotes': 2}
KEEPALIVE, GOODBYE = 255, 254
CONFIG = Path.home() / '.maschine-link.json'


class Link:
    def __init__(self):
        self.sock = None
        self.ports = []
        self.outs = {}
        for name, number in FROM_CUBASE.items():
            port = rtmidi.MidiIn()
            port.ignore_types(sysex=False, timing=False, active_sense=True)
            port.open_virtual_port(name)
            pin_unique_id(name, is_source=False)
            port.set_callback(lambda event, _, n=number: self.send(n, bytes(event[0])))
            self.ports.append(port)
        for name, number in TO_CUBASE.items():
            port = rtmidi.MidiOut()
            port.open_virtual_port(name)
            pin_unique_id(name, is_source=True)
            self.outs[number] = port

    def send(self, number, data=b''):
        sock = self.sock
        if sock:
            try:
                sock.sendall(struct.pack('>BH', number, len(data)) + data)
            except OSError:
                pass            # die Leseschleife merkt den Abbruch und verbindet neu

    def session(self, host):
        """Eine Verbindung bis zu ihrem Ende. True = am Pi absichtlich beendet."""
        sock = socket.create_connection((host, TCP_PORT), timeout=5)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.settimeout(1)
        self.sock = sock
        print(f'✓ Verbunden mit {host}. Dieses Fenster offen lassen.', flush=True)
        buffer, last, ping = b'', time.monotonic(), 0.0
        try:
            while True:
                now = time.monotonic()
                if now - ping > 2:
                    self.send(KEEPALIVE)
                    ping = now
                try:
                    data = sock.recv(65536)
                except socket.timeout:
                    if time.monotonic() - last > 8:
                        return False
                    continue
                if not data:
                    return False
                last = time.monotonic()
                buffer += data
                while len(buffer) >= 3:
                    number, size = struct.unpack_from('>BH', buffer)
                    if len(buffer) < 3 + size:
                        break
                    body, buffer = buffer[3:3 + size], buffer[3 + size:]
                    if number == GOODBYE:
                        return True
                    if number in self.outs and body:
                        self.outs[number].send_message(list(body))
        finally:
            self.sock = None
            sock.close()


def ask_host():
    try:
        old = json.loads(CONFIG.read_text())['host']
    except (OSError, ValueError, KeyError):
        old = ''
    if len(sys.argv) > 1:
        host = sys.argv[1]
    else:
        hint = f' [Enter = {old}]' if old else ''
        host = input(f'Adresse des Pi (steht auf dem MK3-Display){hint}: ').strip() or old
    if host:
        CONFIG.write_text(json.dumps({'host': host}))
    return host


def main():
    host = ask_host()
    if not host:
        sys.exit('Keine Adresse angegeben.')
    link = Link()
    print('✓ MIDI-Ports angelegt. Cubase oder Nuendo kann jetzt gestartet werden.', flush=True)
    waiting = False
    while True:
        try:
            if link.session(host):
                print('Der Pi hat den Cubase-Modus verlassen. Ich warte, bis er zurück ist.', flush=True)
            else:
                print('Verbindung unterbrochen, neuer Versuch läuft.', flush=True)
            waiting = False
        except OSError:
            if not waiting:
                print(f'Warte auf den Pi ({host}). Ist dort der Modus „Cubase“ gewählt?', flush=True)
                waiting = True
        time.sleep(2)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nBeendet.')
