#!/usr/bin/env python3
"""Maschine MK3 als Controller für Cubase und Nuendo, auf dem Raspberry Pi.

Grundlage: Push 2 / Nuendo Bridge 1.0.8 von Matthieu Bourque (GPL-3.0),
github.com/mbourque-mix/Push2Nuendo-Bridge, Ordner `bridge` (unverändert).
"""
import os
import signal
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'bridge')]

from mk3 import netmidi                      # noqa: E402
sys.modules['rtmidi'] = netmidi              # MIDI übers Netz statt lokaler Ports

EXIT_MENU = 42                               # cubase.service öffnet dann das Startmenü


def build(hardware=None):
    """Alles verdrahten, ohne etwas zu starten (auch für die Tests)."""
    import push2_python
    import renderer
    import pad_grid
    import push2_controller
    from nuendo_link import NuendoLink
    from state import AppState
    from mk3 import device, extras, screen, themes

    themes.load()
    screen.install(renderer)
    push = device.MK3Push(hardware)
    push2_python.Push2 = lambda **_: push
    state = AppState()
    link = NuendoLink(state)
    ctrl = push2_controller.Push2Controller(state, link)
    done = threading.Event()
    result = {'code': 0}

    def finish(code):
        result['code'] = code
        done.set()
    push.on_failure = lambda: finish(1)
    extra = extras.Extras(push, ctrl, (push2_controller, renderer, pad_grid), lambda: finish(EXIT_MENU))
    original = ctrl._handle_encoder

    def encoder(name, ticks):
        if extra.page and name in push2_controller.TRACK_ENCODERS:
            if extra.page == 'scale':
                extra.knob(push2_controller.TRACK_ENCODERS.index(name), ticks)
        else:
            original(name, ticks)
    ctrl._handle_encoder = encoder
    return dict(push=push, state=state, link=link, ctrl=ctrl, extra=extra, done=done, result=result)


def main():
    app = None
    while app is None:
        try:
            app = build()
        except OSError as error:
            print(f'  – {error}. Nächster Versuch in 3 s.', flush=True)
            time.sleep(3)
    if not app['link'].start() or not app['ctrl'].start():
        sys.exit(1)
    app['push'].start_io()
    netmidi.hub.start()
    print(f'  ✓ Bereit. Warte auf den Mac an Port {netmidi.hub.port}.', flush=True)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: app['done'].set())
    while not app['done'].wait(0.5):
        pass
    app['push'].running = False
    app['ctrl'].stop()
    if app['result']['code'] == EXIT_MENU:
        netmidi.hub.goodbye()
    os._exit(app['result']['code'])


if __name__ == '__main__':
    main()
