"""MIDI über das Netzwerk statt über lokale MIDI-Ports.

Ersetzt am Pi das Modul `rtmidi`: Die Bridge öffnet ihre vier virtuellen Ports
wie gewohnt, die Daten laufen aber über eine TCP-Verbindung zum Programm am Mac
(mac/maschine_link.py), das dort die echten MIDI-Ports anlegt.

Paket: 1 Byte Port, 2 Byte Länge (big endian), Daten.
"""
import ipaddress
import socket
import struct
import threading
import time

TCP_PORT = 7390
PORTS = {'NuendoBridge In': 0, 'NuendoBridge Out': 1, 'BridgeNotes': 2, 'BridgeNotes In': 3}
KEEPALIVE, GOODBYE = 255, 254


def pack(port, data=b''):
    return struct.pack('>BH', port, len(data)) + bytes(data)


def read_packets(sock):
    """Generator über empfangene Pakete, endet beim Verbindungsende."""
    buffer = b''
    while True:
        data = sock.recv(65536)
        if not data:
            return
        buffer += data
        while len(buffer) >= 3:
            port, size = struct.unpack_from('>BH', buffer)
            if len(buffer) < 3 + size:
                break
            yield port, buffer[3:3 + size]
            buffer = buffer[3 + size:]


class Hub:
    def __init__(self):
        self.callbacks = {}
        self.client = None
        self.lock = threading.Lock()
        self.connected = False

    def start(self, port=TCP_PORT, host='0.0.0.0'):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind((host, port))
        self.server.listen(1)
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()
        threading.Thread(target=self._keepalive, daemon=True).start()

    def _accept(self):
        while True:
            try:
                sock, addr = self.server.accept()
            except OSError:
                return
            if not ipaddress.ip_address(addr[0]).is_private:
                sock.close()   # nur Geräte im eigenen Netz
                continue
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.settimeout(8)
            with self.lock:
                old, self.client = self.client, sock
            if old:
                old.close()    # neuer Mac-Start ersetzt eine hängende Verbindung
            self.connected = True
            print(f'  ✓ Mac verbunden: {addr[0]}', flush=True)
            threading.Thread(target=self._read, args=(sock,), daemon=True).start()

    def _read(self, sock):
        try:
            for port, data in read_packets(sock):
                callback = self.callbacks.get(port)
                if callback and data:
                    try:
                        callback((list(data), 0.0), None)
                    except Exception as error:
                        print(f'  ⚠ MIDI-Verarbeitung: {error!r}', flush=True)
        except OSError:
            pass
        with self.lock:
            if self.client is sock:
                self.client = None
                self.connected = False
                print('  – Mac getrennt', flush=True)
        sock.close()

    def _keepalive(self):
        while True:
            time.sleep(2)
            self.send(KEEPALIVE)

    def send(self, port, data=b''):
        with self.lock:
            if self.client is None:
                return
            try:
                self.client.sendall(pack(port, data))
            except OSError:
                try:
                    self.client.close()
                finally:
                    self.client, self.connected = None, False

    def goodbye(self):
        self.send(GOODBYE)


hub = Hub()


class _Port:
    def __init__(self, *_, **__):
        self.id = None

    def open_virtual_port(self, name):
        self.id = PORTS[name]

    def get_ports(self):
        return []

    def close_port(self):
        self.id = None

    delete = close_port


class MidiIn(_Port):
    def ignore_types(self, *_, **__):
        pass

    def set_callback(self, callback, data=None):
        hub.callbacks[self.id] = callback


class MidiOut(_Port):
    def send_message(self, message):
        if self.id is not None:
            hub.send(self.id, bytes(message))
