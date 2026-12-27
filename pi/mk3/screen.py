"""Bringt die Seiten der Bridge (960x160, Push 2) auf die zwei MK3-Displays (2x 480x272).

Die Zeichenfunktionen der Bridge bleiben unverändert. Dieses Modul schiebt sich
zwischen sie und Pillow: Höhen werden auf 272 Pixel gestreckt, Text bekommt eine
schmale, größere Schrift, Kreise bleiben rund, Farben folgen dem Theme.
Die meisten Seiten zeichnet inzwischen ui.py; übernommen sind Setup und XY-Pad.
"""
from pathlib import Path

from PIL import Image as PImage, ImageChops, ImageDraw as PDraw, ImageFont

from . import themes
from .themes import mix

W, H0, H = 960, 160, 272
K = H / H0
FONTS = Path(__file__).resolve().parents[1] / 'bridge/assets/fonts'

# ── Farben ────────────────────────────────────────────────────────────────
def make_remap(t):
    """Feste Oberflächenfarben der wenigen übernommenen Bridge-Seiten → Theme."""
    accent, hot, text, dim, panel, panel2, line, bg = (
        t[k] for k in ('accent', 'hot', 'text', 'dim', 'panel', 'panel2', 'line', 'bg'))
    faint = mix(dim, bg, .35)
    table = {
        (0, 180, 200): accent, (0, 160, 100): accent, (180, 120, 0): hot, (100, 80, 180): line,
        (0, 160, 200): accent, (0, 140, 180): hot, (200, 200, 255): text, (100, 150, 255): accent,
        (150, 200, 255): text, (28, 28, 45): panel, (220, 220, 220): text, (100, 100, 100): dim,
        (80, 80, 80): faint, (60, 60, 60): faint, (95, 180, 220): accent, (110, 140, 215): line,
        (80, 80, 120): line, (0, 180, 220): accent, (0, 200, 220): accent, (0, 200, 200): accent,
        (255, 255, 255): text, (240, 240, 240): text, (200, 200, 200): text, (150, 150, 150): dim,
        (120, 120, 120): dim, (180, 180, 180): text, (140, 140, 140): dim, (110, 110, 110): dim,
        **{c: panel for c in ((30, 50, 80), (0, 60, 80), (30, 30, 50), (20, 50, 80), (25, 45, 70),
                              (0, 70, 90), (0, 45, 60))},
    }

    def remap(c):
        if not isinstance(c, tuple) or len(c) < 3:
            return c
        rgb = c[:3]
        if rgb in table:
            return table[rgb] + c[3:]
        if max(rgb) - min(rgb) <= 10 and max(rgb) < 75:
            level = max(rgb)
            return (bg if level <= 20 else panel2 if level <= 40 else mix(panel2, line, .35)) + c[3:]
        if t['light'] and min(rgb) > 90:          # helle Schrift auf hellem Grund abdunkeln
            return mix(rgb, text, .6) + c[3:]
        return c
    return remap


# ── Schrift ───────────────────────────────────────────────────────────────
class Font:
    """Paar aus Originalschrift (für das Layout) und schmaler Schrift (für das Bild)."""
    SIZES = {9: 15, 11: 18, 14: 23}

    def __init__(self, original, size, bold):
        self.original = original
        self.bold = bold
        self.size = self.SIZES.get(size, round(size * 1.8))
        self.cache = {}
        self.symbols = ImageFont.truetype(str(FONTS / 'DejaVuSansMono.ttf'), 13)

    def at(self, size):
        if size not in self.cache:
            self.cache[size] = ImageFont.truetype(
                str(FONTS / f'BarlowCondensed-{700 if self.bold else 500}.ttf'), size)
        return self.cache[size]

    def getlength(self, text):
        return sum(font.getlength(part) for part, font in self.runs(text))

    def fit(self, text):
        """Einheitliche Größe; nur kleiner, wenn der Text das Layout sprengen würde."""
        limit = self.original.getlength(text) * 1.12 + 6
        size = self.size
        while size > 11 and self.at(size).getlength(text) > limit:
            size -= 1
        return self.at(size)

    def runs(self, text):
        """Text in Stücke teilen: Buchstaben in Barlow, Symbole wie ◄ oder ★ in DejaVu."""
        if _drawable(text):
            return [(text, self.fit(text))]
        out, letters = [], self.fit(''.join(c for c in text if _drawable(c)) or 'x')
        for ch in text:
            font = letters if _drawable(ch) else self.symbols
            if out and out[-1][1] is font:
                out[-1] = (out[-1][0] + ch, font)
            else:
                out.append((ch, font))
        return out


def _drawable(text):
    """Barlow kennt keine Symbole wie ◄ oder ★, dafür bleibt DejaVu."""
    for ch in text:
        if ord(ch) > 0x24F and ch not in '–—‘’“”•…−∞':
            return False
    return True


# ── Zeichenfläche ─────────────────────────────────────────────────────────
class Draw:
    def __init__(self, image, remap):
        self.d = PDraw.Draw(image)
        self.c = remap
        self.full = image.size == (W, H)
        self.k = K if self.full else 1.0

    def _pts(self, xy):
        seq = list(xy)
        if seq and isinstance(seq[0], (tuple, list)):
            return [(x, y * self.k) for x, y in seq]
        return [(seq[i], seq[i + 1] * self.k) for i in range(0, len(seq), 2)]

    def _style(self, kw):
        for key in ('fill', 'outline'):
            if key in kw:
                kw[key] = self.c(kw[key])
        return kw

    def line(self, xy, **kw):
        self.d.line(self._pts(xy), **self._style(kw))

    def rectangle(self, xy, **kw):
        (x0, y0), (x1, y1) = self._pts(xy)
        # Untere Kante deckt die ganze gestreckte Pixelzeile ab, sonst entstehen Lücken.
        self.d.rectangle([x0, round(y0), x1, max(round(y0), round(y1 + self.k) - 1)], **self._style(kw))

    def rounded_rectangle(self, xy, radius=0, **kw):
        (x0, y0), (x1, y1) = self._pts(xy)
        self.d.rounded_rectangle([x0, round(y0), x1, max(round(y0), round(y1 + self.k) - 1)],
                                 radius=radius, **self._style(kw))

    def _round_box(self, xy):
        (x0, y0), (x1, y1) = self._pts(xy)
        cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2
        ry = (y1 - y0) / 2 / self.k
        return [cx - r, cy - ry, cx + r, cy + ry]

    def ellipse(self, xy, **kw):
        self.d.ellipse(self._round_box(xy), **self._style(kw))

    def arc(self, xy, start, end, **kw):
        self.d.arc(self._round_box(xy), start, end, **self._style(kw))

    def polygon(self, xy, **kw):
        pts = self._pts(xy)
        ys = [p[1] for p in pts]
        if max(ys) - min(ys) < 40 * self.k and max(p[0] for p in pts) - min(p[0] for p in pts) < 40:
            cy = (max(ys) + min(ys)) / 2     # kleine Symbole nicht verzerren
            pts = [(x, cy + (y - cy) / self.k) for x, y in pts]
        self.d.polygon(pts, **self._style(kw))

    def point(self, xy, **kw):
        self.d.point(self._pts(xy), **self._style(kw))

    def text(self, xy, text, font=None, fill=None, **kw):
        if not text or text.startswith('● KC'):   # Key Commands der Push gibt es hier nicht
            return
        x, y = xy
        fill = self.c(fill)
        if not isinstance(font, Font):
            self.d.text((x, y * self.k), text, font=font, fill=fill)
            return
        box = font.original.getbbox('Ag')
        centre = (y + (box[1] + box[3]) / 2) * self.k
        for part, face in font.runs(text):
            self.d.text((x, centre), part, font=face, fill=fill, anchor='lm')
            x += face.getlength(part)

    def textbbox(self, xy, text, font=None, **kw):
        if isinstance(font, Font):
            box = font.original.getbbox(text)
            box = (0, box[1], font.getlength(text), box[3])
        else:
            box = font.getbbox(text)
        return (box[0] + xy[0], box[1] + xy[1], box[2] + xy[0], box[3] + xy[1])


def to_wire(image):
    """RGB-Bild → (linkes, rechtes) Display als RGB565, big endian."""
    r, g, b = image.convert('RGB').split()
    hi = ImageChops.add(r.point([v & 248 for v in range(256)]), g.point([v >> 5 for v in range(256)]))
    lo = ImageChops.add(g.point([(v & 28) << 3 for v in range(256)]), b.point([v >> 3 for v in range(256)]))
    both = PImage.merge('LA', (hi, lo))
    return both.crop((0, 0, 480, H)).tobytes(), both.crop((480, 0, W, H)).tobytes()


class Frame:
    """Fertiges Bild; verhält sich für die Bridge wie ihr numpy-Array."""

    def __init__(self, image):
        self.image = image
        self.wire = to_wire(image)

    def tobytes(self):
        return self.wire[0] + self.wire[1]


def install(renderer):
    """In das Modul `renderer` der Bridge einhängen."""
    table = {}

    def refresh():
        table['map'] = make_remap(themes.current)
    themes.listeners.append(refresh)
    refresh()

    def remap(colour):
        return table['map'](colour)

    class ImageProxy:
        def __getattr__(self, name):
            return getattr(PImage, name)

        @staticmethod
        def new(mode, size, color=0):
            if size == (W, H0):
                size = (W, H)
            return PImage.new(mode, size, remap(color))

    class DrawProxy:
        @staticmethod
        def Draw(image, *_):
            return Draw(image, remap)

    renderer.Image = ImageProxy()
    renderer.ImageDraw = DrawProxy
    for name, size, bold in (('FONT_LG', 14, 0), ('FONT_MD', 11, 0), ('FONT_SM', 9, 0),
                             ('FONT_MD_BOLD', 11, 1), ('FONT_SM_BOLD', 9, 1), ('FONT_LG_BOLD', 14, 1)):
        setattr(renderer, name, Font(getattr(renderer, name), size, bold))

    def finish(image):
        renderer._draw_chord_badge(image)
        return Frame(image)
    renderer._to_push2_frame = finish
    return remap
