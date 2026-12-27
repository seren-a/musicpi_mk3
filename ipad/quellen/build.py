"""Builds MusicPI_Remote.tosc (TouchOSC 2, iPad landscape, 1366 x 1024).

Pages: buehne (stage: pan x depth), mixer, eq, master. All logic is in remote_root.lua, the other
side is src/ui/remote/RemoteControl.cpp. Needs: pip install py2tosc
"""
import math
from pathlib import Path

import py2tosc as t
from py2tosc import AlignH, AlignV, ButtonType, Orientation, Response, Shape

HERE = Path(__file__).parent
W, H, N = 1366, 1024, 16
BG, PANEL, PANEL2, LINE = "#110812", "#1c0f1e", "#2b1930", "#3a2440"
ORCHID, HOT, ROSE, BERRY = "#e07fbd", "#ff4f8f", "#ffcfe0", "#a96fc4"
TXT, DIM, DARK = "#f3e6f0", "#b795b4", "#24101f"

MAIN = (16, 200, 920, 808)
SIDE = (952, 200, 398, 808)
STAGE_BACK, STAGE_FRONT = 130, 712       # y inside MAIN: back wall and front edge
EQ = (16, 200, 920, 520)
SPEC = (16, 200, 920, 320)
CURVE, BANDS = 64, 64

BTN = """function onValueChanged(k)
  if k == 'touch' and self.values.touch then root:notify('btn', self.name) end
end
"""
FAD = """function onValueChanged(k)
  if k == 'x' and self.values.touch then root:notify('fad', self.name)
  elseif k == 'touch' then root:notify(self.values.touch and 'down' or 'up', self.name) end
end
"""
XY = """function onValueChanged(k)
  if k == 'touch' then root:notify(self.values.touch and 'down' or 'up', self.name) end
end
"""


def F(x, y, w, h):
    return (round(x), round(y), round(w), round(h))


def lbl(name, frame, text="", size=14, color=TXT, align=AlignH.LEFT, valign=AlignV.MIDDLE, multi=False):
    c = (t.text if multi else t.label)(frame=F(*frame), text_size=size, text_color=color, text_align_h=align,
                                       text_align_v=valign, background=False, outline=False)
    if name:
        c.name = name
    c.value("text").default = text
    c.set("interactive", False)
    return c


def box(frame, color, name=None, shape=Shape.RECTANGLE, bg=True, outline=False, radius=0.0):
    c = t.box(frame=F(*frame), color=color, shape=shape, background=bg, outline=outline, corner_radius=radius)
    if name:
        c.name = name
    c.set("interactive", False)
    return c


def tap(name, frame):
    return t.button(name=name, frame=F(*frame), color="#ffffff28", background=False, outline=False,
                    button_type=ButtonType.MOMENTARY, script=BTN)


def pill(name, frame, caption, size=17, color=TXT):
    return [box(frame, PANEL2, name=name + "_bg", radius=14), lbl(name + "_lbl", frame, caption, size, color, AlignH.CENTER),
            tap(name, frame)]


def fader(name, frame, color, vertical=False, centered=False, start=0.5):
    f = t.fader(name=name, frame=F(*frame), color=color, orientation=Orientation.NORTH if vertical else Orientation.EAST,
                centered=centered, outline=False, grid=False, response=Response.RELATIVE, corner_radius=8.0, script=FAD)
    f.value("x").default = start
    return f


def control(name, x, y, w, caption, color=ORCHID, h=34, centered=False):
    """Caption left, value right, fader below."""
    return [lbl(name + "_cap", (x, y, w * 0.6, 18), caption, 13, DIM),
            lbl(name + "_txt", (x + w * 0.4, y, w * 0.6, 18), "–", 14, TXT, AlignH.RIGHT),
            fader(name, (x, y + 20, w, h), color, centered=centered)]


def page(name, *controls, visible=False):
    g = t.group(name=name, frame=F(0, 200, W, H - 200), color=BG, background=False, outline=False, visible=visible)
    for c in controls:                      # frames are written in screen coordinates
        f = c.frame
        c.frame = (f.x, f.y - 200, f.w, f.h)
    g.add(*controls)
    return g


def header():
    k = [lbl(None, (16, 12, 262, 52), "✧ seren.a ♡ music pi", 23, ORCHID)]
    for i, (n, c) in enumerate((("pg1", "bühne"), ("pg2", "mixer"), ("pg3", "eq"), ("pg4", "master"))):
        k += pill(n, (284 + i * 100, 12, 94, 52), c)
    k += pill("play", (698, 12, 62, 52), "▶", 20)
    k += pill("rec", (766, 12, 62, 52), "●", 20, HOT)
    k.append(lbl("pos", (832, 12, 78, 52), "1.1", 20, TXT, AlignH.CENTER))
    k += pill("bpm_dn", (912, 12, 44, 52), "–", 22)
    k.append(lbl("bpm", (958, 12, 92, 52), "120.0", 22, TXT, AlignH.CENTER))
    k += pill("bpm_up", (1052, 12, 44, 52), "+", 22)
    for i, c in enumerate(("pads", "synths", "gruppen")):
        k += pill(f"src{i}", (1112 + i * 80, 12, 78, 52), c, 14)
    for i in range(8):
        k += pill(f"grp{i}", (16 + i * 48, 74, 44, 40), "ABCDEFGH"[i], 16)
    k += [lbl("status", (408, 74, 300, 40), "sucht den music pi …", 14, HOT),
          box((716, 82, 300, 9), PANEL2, radius=4), box((716, 95, 300, 9), PANEL2, radius=4),
          box((716, 82, 0, 9), ORCHID, name="mL", radius=4), box((716, 95, 0, 9), ORCHID, name="mR", radius=4),
          box((716, 82, 3, 9), ROSE, name="mLh"), box((716, 95, 3, 9), ROSE, name="mRh"),
          lbl("sum", (1026, 74, 324, 40), "", 15, TXT, AlignH.RIGHT)]
    for i in range(N):
        x, y, w, h = 16 + i * 83.4, 126, 76, 62
        n = f"sel{i + 1}"
        k += [box((x - 3, y - 3, w + 6, h + 6), TXT, name=n + "_ring", bg=False, outline=True, radius=17),
              box((x, y, w, h), PANEL2, name=n + "_bg", radius=15),
              lbl(n + "_num", (x, y + 3, w, 28), str(i + 1), 20, DARK, AlignH.CENTER),
              lbl(n + "_name", (x + 2, y + 32, w - 4, 24), "", 12, DARK, AlignH.CENTER), tap(n, (x, y, w, h))]
    return k


def mix(a, b, f):
    pa, pb = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(pa, pb))


def spread(tt):                              # same picture as the stage page in the DAW
    return MAIN[2] * (0.48 - 0.2 * tt)


def stage():
    x0, y0, w, h = MAIN
    cx, back, front = x0 + w / 2, y0 + STAGE_BACK, y0 + STAGE_FRONT
    k = [box(MAIN, PANEL, radius=18)]
    R, cols = 92, [ROSE, "#ffc2d8", "#ffb0cd", "#ff9cc0", "#ff86b1", "#ff6fa1", HOT, "#e84d96", BERRY]
    for i, c in enumerate(cols):             # the sun behind the back wall
        yy = back - R + i * R / len(cols)
        hh = R / len(cols) - (0 if i < 3 else (i - 2) * 1.1)
        half = math.sqrt(max(0, R * R - (back - yy - hh / 2) ** 2))
        k.append(box((cx - half, yy, 2 * half, max(1.5, hh)), c, radius=1))
    n = 61
    for i in range(n):                       # floor in strips, brighter at the back
        tt = 1 - (i + 0.5) / n
        yy = back + (front - back) * i / n
        s = spread(tt)
        k.append(box((cx - s, yy, 2 * s, (front - back) / n + 1), mix("#1a0d1d", "#4a2350", tt)))
        for side in (-1, 1):
            k.append(box((cx + side * s - 1, yy, 2, (front - back) / n + 1), ORCHID))
        if i % 2 == 0:
            for p in (-0.5, 0.5):
                k.append(box((cx + p * s * 0.88 - 0.5, yy, 1, (front - back) / n), LINE))
    k.append(box((cx - 0.5, back, 1, front - back), "#6b4870"))
    for i in range(5):
        tt = i / 4
        yy, s = front - (front - back) * tt, spread(tt)
        k += [box((cx - s, yy - 1, 2 * s, 2 if i in (0, 4) else 1), ROSE if i in (0, 4) else "#6b4870"),
              lbl(f"m{i}", (cx + s + 8, yy - 10, 70, 20) if i else (cx + s - 62, yy - 24, 56, 20), "", 13, DIM, AlignH.LEFT if i else AlignH.RIGHT)]
    k += [lbl(None, (cx - s_ - 40, front + 6, 80, 20), c, 13, DIM, AlignH.CENTER) for s_, c in
          ((spread(0) * 0.88, "links"), (-spread(0) * 0.88, "rechts"))]
    k += [lbl(None, (cx - 100, front + 58, 200, 24), "du ♡", 20, ROSE, AlignH.CENTER),
          lbl(None, (x0 + 16, y0 + 12, 330, 40), "ziehen: links/rechts = panorama\nvor/zurück = tiefe", 12, DIM, multi=True,
              valign=AlignV.TOP),
          lbl("room_lbl", (x0 + w - 240, y0 + 12, 224, 20), "", 14, DIM, AlignH.RIGHT)]
    for i in range(N, 0, -1):                # 1 lies on top
        g = t.group(name=f"d{i}", frame=F(-300, -300, 150, 150), color=BG, background=False, outline=False, visible=False)
        g.add(box((0, 0, 150, 150), ORCHID, name=f"d{i}_glow", shape=Shape.CIRCLE),
              box((43, 43, 64, 64), TXT, name=f"d{i}_ring", shape=Shape.CIRCLE, bg=False, outline=True),
              box((49, 49, 52, 52), ORCHID, name=f"d{i}_dot", shape=Shape.CIRCLE),
              lbl(f"d{i}_num", (49, 49, 52, 52), str(i), 20, DARK, AlignH.CENTER),
              lbl(f"d{i}_name", (0, 108, 150, 20), "", 14, TXT, AlignH.CENTER))
        k.append(g)
    xy = t.xy(name="stage_xy", frame=F(*MAIN), color=ORCHID, background=False, outline=False, cursor=False, lines=False,
              grid_x=False, grid_y=False, script=XY)
    k.append(xy)
    # selected sound
    x, y, w, h = SIDE
    xi, wi = x + 20, w - 40
    k += [box(SIDE, PANEL, radius=18), box((xi, y + 20, 72, 72), ORCHID, name="det_chip", shape=Shape.CIRCLE),
          lbl("det_num", (xi, y + 20, 72, 72), "", 30, DARK, AlignH.CENTER),
          lbl("det_name", (xi + 88, y + 20, wi - 88, 72), "–", 24, TXT),
          box((xi, y + 108, wi, 12), PANEL2, radius=6), box((xi, y + 108, 0, 12), ORCHID, name="det_lvl", radius=6)]
    for i, c in enumerate(("panorama", "entfernung", "direkt zu raum")):
        k += [lbl(None, (xi + i * wi / 3, y + 134, wi / 3, 18), c, 13, DIM), lbl(f"det_v{i + 1}", (xi + i * wi / 3, y + 152, wi / 3, 34), "–", 21)]
    k += control("s_pan", xi, y + 206, wi, "panorama", ORCHID, 44, centered=True)
    k += control("s_depth", xi, y + 284, wi, "tiefe", BERRY, 44)
    k += control("s_gain", xi, y + 362, wi, "lautstärke", ROSE, 44)
    k += pill("s_mute", (xi, y + 446, wi / 2 - 6, 52), "stumm", 17)
    k += pill("s_solo", (xi + wi / 2 + 6, y + 446, wi / 2 - 6, 52), "solo", 17)
    k += [box((xi, y + 526, wi, 1), LINE), lbl(None, (xi, y + 540, wi, 24), "✧ raum für alle ✧", 16, ORCHID, AlignH.CENTER)]
    k += control("room_size", xi, y + 576, wi, "größe", HOT, 44)
    k += control("room_decay", xi, y + 654, wi, "nachhall", HOT, 44)
    k.append(lbl(None, (xi, y + 748, wi, 40), "doppelt tippen = mitte bzw. 0 dB", 12, DIM, AlignH.CENTER))
    return page("page1", *k, visible=True)


def mixer():
    k = []
    for i in range(N):
        x, y, w, n = 16 + i * 83.4, 200, 77, f"c{i + 1}"
        k += [box((x, y, w, 808), PANEL, name=n + "_bg", radius=14), box((x, y, w, 6), ORCHID, name=n + "_col", radius=3),
              lbl(n + "_name", (x + 2, y + 12, w - 4, 26), "", 13, TXT, AlignH.CENTER),
              fader(n + "_pan", (x + 6, y + 44, w - 12, 40), BERRY, centered=True),
              lbl(n + "_pantxt", (x, y + 86, w, 20), "", 12, DIM, AlignH.CENTER),
              box((x + 58, y + 116, 12, 520), PANEL2, name=n + "_mbg", radius=4),
              box((x + 58, y + 636, 12, 0), ORCHID, name=n + "_lvl", radius=4),
              fader(n + "_gain", (x + 6, y + 116, 46, 520), ORCHID, vertical=True, start=0.75),
              lbl(n + "_db", (x, y + 642, w, 26), "", 14, TXT, AlignH.CENTER)]
        k += pill(n + "_mute", (x + 6, y + 676, w - 12, 56), "M", 18) + pill(n + "_solo", (x + 6, y + 740, w - 12, 56), "S", 18)
    return page("page2", *k)


def eq():
    x0, y0, w, h = EQ
    k = [box(EQ, PANEL, radius=18)]
    for db in (-18, -12, -6, 0, 6, 12, 18):
        yy = y0 + h / 2 - db / 20 * h / 2
        k += [box((x0 + 4, yy, w - 8, 2 if db == 0 else 1), "#6b4870" if db == 0 else LINE), lbl(None, (x0 + 8, yy - 18, 50, 16), f"{db:+d}" if db else "0 dB", 11, DIM)]
    for f, c in ((50, "50"), (100, "100"), (200, "200"), (500, "500"), (1000, "1k"), (2000, "2k"), (5000, "5k"), (10000, "10k")):
        xx = x0 + w * math.log10(f / 20) / 3
        k += [box((xx, y0 + 4, 1, h - 8), LINE), lbl(None, (xx + 4, y0 + h - 22, 50, 18), c, 11, DIM)]
    for i in range(CURVE):
        k.append(box((x0 + i * w / CURVE, y0 + h / 2, w / CURVE - 1, 2), ORCHID, name=f"q{i + 1}", radius=2))
    for i, c in enumerate((ORCHID, HOT, ROSE, BERRY)):
        g = t.group(name=f"h{i + 1}", frame=F(-300, -300, 64, 64), color=BG, background=False, outline=False)
        g.add(box((0, 0, 64, 64), c + "40", shape=Shape.CIRCLE), box((14, 14, 36, 36), c, shape=Shape.CIRCLE),
              box((8, 8, 48, 48), TXT, name=f"h{i + 1}_ring", shape=Shape.CIRCLE, bg=False, outline=True),
              lbl(None, (14, 14, 36, 36), "TmMH"[i] if False else str(i + 1), 17, DARK, AlignH.CENTER))
        k.append(g)
    k.append(t.xy(name="eq_xy", frame=F(*EQ), color=ORCHID, background=False, outline=False, cursor=False, lines=False,
                  grid_x=False, grid_y=False, script=XY))
    bw = (w - 36) / 4
    for i, (c, cap) in enumerate(((ORCHID, "1 · tiefen"), (HOT, "2 · untere mitten"), (ROSE, "3 · obere mitten"), (BERRY, "4 · höhen"))):
        x, y = x0 + i * (bw + 12), y0 + h + 16
        k += [box((x, y, bw, 272), PANEL, name=f"b{i + 1}_bg", radius=16), lbl(None, (x + 14, y + 10, bw - 28, 24), cap, 15, c)]
        k += control(f"e_gain{i + 1}", x + 14, y + 40, bw - 28, "gain", c, 40, centered=True)
        k += control(f"e_freq{i + 1}", x + 14, y + 114, bw - 28, "frequenz", c, 40)
        k += control(f"e_q{i + 1}", x + 14, y + 188, bw - 28, "q", c, 40)
    x, y, w, h = SIDE
    k += [box(SIDE, PANEL, radius=18), box((x + 20, y + 20, 72, 72), ORCHID, name="eq_chip", shape=Shape.CIRCLE),
          lbl("eq_num", (x + 20, y + 20, 72, 72), "", 30, DARK, AlignH.CENTER), lbl("eq_name", (x + 108, y + 20, w - 128, 72), "–", 24, TXT),
          lbl("eq_state", (x + 20, y + 110, w - 40, 60), "", 14, DIM, multi=True, valign=AlignV.TOP)]
    k += pill("eq_flat", (x + 20, y + 180, w - 40, 56), "alles auf 0 dB", 17)
    k.append(lbl(None, (x + 20, y + 260, w - 40, 120), "punkt ziehen: links/rechts = frequenz, hoch/runter = gain.\ndoppelt auf gain tippen = 0 dB.",
                 13, DIM, multi=True, valign=AlignV.TOP))
    return page("page3", *k)


def master():
    x0, y0, w, h = SPEC
    k = [box(SPEC, PANEL, radius=18)]
    for i, db in enumerate((-12, -24, -36, -48, -60)):
        yy = y0 + 12 + (h - 24) * -db / 72
        k += [box((x0 + 4, yy, w - 8, 1), LINE), lbl(None, (x0 + w - 50, yy - 17, 42, 16), str(db), 11, DIM, AlignH.RIGHT)]
    for f, c in ((50, "50"), (100, "100"), (200, "200"), (500, "500"), (1000, "1k"), (2000, "2k"), (5000, "5k"), (10000, "10k")):
        xx = x0 + w * math.log10(f / 20) / 3
        k += [box((xx, y0 + 4, 1, h - 8), LINE), lbl(None, (xx + 4, y0 + 4, 50, 16), c, 11, DIM)]
    for i in range(BANDS):
        k.append(box((x0 + 6 + i * (w - 12) / BANDS, y0 + h - 12, (w - 12) / BANDS - 2, 2), mix(HOT, ROSE, i / BANDS), name=f"s{i + 1}", radius=2))
    x, y, w2, _ = SIDE
    k += [box((x, y, w2, h), PANEL, radius=18)]
    for i, (n, c) in enumerate((("tp", "true peak"), ("pk", "peak"), ("rms", "rms"), ("lm", "LUFS-M"), ("ls", "LUFS-S"), ("lw", "LUFS-W"), ("li", "LUFS-I"), ("lra", "LRA"))):
        xx, yy = x + 18 + (i % 2) * (w2 / 2 - 6), y + 12 + (i // 2) * 58
        k += [lbl(None, (xx, yy, 150, 18), c, 13, DIM), lbl("v_" + n, (xx, yy + 17, 160, 34), "–", 26, TXT)]
    k += pill("lreset", (x + 18, y + 256, w2 - 36, 48), "neu messen", 16)
    bw = (w - 36) / 4
    for b, (cap, c) in enumerate((("tief", BERRY), ("unten", ORCHID), ("oben", HOT), ("hoch", ROSE))):
        xx, yy = x0 + b * (bw + 12), y0 + h + 16
        n = f"mb{b + 1}"
        k += [box((xx, yy, bw, 472), PANEL, name=n + "_bg", radius=16)]
        k += pill(n + "_on", (xx + 12, yy + 12, bw - 24, 42), cap, 16, c)
        k += [lbl(None, (xx + 12, yy + 62, 70, 18), "schwelle", 12, DIM), fader(n + "_thr", (xx + 12, yy + 82, 58, 264), c, vertical=True),
              lbl(n + "_thr_txt", (xx + 4, yy + 350, 76, 20), "", 13, TXT, AlignH.CENTER),
              lbl(None, (xx + bw / 2 - 30, yy + 62, 60, 18), "arbeit", 12, DIM, AlignH.CENTER),
              box((xx + bw / 2 - 11, yy + 82, 22, 264), PANEL2, radius=5), box((xx + bw / 2 - 11, yy + 82, 22, 0), HOT, name=n + "_gr", radius=5),
              lbl(n + "_gr_txt", (xx + bw / 2 - 35, yy + 350, 70, 20), "", 13, HOT, AlignH.CENTER),
              lbl(None, (xx + bw - 72, yy + 62, 62, 18), "makeup", 12, DIM), fader(n + "_mak", (xx + bw - 70, yy + 82, 58, 264), c, vertical=True, centered=True),
              lbl(n + "_mak_txt", (xx + bw - 80, yy + 350, 76, 20), "", 13, TXT, AlignH.CENTER)]
        k += control(n + "_rat", xx + 12, yy + 386, bw - 24, "ratio", c, 44)
    y1 = y + h + 16
    k += [box((x, y1, w2, 472), PANEL, radius=16)]
    hw = (w2 - 48) / 2
    k += pill("co_on", (x + 16, y1 + 12, hw, 42), "farbe", 16, ORCHID) + pill("li_on", (x + 32 + hw, y1 + 12, hw, 42), "limiter", 16, HOT)
    for j, (n, c) in enumerate((("co", ORCHID), ("li", HOT))):
        xx = x + 16 + j * (hw + 16)
        k += [box((xx, y1 + 66, hw, 14), PANEL2, radius=5), box((xx, y1 + 66, 0, 14), c, name=n + "_gr", radius=5),
              lbl(n + "_gr_txt", (xx, y1 + 82, hw, 20), "", 13, TXT, AlignH.CENTER)]
    for i, (n, cap) in enumerate((("co_thr", "schwelle"), ("co_drv", "drive"), ("co_mix", "mix"))):
        k += control(n, x + 16, y1 + 110 + i * 80, hw, cap, ORCHID, 44)
    for i, (n, cap) in enumerate((("li_gain", "gain"), ("li_ceil", "ceiling"), ("li_rel", "release"))):
        k += control(n, x + 32 + hw, y1 + 110 + i * 80, hw, cap, HOT, 44)
    k += pill("mb_on", (x + 16, y1 + 360, hw, 42), "multiband", 16, BERRY)
    k += control("ma_gain", x + 16, y1 + 408, w2 - 32, "master-fader", ROSE, 40)
    return page("page4", *k)


def build():
    doc = t.Document.new(frame=(0, 0, W, H), color=BG, background=True, outline=False)
    doc.root.name = "MusicPI Remote"
    doc.root.script = (HERE / "remote_root.lua").read_text(encoding="utf-8")
    doc.root.add(*header(), stage(), mixer(), eq(), master())
    return doc


if __name__ == "__main__":
    doc = build()
    for issue in doc.validate():
        print("ISSUE:", issue)
    names = [c.get("name") for c in doc.walk() if c.get("name")]
    assert len(names) == len(set(names)), {n for n in names if names.count(n) > 1}
    doc.save(HERE / "MusicPI_Remote.tosc")
    print("saved", sum(1 for _ in doc.walk()), "controls,", (HERE / "MusicPI_Remote.tosc").stat().st_size, "bytes")
