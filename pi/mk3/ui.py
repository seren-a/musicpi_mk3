"""Eigene Oberfläche des Controller-Modus auf 2x 480x272 Pixeln.

Aufbau jeder Seite:
  oben   Reiter      = die acht Tasten über den Displays
  Mitte  Inhalt      = Karten, Kurven, Listen
  unten  Regler      = die acht Drehregler (Name, Knopf mit Ring, Wert)
  Rand   Schaltfeld  = GROUP A–H
Jede der acht Spalten ist 120 Pixel breit und sitzt genau über ihrem Regler.
"""
import math
import re
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from . import themes
from .screen import FONTS, H, W, Frame, _drawable
from .themes import ink, mix

T = themes.current
COL = 120
MUTE, SOLO, MON, REC, GOOD = (255, 208, 40), (70, 150, 255), (255, 140, 40), (255, 62, 72), (110, 230, 140)
MODULE = {'gate': (255, 205, 80), 'comp': (120, 185, 255), 'eq': (130, 230, 235), 'tools': (165, 230, 110),
          'sat': (255, 165, 80), 'limiter': (255, 110, 100)}


@lru_cache(None)
def face(size, weight):
    return ImageFont.truetype(str(FONTS / f'BarlowCondensed-{weight}.ttf'), size)


@lru_cache(None)
def symbols(size):
    return ImageFont.truetype(str(FONTS / 'DejaVuSansMono.ttf'), size)


# ── geglättete Bausteine, einmal gezeichnet und dann aus dem Speicher ─────
@lru_cache(600)
def knob_sprite(r, step, body, mark, ring, track, centre=False):
    """Regler mit Zeiger und Ring. step 0..100, None = Wert unbekannt (kein Zeiger)."""
    s, m = 4, r + 6
    size = 2 * m * s
    layer = Image.new('RGBA', (size, size), (*track, 0))
    d = ImageDraw.Draw(layer)

    def circle(rad, **kw):
        d.ellipse([(m - rad) * s, (m - rad) * s, (m + rad) * s, (m + rad) * s], **kw)
    wide = max(3, r // 7)
    box = [(6 - wide) * s, (6 - wide) * s, (2 * m - 6 + wide) * s, (2 * m - 6 + wide) * s]
    d.arc(box, 135, 405, fill=(*track, 255), width=wide * s)
    if step is not None:
        start, end = sorted((135 + 135 * centre, 135 + 2.7 * step))
        if end > start:
            d.arc(box, start, end, fill=(*ring, 255), width=wide * s)
    inner = r - max(3, r // 6)
    circle(inner, fill=(*mix(body, (0, 0, 0), .35), 255))
    circle(inner - 1.2, fill=(*body, 255))
    if step is not None:
        a = math.radians(135 + 2.7 * step)
        c, near, far = m * s, inner * .30 * s, (inner - 2) * s
        d.line([c + math.cos(a) * near, c + math.sin(a) * near, c + math.cos(a) * far, c + math.sin(a) * far],
               fill=(*mark, 255), width=max(2, r // 9) * s)
    return layer.resize((2 * m, 2 * m), Image.LANCZOS)


@lru_cache(200)
def icon(kind, w, h, colour, faint):
    """Modulsymbole: was das Modul mit dem Signal macht (Eingang → Ausgang bzw. Kurve)."""
    s = 4
    img = Image.new('RGBA', (w * s, h * s), (*colour, 0))
    d = ImageDraw.Draw(img)

    def pts(points):
        return [(x * (w - 6) * s + 3 * s, (1 - y) * (h - 6) * s + 3 * s) for x, y in points]

    def stroke(points, c=colour, width=2.4):
        d.line(pts(points), fill=(*c, 255), width=round(width * s), joint='curve')
    if kind in ('gate', 'comp', 'limiter', 'sat'):
        stroke([(0, 0), (1, 1)], faint, 1)
    if kind == 'gate':          # unter der Schwelle zu, darüber durchlassen
        stroke([(0, .02), (.45, .02), (.45, .45), (1, 1)])
    elif kind == 'comp':        # Knie
        stroke([(0, 0), (.5, .5)] + [(.5 + i / 20, .5 + i / 20 * (1 - i / 14)) for i in range(1, 7)] + [(1, .76)])
        x, y = pts([(.55, .54)])[0]
        d.ellipse([x - 3.4 * s, y - 3.4 * s, x + 3.4 * s, y + 3.4 * s], fill=(*colour, 255))
    elif kind == 'limiter':     # Decke
        stroke([(0, .72), (1, .72)], faint, 1)
        stroke([(0, 0), (.72, .72), (1, .72)])
    elif kind == 'sat':         # weiche S-Kennlinie
        stroke([(i / 40, .5 + .46 * math.tanh((i / 40 - .5) * 5)) for i in range(41)])
    elif kind == 'eq':
        stroke([(0, .5), (1, .5)], faint, 1)
        stroke([(i / 60, .5 + .42 * math.exp(-((i / 60 - .3) / .11) ** 2) - .3 * math.exp(-((i / 60 - .72) / .1) ** 2))
                for i in range(61)])
    elif kind == 'tools':       # Zischlaut-Spitze wird gekappt
        for i in range(17):
            a = .10 + .16 * abs(math.sin(i * 1.7)) + (.5 if i in (8, 9) else .22 if i in (7, 10) else 0)
            cut = min(a, .30)
            x = i / 16
            if a > cut:
                stroke([(x, .5 - a * .8), (x, .5 + a * .8)], faint, 1.6)
            stroke([(x, .5 - cut * .8), (x, .5 + cut * .8)], colour, 1.9)
    return img.resize((w, h), Image.LANCZOS)


class Page:
    def __init__(self):
        self.im = Image.new('RGB', (W, H), T['bg'])
        self.d = ImageDraw.Draw(self.im)

    # ── Grundformen ──
    def box(self, x0, y0, x1, y1, fill=None, outline=None, r=5, width=1):
        self.d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill, outline=outline, width=width)

    def text(self, x, y, text, size=16, colour=None, weight=600, anchor='lm', width=None):
        text = '' if text is None else str(text)
        if not text:
            return 0
        font = face(size, weight) if _drawable(text) else symbols(max(10, size - 4))
        if width:
            while size > 11 and font.getlength(text) > width:
                size -= 1
                font = face(size, weight) if _drawable(text) else symbols(max(10, size - 4))
            if font.getlength(text) > width:
                while len(text) > 1 and font.getlength(text + '…') > width:
                    text = text[:-1]
                text += '…'
        self.d.text((x, y), text, font=font, fill=colour or T['text'], anchor=anchor)
        return font.getlength(text)

    def paste(self, sprite, x, y):
        self.im.paste(sprite, (round(x), round(y)), sprite)

    # ── wiederkehrende Teile ──
    def tab(self, i, label, active=False, colour=None, span=1):
        """Reiter unter Displaytaste i."""
        x0, x1 = i * COL + 4, (i + span) * COL - 5
        colour = colour or T['accent']
        if active:
            self.box(x0, 4, x1, 28, fill=colour)
            self.text((x0 + x1) / 2, 16, label, 16, ink(colour), 700, 'mm', x1 - x0 - 10)
        elif label:
            self.box(x0, 4, x1, 28, fill=T['panel2'], outline=T['line'])
            self.text((x0 + x1) / 2, 16, label, 16, T['text'], 600, 'mm', x1 - x0 - 10)

    def pill(self, i, label, on=False, colour=None, span=1):
        """Schaltfeld über GROUP A–H."""
        if not label:
            return
        x0, x1 = i * COL + 4, (i + span) * COL - 5
        colour = colour or T['accent']
        self.box(x0, 245, x1, 267, fill=colour if on else None, outline=colour if on else mix(T['line'], T['bg'], .35), r=11)
        self.text((x0 + x1) / 2, 256, label, 15, ink(colour) if on else T['text'], 700 if on else 500, 'mm', x1 - x0 - 14)

    def title(self, x0, x1, left, right='', colour=None, y=36):
        colour = colour or T['accent']
        self.box(x0, y, x1, y + 24, fill=colour)
        used = self.text(x1 - 10, y + 12, right, 14, ink(colour), 500, 'rm') if right else 0
        self.text(x0 + 10, y + 12, left, 18, ink(colour), 700, 'lm', x1 - x0 - 30 - used)

    def knob(self, cx, cy, r, value, colour=None, active=True, centre=False):
        step = None if value is None else round(max(0, min(1, value)) * 100)
        body = T['knob'] if active else mix(T['knob'], T['bg'], .6)
        mark = ink(body) if active else mix(T['dim'], T['bg'], .3)
        ring = (colour or T['accent']) if active else mix(T['dim'], T['bg'], .5)
        self.paste(knob_sprite(r, step, body, mark, ring, mix(T['panel2'], T['line'], .22), centre), cx - r - 6, cy - r - 6)

    def strip_knob(self, i, name, shown, value=None, colour=None, y=168):
        """Reglerfeld der unteren Leiste: Name, darunter Regler links und Wert rechts."""
        x = i * COL
        if i % 4:
            self.d.line([x, y + 2, x, y + 66], fill=mix(T['line'], T['bg'], .6))
        if not name:
            return
        self.text(x + COL / 2, y + 9, name.upper(), 15, T['dim'], 600, 'mm', COL - 12)
        self.knob(x + 28, y + 43, 18, value, colour)
        self.text(x + 54, y + 43, shown or '–', 18, T['text'], 600, 'lm', 62)

    def big_knob(self, i, name, shown, value=None, active=True, note='', colour=None, centre=False):
        """Großer Regler mit Wertefeld, für Quick Controls, Sends, Plugin-Werte."""
        x = i * COL
        self.box(x + 4, 36, x + 115, 238, fill=T['panel'] if active else T['panel2'])
        if name:
            self.knob(x + 60, 86, 38, value, colour, active, centre)
        self.box(x + 9, 142, x + 110, 233, fill=T['bg'], outline=T['line'] if active and name else None)
        if name:
            words = wrap(name, 88, 17)
            for n, line in enumerate(words[:2]):
                self.text(x + 60, 157 + n * 17 + (8 if len(words) == 1 else 0), line, 17,
                          T['text'] if active else T['dim'], 600, 'mm', 92)
            self.d.line([x + 18, 188, x + 101, 188], fill=mix(T['line'], T['bg'], .4))
            self.text(x + 60, 207, shown or '–', 21, T['text'] if active else T['dim'], 700, 'mm', 92)
            self.text(x + 60, 224, note, 13, T['accent'] if active else T['dim'], 600, 'mm', 92)
        else:
            self.text(x + 60, 188, '–', 17, T['dim'], 500, 'mm')

    def frame(self):
        return Frame(self.im)


def wrap(text, width, size):
    """In höchstens zwei Zeilen umbrechen, möglichst an Wortgrenzen."""
    font = face(size, 600)
    if font.getlength(text) <= width:
        return [text]
    words = re.findall(r'\S+', text)
    for cut in range(len(words) - 1, 0, -1):
        first = ' '.join(words[:cut])
        if font.getlength(first) <= width:
            return [first, ' '.join(words[cut:])]
    return [text]


def from_display(shown):
    """Reglerstellung aus einem angezeigten Wert; None, wenn sie sich nicht ablesen lässt."""
    s = (shown or '').strip().replace(',', '.').lower()
    if s.startswith(('-oo', '-inf', '-∞')):
        return 0.0
    m = re.match(r'^([+-]?\d+(?:\.\d+)?)\s*(%|db)$', s)
    if not m:
        return None
    v = float(m[1])
    if m[2] == '%':
        return max(0, min(1, v / 100)) if v >= 0 else None
    return max(0, min(1, 10 ** ((v - 6) / 50)))      # Faderkurve, +6 dB = Anschlag


def on_off(info):
    """Ein/Aus eines Strip-Parameters: Anzeigetext vor Zahlenwert."""
    shown = info.get('display', '')
    return shown == 'On' if shown in ('On', 'Off') else info.get('value', 0) >= 64


def level(info):
    """Reglerstellung eines Strip-Parameters (Bridge speichert 0..127); None, wenn unbekannt."""
    return info['value'] / 127 if 'value' in info else None


def mix_pills(p, track):
    """MUTE/SOLO/MON/REC der gewählten Spur auf GROUP E–H."""
    for i, (label, on, c) in enumerate((('MUTE', track.is_muted, MUTE), ('SOLO', track.is_solo, SOLO),
                                        ('MONITOR', track.is_monitored, MON), ('REC', track.is_armed, REC))):
        p.pill(4 + i, label, on, c)


def track_title(p, track, right, y=4):
    p.title(4, 475, track.name, right, track.color, y)


# ── Mixer ─────────────────────────────────────────────────────────────────
SCALE = ((6, 1.0), (0, .751), (-6, .559), (-12, .369), (-18, .25), (-24, .129))


def mixer(state, pan=False):
    p = Page()
    visible = state.visible_tracks
    lower = {'mute': ('MUTE', 'is_muted', MUTE), 'solo': ('SOLO', 'is_solo', SOLO),
             'monitor': ('MONITOR', 'is_monitored', MON), 'rec': ('REC', 'is_armed', REC)}[
                 getattr(state, 'lower_mode', 'mute')]
    for i in range(8):
        n = state.bank_offset + i
        x = i * COL
        track = visible[i] if i < len(visible) and n < state.total_tracks else None
        if track is None or not track.populated:
            p.box(x + 4, 4, x + 115, 239, fill=T['panel2'])
            continue
        chosen = n == state.selected_track_index
        head = mix(track.color, (255, 255, 255), .12)
        body = mix(track.color, (0, 0, 0), .42)
        if track.is_muted:
            head, body = mix(head, (40, 40, 44), .62), mix(body, (24, 24, 28), .7)
        p.box(x + 4, 4, x + 115, 239, fill=body)
        p.box(x + 4, 4, x + 115, 38, fill=head)
        p.d.rectangle([x + 4, 30, x + 115, 38], fill=head)
        p.text(x + 10, 13, n + 1, 12, ink(head), 500)
        auto = ('R' if track.automation_read else '') + ('W' if track.automation_write else '')
        if auto:
            p.text(x + 109, 13, auto, 13, ink(head), 700, 'rm')
        p.text(x + 10, 27, track.name, 18, ink(head), 700, 'lm', 99)
        white, dark = (255, 255, 255), mix(body, (0, 0, 0), .5)
        top, bottom = 50, 176
        if not pan:
            for db, pos in SCALE:
                y = bottom - pos * (bottom - top)
                p.text(x + 42, y, db if db <= 0 else f'+{db}', 12, white, 500, 'mm')
                p.d.line([x + 26, y, x + 31, y], fill=mix(body, white, .5))
            p.d.rounded_rectangle([x + 18, top, x + 21, bottom], 2, fill=dark)
            y = bottom - track.volume * (bottom - top)
            p.box(x + 11, y - 7, x + 28, y + 7, fill=white, r=3)
            p.d.line([x + 13, y, x + 26, y], fill=(30, 20, 28), width=2)
            p.d.rectangle([x + 55, top, x + 64, bottom], fill=dark)
            vu = track.vu_meter
            loud = max(0, min(1, (20 * math.log10(max(vu, 1e-4)) + 60) / 60)) if vu > 0 else 0
            for lo, hi, c in ((0, .65, GOOD), (.65, .88, MUTE), (.88, 1, REC)):
                if loud > lo:
                    p.d.rectangle([x + 55, bottom - min(loud, hi) * (bottom - top), x + 64, bottom - lo * (bottom - top)], fill=c)
            if track.peak_clipped:
                p.d.rectangle([x + 55, top - 6, x + 64, top - 2], fill=REC)
        else:
            p.knob(x + 38, 112, 28, (track.pan + 1) / 2, head, centre=True)
            p.text(x + 38, 160, 'PAN', 13, white, 600, 'mm')
        for k, (letter, on, c) in enumerate((('M', track.is_muted, MUTE), ('S', track.is_solo, SOLO),
                                             ('I', track.is_monitored, MON), ('R', track.is_armed, REC))):
            y = 50 + k * 32
            p.box(x + 76, y, x + 108, y + 26, fill=c if on else mix(body, (0, 0, 0), .3), r=4)
            p.text(x + 92, y + 13, letter, 17, ink(c) if on else mix(body, white, .65), 700, 'mm')
        db = '-∞' if track.volume_db <= -96 else f'{track.volume_db:.1f}'
        where = 'C' if abs(track.pan) < .01 else f"{'L' if track.pan < 0 else 'R'}{round(abs(track.pan) * 100)}"
        p.box(x + 9, 184, x + 110, 206, fill=dark, r=4)
        p.text(x + 16, 195, where if pan else db, 18, (255, 150, 140) if not pan and track.volume_db > .1 else white, 700)
        p.text(x + 104, 195, db + ' dB' if pan else where, 14, mix(body, white, .75), 500, 'rm')
        mid = x + 60 + track.pan * 46
        p.d.rounded_rectangle([x + 12, 221, x + 108, 225], 2, fill=dark)
        p.d.rectangle([min(mid, x + 60), 221, max(mid, x + 60), 225], fill=white)
        p.d.ellipse([mid - 6, 217, mid + 6, 229], fill=white)
        if chosen:
            p.box(x + 3, 3, x + 116, 240, outline=T['select'], r=6, width=3)
        p.pill(i, lower[0], getattr(track, lower[1]), lower[2])
    return p.frame()


# ── Sends, Quick Controls, Plugin-Werte ───────────────────────────────────
def sends(state):
    p = Page()
    track = state.selected_track
    track_title(p, track, 'SENDS')
    p.text(490, 16, 'Buttons above: on / off', 15, T['dim'], 500)
    for i in range(8):
        name, shown = state.send_names[i], state.send_levels[i]
        on, pre = state.send_on[i], state.send_prepost[i]
        p.big_knob(i, name, shown, from_display(shown), bool(on), 'ON' if on else 'OFF' if name else '')
        if name:
            p.pill(i, 'PRE' if pre else 'POST', pre)
    return p.frame()


def quick(state):
    p = Page()
    track = state.selected_track
    track_title(p, track, 'QUICK CONTROLS')
    for i, qc in enumerate(track.quick_controls[:8]):
        blank = not qc.name or qc.name == f'QC {i + 1}' and qc.display_value in ('', '---')
        p.big_knob(i, '' if blank else qc.name, qc.display_value, qc.value)
    p.pill(0, 'OPEN PLUG-IN')
    mix_pills(p, track)
    return p.frame()


def channel(state):
    """SHIFT + MIXER: Lautstärke, Panorama und sechs Sends der gewählten Spur."""
    p = Page()
    t = state.selected_track
    track_title(p, t, 'TRACK')
    p.big_knob(0, 'Volume', '-∞' if t.volume_db <= -96 else f'{t.volume_db:.1f} dB', t.volume)
    p.big_knob(1, 'Pan', 'C' if abs(t.pan) < .01 else f"{'L' if t.pan < 0 else 'R'}{round(abs(t.pan) * 100)}", (t.pan + 1) / 2, centre=True)
    for i in range(6):
        name, shown = state.send_names[i], state.send_levels[i]
        p.big_knob(i + 2, name, shown, from_display(shown), bool(state.send_on[i]), f'SEND {i + 1}' if name else '')
    return p.frame()


def insert_params(state):
    p = Page()
    slot = state.selected_insert_slot
    name = state.current_insert_names[slot] if slot < len(state.current_insert_names) else '?'
    p.title(4, 475, name, f'INSERT {slot + 1}', y=4)
    p.text(490, 16, 'PAGE < >: more parameters', 15, T['dim'], 500)
    p.tab(7, 'BACK')
    for i in range(8):
        label = state.insert_param_names[i] if i < len(state.insert_param_names) else ''
        shown = state.insert_param_values[i] if i < len(state.insert_param_values) else ''
        p.big_knob(i, label, shown, from_display(shown))
    p.pill(0, 'OPEN PLUG-IN')
    active = state.current_insert_active[slot] if slot < len(state.current_insert_active) else True
    p.pill(1, 'BYPASS', not active, MUTE)
    p.pill(2, 'DEACTIVATE')
    mix_pills(p, state.selected_track)
    return p.frame()


def inserts(state, choose=False):
    p = Page()
    track, first = state.selected_track, state.insert_bank_offset
    if choose:
        p.title(4, 475, 'Load into which slot?', track.name, y=4)
    else:
        track_title(p, track, f'INSERTS {first + 1}–{first + 8}')
    p.text(490, 16, 'Buttons above: ' + ('choose slot' if choose else 'open'), 15, T['dim'], 500)
    for i in range(8):
        n, x = first + i, i * COL
        name = state.current_insert_names[n] if n < len(state.current_insert_names) else ''
        active = state.current_insert_active[n] if n < len(state.current_insert_active) else False
        chosen = n == state.selected_insert_slot and name and not choose
        p.box(x + 4, 36, x + 115, 238, fill=T['panel'] if name else T['panel2'],
              outline=T['select'] if chosen else None, width=3)
        p.text(x + 14, 54, n + 1, 22, T['accent'] if name else T['dim'], 700)
        if not name:
            p.text(x + 60, 136, '+ load' if choose else 'empty', 17, T['dim'], 500, 'mm')
            continue
        for k, line in enumerate(wrap(name, 94, 19)):
            p.text(x + 14, 100 + k * 22, line, 19, T['text'], 700, 'lm', 96)
        p.d.ellipse([x + 14, 206, x + 24, 216], fill=GOOD if active else MUTE)
        p.text(x + 30, 211, 'ON' if active else 'BYPASSED', 15, T['text'], 600)
        if not choose:
            p.pill(i, 'BYPASS', not active, MUTE)
    if choose:
        p.pill(7, 'CANCEL')
    return p.frame()


# ── Plugin-Browser ────────────────────────────────────────────────────────
def _list(p, rows, selected, y0=6, height=26, visible=9):
    """Rechtes Display: Liste (Text, Zusatz) mit weißer Auswahl und Rollbalken."""
    total = len(rows)
    first = max(0, min(selected - visible // 2, total - visible))
    for k in range(min(visible, total - first)):
        left, right = rows[first + k]
        y, on = y0 + k * height, first + k == selected
        if on:
            p.box(484, y, 942, y + height - 2, fill=T['select'], r=4)
        c = ink(T['select']) if on else T['text']
        used = p.text(934, y + 12, right, 15, c if on else T['dim'], 500, 'rm', 170)
        p.text(494, y + 12, left, 18, c, 700 if on else 500, 'lm', 425 - used)
    if total > visible:
        size = max(18, 232 * visible / total)
        y = y0 + (232 - size) * (first / (total - visible))
        p.d.rounded_rectangle([948, y0, 953, y0 + 232], 2, fill=T['panel2'])
        p.d.rounded_rectangle([948, y, 953, y + size], 2, fill=T['line'])


def browser(state):
    phase = state.browser_phase
    if phase == 'slot_select':
        return inserts(state, choose=True)
    p = Page()
    instrument = getattr(state, 'browser_instrument', False)
    target = 'INSTRUMENT' if instrument else f'INSERT {state.browser_target_slot + 1}'
    p.box(4, 36, 475, 238, fill=T['panel'])
    p.title(4, 475, state.selected_track.name, target, y=4)
    info, hint, pills = [], 'Knob 1: browse', []
    if phase == 'collection_select':
        ready = state.browser_collections_ready and state.browser_collections
        rows = [(c['name'] or 'Collection', f"{c['count']}") for c in state.browser_collections] if ready else []
        sel, heading, pills = state.browser_coll_scroll, 'Collections', ['SELECT']
    elif phase == 'folder_select':
        ready = state.browser_list_ready and state.browser_folders
        rows = [(f['label'], f"{f['count']}") for f in state.browser_folders] if ready else []
        sel, heading, pills = state.browser_folder_scroll, state.browser_collection_name or 'Folders', ['OPEN', 'COLLECTIONS']
    else:
        view = state.browser_view_indices()
        ready = state.browser_list_ready and view
        plugins = [state.browser_plugins[v] or {} for v in view] if ready else []
        rows = [(q.get('name', ''), q.get('vendor', '')) for q in plugins]
        sel = max(0, min(state.browser_selected, len(rows) - 1))
        heading = (state.browser_folder_label or '') if state.browser_folder is not None else ''
        heading = heading or state.browser_collection_name or 'Plug-ins'
        hint, pills = 'Knob 1: page     Knob 2: single steps', ['LOAD', 'FOLDERS']
        if plugins:
            q = plugins[sel]
            info = [('Type', (q.get('sub_categories', '') or '–').replace('|', '  ')), ('Vendor', q.get('vendor', '') or '–')]
    p.text(18, 60, heading, 26, T['accent'], 700, 'lm', 440)
    if ready:
        sel = max(0, min(sel, len(rows) - 1))
        for k, line in enumerate(wrap(rows[sel][0], 430, 30)):
            p.text(18, 106 + k * 30, line, 30, T['text'], 700, 'lm', 440)
        for k, (a, b) in enumerate(info):
            p.text(18, 168 + k * 21, a, 15, T['dim'], 500)
            p.text(76, 168 + k * 21, b, 17, T['text'], 600, 'lm', 390)
        p.text(462, 60, f'{sel + 1} / {len(rows)}', 16, T['dim'], 500, 'rm')
        _list(p, rows, sel)
    else:
        got = sum(1 for q in state.browser_plugins if q)
        p.text(18, 110, f'Loading… {got or ""}', 26, T['text'], 700)
        p.text(18, 140, 'The first time takes a while.', 16, T['dim'], 500)
    p.text(18, 223, hint, 15, T['dim'], 500)
    for i, label in enumerate(pills):
        p.pill(i, label, i == 0 and bool(ready))
    p.pill(7, 'BACK')
    return p.frame()


# ── Channel Strip ─────────────────────────────────────────────────────────
STRIP = (('gate', 'Gate', 0x10), ('comp', 'Compressor', 0x11), ('eq', 'EQ', None),
         ('tools', 'Tools', 0x12), ('sat', 'Saturator', 0x13), ('limiter', 'Limiter', 0x14))
SHORT = {'Standard Compressor': 'Standard', 'Tube Compressor': 'Tube', 'VintageCompressor': 'Vintage',
         'EnvelopeShaper': 'Env Shaper', 'Tape Saturation': 'Tape', 'Tube Saturation': 'Tube',
         'Brickwall Limiter': 'Brickwall', 'Standard Limiter': 'Standard'}
VARIANTS = {'comp': ['Standard Compressor', 'Tube Compressor', 'VintageCompressor'],
            'tools': ['DeEsser', 'EnvelopeShaper'],
            'sat': ['Magneto II', 'Tape Saturation', 'Tube Saturation'],
            'limiter': ['Brickwall Limiter', 'Maximizer', 'Standard Limiter']}


def eq_bypassed(state):
    if ('EQ', 0) in state.da_strip_toggle_values:
        return state.da_strip_toggle_values[('EQ', 0)] >= .5
    return on_off(state.channel_strip.eq.get(0x7F, {}))


def strip_overview(state):
    p = Page()
    cs, track = state.channel_strip, state.selected_track
    for i, (key, label, mod) in enumerate(STRIP):
        x, c = i * COL, MODULE[key]
        slot = cs.slots.get(mod) if mod else None
        if key == 'eq':
            live, loaded = not eq_bypassed(state), True
            bands = sum(1 for b in range(1, 5) if cs.eq.get(b * 0x10 + 4, {}).get('display') == 'On')
            sub = f'{bands} of 4 bands'
        else:
            loaded = bool(slot and slot.plugin_name)
            live = loaded and not slot.bypassed
            sub = SHORT.get(slot.plugin_name, slot.plugin_name) if loaded else 'not loaded'
        head = c if live else mix(c, T['panel2'], .72)
        p.box(x + 4, 4, x + 115, 238, fill=T['bg'] if not T['light'] else T['panel2'],
              outline=head if loaded else mix(T['line'], T['bg'], .6), width=2)
        p.box(x + 4, 4, x + 115, 44, fill=head)
        p.d.rectangle([x + 4, 38, x + 115, 44], fill=head)
        p.text(x + 12, 14, i + 1, 12, ink(head), 500)
        p.text(x + 12, 31, label, 20, ink(head), 700, 'lm', 96)
        shape = (c if not T['light'] else mix(c, (0, 0, 0), .35)) if live else T['dim']
        p.paste(icon(key, 84, 84, shape, mix(T['line'], T['bg'], .55)), x + 18, 66)
        p.text(x + 60, 178, sub, 17, T['text'] if loaded else T['dim'], 600, 'mm', 98)
        state_text = 'ON' if live else 'BYPASSED' if loaded else ''
        p.text(x + 60, 206, state_text, 15, GOOD if live and not T['light'] else T['dim'], 700, 'mm')
        p.pill(i, 'BYPASS', loaded and not live, MUTE)
    p.title(724, 955, track.name, '', track.color, y=4)
    phase, gain = cs.prefilter.get(0x01, {}), cs.prefilter.get(0x00, {})
    phase_on = on_off(phase)
    p.box(724, 36, 835, 238, fill=T['panel'])
    p.text(780, 60, 'PHASE', 16, T['dim'], 600, 'mm')
    p.text(780, 134, 'Ø' if phase_on else '0°', 52, T['accent'] if phase_on else T['text'], 700, 'mm')
    p.big_knob(7, 'Pre Gain', gain.get('display', ''), level(gain), centre=True)
    p.pill(6, 'PHASE', phase_on)
    p.pill(7, 'EDIT WINDOW', bool(getattr(state, 'editor_open', False)))
    return p.frame()


def _module_values(state, key, slot, captured, da_setup):
    """Acht Regler einer Modulseite: (Name, Anzeige, Stellung 0..1 oder None)."""
    out = []
    variant = slot.plugin_name if slot else ''
    da = getattr(state, 'cs_strip_da_active', False)
    order = da_setup.get((key, variant)) if da else None
    for i in range(8):
        name, shown = captured[i]
        value = None
        if order:
            value = state.da_strip_toggle_values.get((variant, order[i])) if order[i] >= 0 else None
            name = (state.insert_param_names[i] or name) if i < len(state.insert_param_names) else name
            shown = (state.insert_param_values[i] or shown) if i < len(state.insert_param_values) else shown
        elif slot and name:
            for info in slot.params.values():
                full = info.get('name', '')
                if full == name or name.endswith('…') and full.startswith(name[:-1]):
                    value, name, shown = level(info), full, info.get('display', '') or shown
                    break
        out.append((name, shown, from_display(shown) if value is None else value))
    return out


def strip_module(state, captured, pills, da_setup):
    p = Page()
    key = state.cs_page
    mod = dict((k, m) for k, _, m in STRIP)[key]
    label = dict((k, l) for k, l, _ in STRIP)[key]
    slot = state.channel_strip.slots.get(mod)
    c, track = MODULE[key], state.selected_track
    name = slot.plugin_name if slot and slot.plugin_name else ''
    live = on_off(slot.params.get(0, {})) if slot else False
    p.tab(0, label.upper(), True, c)
    p.tab(1, 'BYPASS', not live, MUTE)
    for i, v in enumerate(VARIANTS.get(key, [])[:3]):
        p.tab(2 + i, SHORT.get(v, v), v == name)
    p.tab(7, 'BACK')
    p.box(4, 36, 475, 160, fill=T['bg'] if not T['light'] else T['panel2'], outline=c, width=2)
    p.d.rectangle([4, 42, 9, 154], fill=c)
    shape = c if not T['light'] else mix(c, (0, 0, 0), .35)
    p.paste(icon(key, 108, 108, shape if live else T['dim'], mix(T['line'], T['bg'], .55)), 24, 44)
    p.text(152, 76, name or 'Not loaded', 30, T['text'], 700, 'lm', 310)
    p.text(152, 108, track.name, 18, T['dim'], 500, 'lm', 310)
    p.text(152, 134, 'ON' if live else 'BYPASSED', 16, GOOD if live and not T['light'] else T['dim'], 700)
    # rechts: Schalter groß und lesbar, dieselben wie auf GROUP A–G
    p.box(484, 36, 955, 160, fill=T['panel'])
    shown = [(i, l, on) for i, (l, on) in enumerate(pills[:7]) if l]
    for k, (i, text, on) in enumerate(shown):
        x, y = 498 + (k % 2) * 228, 50 + (k // 2) * 34
        p.box(x, y, x + 54, y + 24, fill=T['accent'] if on else T['panel2'], outline=T['line'], r=12)
        p.text(x + 27, y + 12, 'ON' if on else 'OFF', 14, ink(T['accent']) if on else T['dim'], 700, 'mm')
        p.text(x + 64, y + 12, f'{"ABCDEFG"[i]}  {text}', 17, T['text'], 600, 'lm', 150)
    if not shown:
        p.text(498, 60, 'No switches on this module', 16, T['dim'], 500)
    for i, (n, s, v) in enumerate(_module_values(state, key, slot, captured, da_setup)):
        p.strip_knob(i, n, s, v, c if not T['light'] else shape)
    for i, (text, on) in enumerate(pills):
        p.pill(i, text, on)
    return p.frame()


def eq(state, r, pills):
    """EQ über beide Displays: die Kurve läuft über die Lücke weiter."""
    p = Page()
    data = r._collect_eq_data(state)
    sel = getattr(state, 'eq_selected_band', 0)
    c = MODULE['eq'] if not T['light'] else T['hot']
    bypass = eq_bypassed(state)
    p.tab(0, 'EQ', True, MODULE['eq'])
    p.tab(1, 'BYPASS', bypass, MUTE)
    p.tab(7, 'BACK')
    top, bottom, span = 34, 162, 24.0
    p.d.rectangle([4, top, 955, bottom], fill=mix(T['panel'], T['bg'], .35))
    grid = mix(T['line'], T['panel'], .68)

    def fx(hz):
        return 4 + 951 * math.log10(max(20, min(20000, hz)) / 20) / 3

    def gy(db):
        return top + (bottom - top) * (.5 - max(-span, min(span, db)) / (2 * span))
    for hz, name in ((50, '50'), (100, '100'), (200, '200'), (500, '500'), (1000, '1k'), (2000, '2k'), (5000, '5k'), (10000, '10k')):
        p.d.line([fx(hz), top, fx(hz), bottom], fill=grid)
        p.text(fx(hz) + 4, bottom - 8, name, 13, T['dim'], 500)
    for db in (-12, 0, 12):
        p.d.line([4, gy(db), 955, gy(db)], fill=grid if db else mix(T['line'], T['panel'], .3))
        p.text(9, gy(db) - 8, f'{db:+d}' if db else '0', 13, T['dim'], 500)
    p.text(470, top + 11, state.selected_track.name, 16, T['text'], 700, 'rm', 200)
    if data:
        def total(hz):
            m = 0.0
            if data['lc_on'] and data['lc_freq']:
                m += r._low_cut_db(hz, data['lc_freq'])
            if data['hc_on'] and data['hc_freq']:
                m += r._high_cut_db(hz, data['hc_freq'])
            return m + sum(band_db(r, b, hz, k) for k, b in enumerate(data['bands']) if b['on'])
        curve = [(4 + i * 4, gy(total(20 * 10 ** (3 * i * 4 / 951)))) for i in range(238)] + [(955, gy(total(20000)))]
        line = T['dim'] if bypass else c
        p.d.polygon([(4, gy(0))] + curve + [(955, gy(0))], fill=mix(T['panel'], line, .38))
        p.d.line(curve, fill=line, width=3, joint='curve')
        for k, b in enumerate(data['bands']):
            x, y = fx(b['freq']), gy(total(b['freq']))
            y = max(top + 11, min(bottom - 11, y))
            on = k == sel
            fill = T['accent'] if on else T['panel2'] if not b['on'] else T['knob']
            p.d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=fill, outline=T['select'] if on else T['line'], width=2)
            p.text(x, y, k + 1, 14, ink(fill), 700, 'mm')
    names = state.insert_param_values
    pf = state.channel_strip.prefilter
    val = [names[i] if i < len(names) else '' for i in range(8)]
    norm = state.da_strip_toggle_values
    base = sel * 6
    rows = [('Band', f'{sel + 1} of 4', sel / 3), ('Type', val[1], norm.get(('EQ', 6 + base))),
            ('Freq', val[2], norm.get(('EQ', 8 + base))), ('Q', val[3], norm.get(('EQ', 9 + base))),
            ('Gain', val[4], norm.get(('EQ', 7 + base))),
            ('Low Cut', pf.get(5, {}).get('display', ''), level(pf.get(5, {}))),
            ('High Cut', pf.get(2, {}).get('display', ''), level(pf.get(2, {}))),
            ('Pre Gain', pf.get(0, {}).get('display', ''), level(pf.get(0, {})))]
    for i, (n, s, v) in enumerate(rows):
        p.strip_knob(i, n, s, v)
    for i, (text, on) in enumerate(pills):
        p.pill(i, text, on)
    return p.frame()


def band_db(r, band, hz, index):
    """Beitrag eines Bandes; dieselbe Fallunterscheidung wie in der Bridge."""
    kind, f0, gain = band['type'] or '', band['freq'], band['gain']
    low = index < 2
    if 'shelf' in kind:
        return (r._low_shelf_db if low else r._high_shelf_db)(hz, f0, gain)
    if 'cut' in kind or 'pass' in kind:
        return (r._low_cut_db if low else r._high_cut_db)(hz, f0)
    return r._peak_db(hz, f0, gain, band['q'])


# ── Control Room, MIDI-CC ─────────────────────────────────────────────────
def control_room(state, cr, pages, page_names, to_db):
    p = Page()
    page = pages.get(cr.page, {})
    for i, item in enumerate(page.get('upper_btns', [])[:8]):
        if item:
            p.tab(i, item[0], item[2] is not None and cr.get_toggle(item[2]))
    for i, item in enumerate((page.get('encoders', []) + [None] * 8)[:8]):
        if not item:
            p.box(i * COL + 4, 36, i * COL + 115, 238, fill=T['panel2'])
            continue
        name, _, param, limit = item
        value = cr.get_value(param) if param is not None else 0
        shown = (cr.get_display(param) if param is not None else '') or to_db(value, limit)
        p.big_knob(i, name.replace('Lvl', 'Level'), f'{shown} dB', value)
    for i, item in enumerate(page.get('lower_btns', [])[:4]):
        if item:
            p.pill(i, item[0], len(item) >= 3 and item[2] is not None and bool(cr.get_toggle(item[2])))
    for i, name in enumerate(page_names[:4]):
        p.pill(4 + i, name, i == cr.page, T['hot'])
    return p.frame()


def midi_cc(state, names):
    p = Page()
    for i in range(8):
        number = state.cc_numbers[i]
        p.tab(i, f'CC {number}', bool(state.cc_edit_mode))
        p.big_knob(i, names.get(number, f'CC {number}'), str(state.cc_values[i]), state.cc_values[i] / 127,
                   note='turn: number' if state.cc_edit_mode else '')
        p.pill(i, 'ON' if state.cc_values[i] else 'OFF', bool(state.cc_values[i]))
    return p.frame()


# ── Pads: Skalen, Drums, Navigation ───────────────────────────────────────
GM = {36: 'Kick', 37: 'Side Stick', 38: 'Snare', 39: 'Clap', 40: 'Snare 2', 41: 'Low Tom', 42: 'Closed HH',
      43: 'Floor Tom', 44: 'Pedal HH', 45: 'Mid Tom', 46: 'Open HH', 47: 'Mid Tom 2', 48: 'High Tom', 49: 'Crash',
      50: 'High Tom 2', 51: 'Ride'}


def _pads(p, cell):
    """Rechtes Display: 16 Pads. cell(slot) → (Zeile 1, Zeile 2, Farbe)."""
    for slot in range(16):
        up, col = divmod(slot, 4)
        x, y = 484 + col * COL, 36 + (3 - up) * 40
        a, b, c = cell(slot)
        p.box(x, y, x + 111, y + 36, fill=c, r=4)
        p.text(x + 9, y + (12 if b else 18), a, 17 if b else 21, ink(c), 700, 'lm', 80)
        p.text(x + 9, y + 27, b, 13, ink(c), 500)
        p.text(x + 104, y + 10, slot + 1, 12, ink(c), 500, 'rm')


def scales(state, grid, module, chord, chord_name, quick_scales, track):
    p = Page()
    names = module.NOTE_NAMES
    for i, s in enumerate(quick_scales):
        p.tab(i, {'Harmonic Minor': 'HARM MINOR'}.get(s, s.upper()), grid.scale_name == s)
    p.box(4, 36, 475, 194, fill=T['panel'])
    p.title(8, 471, track.name, 'KEYBOARD', y=40)
    held = {grid.note_map[r][c] % 12 for r in range(8) for c in range(8) if grid.pad_pressed[r][c]}
    p.text(16, 82, f'{grid.root_note_name} {grid.scale_name}', 26, T['text'], 700, 'lm', 280)
    p.text(464, 82, chord_name or grid.note_range_label(), 20, T['hot'] if chord_name else T['dim'], 700, 'rm', 170)
    members = {(grid.root_note + i) % 12 for i in grid.scale_intervals} or set(range(12))
    white, black = (246, 240, 246), (32, 24, 32)

    def key(pc, plain):
        if pc in held:
            return T['hot'], True
        if pc == grid.root_note:
            return T['accent'], True
        return (mix(plain, T['line'], .55 if plain == white else .6), True) if pc in members else (plain, False)
    step = 455 / 21
    for i in range(21):
        pc = (0, 2, 4, 5, 7, 9, 11)[i % 7]
        x = 12 + i * step
        fill, inside = key(pc, white)
        p.d.rectangle([x, 98, x + step - 2, 188], fill=fill)
        if inside:
            p.text(x + step / 2 - 1, 178, names[pc], 14, ink(fill), 700, 'mm')
    for octave in range(3):
        for pos, pc in ((0, 1), (1, 3), (3, 6), (4, 8), (5, 10)):
            x = 12 + (octave * 7 + pos + 1) * step - 8
            fill, inside = key(pc, black)
            p.d.rectangle([x, 98, x + 14, 154], fill=fill, outline=T['panel'])
            if inside:
                p.d.ellipse([x + 4, 142, x + 10, 148], fill=ink(fill))

    def cell(slot):
        up, col = divmod(slot, 4)
        n = grid.note_map[7 - up][col]
        if n < 0:
            return '–', '', T['panel2']
        c = T['hot'] if grid.pad_pressed[7 - up][col] else T['accent'] if n % 12 == grid.root_note else T['panel']
        return module.midi_note_name(n), '', c
    _pads(p, cell)
    for i, (a, b) in enumerate((('Root', grid.root_note_name), ('Scale', grid.scale_name),
                                ('Octave', grid.octave - 2), ('Chord', chord))):
        p.text(i * COL + 60, 212, a.upper(), 15, T['dim'], 600, 'mm')
        p.text(i * COL + 60, 236, b, 22, T['text'], 700, 'mm', 108)
    p.text(720, 214, 'SHIFT + PAD 15 / 16: octave', 15, T['dim'], 500, 'mm')
    p.text(720, 236, 'KEYBOARD: back to the mixer', 15, T['dim'], 500, 'mm')
    return p.frame()


def drums(grid, module, hits, track, repeat):
    p = Page()
    p.box(4, 4, 475, 238, fill=T['panel'])
    p.title(8, 471, track.name, 'PADS', y=8)
    last = hits[-1] if hits else None
    p.text(18, 62, GM.get(last[0], module.midi_note_name(last[0])) if last else 'Play a pad', 34, T['text'], 700, 'lm', 330)
    if last:
        p.text(18, 92, f'{module.midi_note_name(last[0])}   note {last[0]}', 17, T['dim'], 500)
        p.text(462, 62, last[1], 40, T['accent'], 700, 'rm')
        p.text(462, 92, 'VELOCITY', 14, T['dim'], 600, 'rm')
    for i, (_, v) in enumerate(hits[-24:]):
        x = 18 + i * 18.6
        p.d.rectangle([x, 226 - v * .92, x + 14, 226], fill=T['accent'] if i == len(hits[-24:]) - 1 else T['line'])

    def cell(slot):
        up, col = divmod(slot, 4)
        n = grid.note_map[7 - up][col]
        lit = grid.pad_pressed[7 - up][col]
        kind = GM.get(n, '')
        c = T['hot'] if lit else mix(T['panel'], T['accent'], .28) if 'Kick' in kind or 'Snare' in kind else T['panel']
        return kind or module.midi_note_name(n), module.midi_note_name(n) if kind else '', c
    _pads(p, cell)
    p.text(484, 16, 'SHIFT + PAD 15 / 16: bank', 15, T['dim'], 500)
    if repeat:
        p.text(950, 16, 'NOTE REPEAT', 15, T['hot'], 700, 'rm')
    return p.frame()


def navigation():
    p = Page()
    p.box(4, 4, 475, 238, fill=T['panel'])
    p.title(8, 471, 'Navigation', 'PADS', y=8)
    groups = (('Zoom', 'out, in: horizontal and vertical'), ('Cursor', 'left, right, track down and up'),
              ('Marker', 'previous, next, right and left locator'), ('Event', 'nudge left, right, next and previous track'))
    for i, (a, b) in enumerate(groups):
        y = 60 + i * 44
        p.text(20, y, a, 23, T['accent'], 700)
        p.text(110, y, b, 17, T['text'], 500, 'lm', 350)
    labels = (('Left', 'Next track', 'Prev track', 'Right'), ('Previous', 'R locator', 'L locator', 'Next'),
              ('Left', 'Track down', 'Track up', 'Right'), ('Zoom out', 'V out', 'V in', 'Zoom in'))
    _pads(p, lambda s: (labels[s // 4][s % 4], '', T['panel'] if s // 4 % 2 else T['panel2']))
    p.text(484, 16, 'Hold a pad to repeat', 15, T['dim'], 500)
    return p.frame()


# ── Menüs, Themes, Start ──────────────────────────────────────────────────
def menu(entry, track, name):
    title, lower, upper = entry
    p = Page()
    for i in range(8):
        x = i * COL
        if i < len(upper):
            p.tab(i, upper[i][0])
        if i < len(lower):
            p.pill(i, lower[i][0])
    p.box(4, 36, 475, 238, fill=T['panel'])
    p.box(484, 36, 955, 238, fill=T['panel'])
    p.title(8, 471, track.name, title, y=40)
    p.text(22, 100, title.title(), 38, T['text'], 700, 'lm', 430)
    text = {'edit': 'Works on the selected events in the project window.',
            'addtrack': 'Opens the Add Track dialog for the chosen type.'}.get(name, 'Works right away in the project.')
    p.text(22, 138, text, 17, T['dim'], 500, 'lm', 440)
    rows = ([('Buttons above', 'upper row')] if upper else []) + [('GROUP A–H', 'lower row')]
    rows += [('SHIFT + PAD 1', 'undo'), ('SHIFT + PAD 2', 'redo'), ('MIXER', 'close this menu')]
    for i, (a, b) in enumerate(rows):
        y = 50 + i * 36
        p.box(496, y, 943, y + 30, fill=T['panel2'], r=4)
        p.text(508, y + 15, a, 18, T['accent'], 700)
        p.text(690, y + 15, b, 18, T['text'], 500)
    return p.frame()


def theme_page():
    p = Page()
    for i, name in enumerate(themes.NAMES):
        t, x, on = themes.THEMES[name], i * COL, name == T['name']
        p.tab(i, name.upper(), on)
        p.box(x + 4, 36, x + 115, 238, fill=t['bg'], outline=T['select'] if on else t['line'], width=3 if on else 1)
        p.box(x + 12, 46, x + 107, 64, fill=t['accent'], r=4)
        p.box(x + 12, 70, x + 107, 152, fill=t['panel'], r=4)
        p.paste(knob_sprite(28, 66, t['knob'], ink(t['knob']), t['accent'], mix(t['panel2'], t['line'], .22)), x + 26, 77)
        for k, key in enumerate(('panel', 'line', 'hot')):
            p.box(x + 12 + k * 33, 160, x + 40 + k * 33, 184, fill=t[key], outline=t['line'], r=4)
        p.text(x + 60, 212, name, 19, t['text'], 700, 'mm', 96)
    p.text(480, 256, 'Buttons above: choose     VARIATION: close', 16, T['dim'], 500, 'mm')
    return p.frame()


def waiting(mac, ip):
    p = Page()
    p.box(4, 4, 475, 238, fill=T['panel'])
    p.box(484, 4, 955, 238, fill=T['panel'])
    p.title(8, 471, 'Controller Mode', 'MASCHINE MK3', y=8)
    p.title(488, 951, 'Cubase / Nuendo', '', y=8)
    for x, step, done, head, line in (
            (22, '1', mac, 'Connected to your Mac' if mac else 'Start Maschine Link on your Mac',
             '' if mac else f'Address of this Pi:  {ip or "no network"}'),
            (502, '2', False, 'Start Cubase or Nuendo', 'Waiting for the remote script' if mac else 'After step 1')):
        ring = GOOD if done else T['accent']
        p.d.ellipse([x, 78, x + 56, 134], fill=ring if done else T['panel2'], outline=ring, width=3)
        p.text(x + 28, 106, step, 30, ink(ring) if done else T['text'], 700, 'mm')
        p.text(x + 74, 96, head, 23, T['text'], 700, 'lm', 370)
        p.text(x + 74, 124, line, 19, T['accent'] if 'Address' in line else T['dim'], 600, 'lm', 370)
    p.text(22, 214, 'SHIFT + SETTINGS (hold): mode menu', 16, T['dim'], 500)
    p.text(502, 214, 'VARIATION: colour theme', 16, T['dim'], 500)
    return p.frame()
