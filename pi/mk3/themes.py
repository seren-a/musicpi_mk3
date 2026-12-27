"""Farbthemen des Controller-Modus. Umschalten am Gerät: Taste VARIATION."""
import json
import os
from pathlib import Path

FILE = Path(os.path.expanduser('~/.cubase-mk3.json'))
KEYS = ('bg', 'panel', 'panel2', 'line', 'accent', 'hot', 'text', 'dim', 'knob', 'select')
# bg = Grund, panel = Flächen, panel2 = Felder darauf, line = Rahmen, accent = aktiver Reiter
# und Titelbalken, hot = Grundton/Hinweis, knob = Reglerkörper, select = gewählte Zeile
_RAW = {
    'Cobalt':   ('05060c', '2b3f86', '16224f', '7f93e8', 'ffb43c', 'ff6a3c', 'ffffff', 'a9b4de', '6d80cc', 'ffffff'),
    'Hot Pink': ('0b0308', '8c1c55', '4b0c2d', 'ff86ba', 'ffd0e2', 'ff3f8c', 'ffffff', 'e2a3bf', 'd9568f', 'ffffff'),
    'Orchid':   ('08040c', '5b3580', '301a47', 'c79bf0', 'f08fce', 'ff5a9c', 'ffffff', 'c3a8d8', '9a6cc8', 'ffffff'),
    'Candy':    ('fff3f8', 'ffd3e4', 'ffe6f0', 'e0719f', 'f0427f', 'a63ec2', '4c1430', '94526f', 'f79abb', '5a1839'),
    'Peach':    ('0c0504', '93432f', '4d2017', 'ffb08c', 'ffd58f', 'ff5f6d', 'ffffff', 'e6b3a0', 'd97a5c', 'ffffff'),
    'Cherry':   ('0a0304', '7c1626', '400a14', 'ff8c8c', 'ffc9b8', 'ff4a4a', 'ffffff', 'dda0a4', 'c8434f', 'ffffff'),
    'Graphite': ('050505', '3c3c42', '202024', 'a6a6b0', 'ff8fc0', 'ffd24a', 'ffffff', 'a8a8b0', '77777f', 'ffffff'),
    'Mono':     ('000000', '141414', '000000', 'f2f2f2', 'f2f2f2', 'b4b4b4', 'ffffff', '9a9a9a', '2c2c2c', 'ffffff'),
}


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


THEMES = {name: {**dict(zip(KEYS, map(_rgb, row))), 'name': name, 'light': name == 'Candy'}
          for name, row in _RAW.items()}
NAMES = list(THEMES)
current = dict(THEMES['Cobalt'])        # dasselbe dict bleibt bestehen, nur der Inhalt wechselt
listeners = []


def use(name, save=False):
    current.clear()
    current.update(THEMES.get(name, THEMES['Cobalt']))
    for callback in listeners:
        callback()
    if save:
        try:
            FILE.write_text(json.dumps({'theme': current['name']}))
        except OSError as error:
            print(f'  ⚠ Theme nicht gespeichert: {error}', flush=True)


def load():
    try:
        use(json.loads(FILE.read_text())['theme'])
    except (OSError, ValueError, KeyError, TypeError):
        use(os.environ.get('MK3_THEME', 'Cobalt'))


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def ink(colour):
    """Lesbare Textfarbe auf `colour`."""
    r, g, b = (v / 255 for v in colour)
    return (18, 10, 16) if .299 * r + .587 * g + .114 * b > .52 else (255, 255, 255)
