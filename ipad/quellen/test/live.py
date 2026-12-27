"""The real layout script against a running MusicPI: a stand-in for TouchOSC on this computer."""
import os, socket, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pythonosc.osc_message import OscMessage
from pythonosc.osc_message_builder import OscMessageBuilder
from view_harness import View

TOSC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'MusicPI_Remote.tosc')


class Live(View):
    def __init__(self, host='127.0.0.1', port=9000, reply=9001, **kw):
        super().__init__(TOSC, **kw)
        self.to, self.rx, self.log = (host, port), 0, {}
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.s.bind(('0.0.0.0', reply)); self.s.setblocking(False)

    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            while True:
                try: data = self.s.recv(8192)
                except BlockingIOError: break
                m = OscMessage(data); self.rx += len(data); self.log[m.address] = self.log.get(m.address, 0) + 1
                self.osc(m.address, *m.params)
            self.tick(16)
            for path, args in self.sent():
                b = OscMessageBuilder(path)
                for a in args: b.add_arg(a if isinstance(a, str) else float(a), 's' if isinstance(a, str) else 'f')
                self.s.sendto(b.build().dgram, self.to)
            time.sleep(0.016)
