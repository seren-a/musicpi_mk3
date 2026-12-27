"""Was an der MK3 anders ist als an der Push 2: Tasten, 4x4-Pads, Skalen, Akkorde."""
import socket
import threading
import time
import traceback

import chords

from . import netmidi, themes, ui

# Nummern der zusätzlichen Cubase-Befehle; Reihenfolge wie im Cubase-Skript ab 42
JS = {name: 42 + i for i, name in enumerate((
    'quantize', 'undo_quantize', 'iterative', 'copy', 'paste', 'split', 'reverse_audio',
    'reverse_midi', 'zero', 'mixer', 'next_quantize', 'auto_quantize', 'transpose_up',
    'transpose_down', 'zoom_full', 'add_audio', 'add_instrument', 'add_sampler', 'add_drum',
    'add_midi', 'add_group', 'add_fx', 'add_marker'))}

MENUS = {
    'edit': ('EDIT EVENTS', [
        ('Copy', 'js', JS['copy']), ('Paste', 'js', JS['paste']), ('Duplicate', 'js', 7),
        ('Repeat', 'js', 8), ('Split', 'js', JS['split']), ('Delete', 'cc', 76),
        ('Undo', 'cc', 54), ('Redo', 'cc', 55),
    ], [
        ('Quantize', 'js', JS['quantize']), ('Iterative Q', 'js', JS['iterative']),
        ('Undo Q', 'js', JS['undo_quantize']), ('Auto Q', 'js', JS['auto_quantize']),
        ('Rev. MIDI', 'js', JS['reverse_midi']), ('Rev. Audio', 'js', JS['reverse_audio']),
        ('Bounce', 'js', 6), ('Render', 'js', 3),
    ]),
    'addtrack': ('ADD TRACK', [
        ('Audio', 'js', JS['add_audio']), ('Instrument', 'js', JS['add_instrument']),
        ('Sampler', 'js', JS['add_sampler']), ('Drum', 'js', JS['add_drum']),
        ('MIDI', 'js', JS['add_midi']), ('Group', 'js', JS['add_group']),
        ('FX Channel', 'js', JS['add_fx']), ('Marker', 'js', JS['add_marker']),
    ], []),
}
CHORDS = [('Off', (0,)), ('Triad', (0, 2, 4)), ('7th', (0, 2, 4, 6)), ('9th', (0, 2, 4, 6, 8))]
QUICK_SCALES = ('Major', 'Minor', 'Dorian', 'Mixolydian', 'Lydian', 'Phrygian', 'Harmonic Minor', 'Chromatic')
# Cursor/Navigation, CC-Nummern aus NAV_PAD_MAP der Bridge
CURSOR_LEFT, CURSOR_RIGHT, MARKER_PREV, MARKER_NEXT, TRACK_PREV, TRACK_NEXT = 32, 33, 36, 37, 73, 126
NUDGE_LEFT, NUDGE_RIGHT = 59, 108
PAGE_BUTTONS = {'MIXER', 'CHANNEL', 'PLUG-IN', 'BROWSE', 'SAMPLING', 'MACRO', 'SETTINGS', 'SCENE',
                'EVENTS', 'FILE', 'NOTES', 'VOLUME', 'ARRANGER'}
MODE_BUTTON = {'channel_strip': 'CHANNEL', 'inserts': 'PLUG-IN', 'browser': 'BROWSE', 'sends': 'SAMPLING',
               'pan': 'SAMPLING', 'device': 'MACRO', 'setup': 'SETTINGS', 'xy': 'SCENE', 'midicc': 'NOTES',
               'controlroom': 'VOLUME', 'volume': 'MIXER', 'track': 'MIXER'}


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except OSError:
        return ''
    finally:
        s.close()


def chord_notes(note, intervals, root, shape):
    """Akkord aus Terzen der gewählten Skala über `note`."""
    if len(shape) == 1:
        return [note]
    if len(intervals) == 12 or not intervals or (note - root) % 12 not in intervals:
        steps = {2: 4, 4: 7, 6: 10, 8: 14}      # chromatisch: Dur-Akkorde
        return [n for n in (note + steps.get(s, 0) for s in shape) if n <= 127]
    if len(intervals) < 7:                      # Pentatonik u. ä.: jeder zweite Ton
        pass
    degree = intervals.index((note - root) % 12)
    base = note - intervals[degree]
    out = []
    for s in shape:
        octave, idx = divmod(degree + s, len(intervals))
        n = base + 12 * octave + intervals[idx]
        if n <= 127:
            out.append(n)
    return out


class Extras:
    def __init__(self, push, controller, modules, on_menu):
        self.push, self.ctrl, self.on_menu = push, controller, on_menu
        self.state, self.link, self.grid = controller.state, controller.nuendo_link, controller.pad_grid
        self.pc, self.renderer, self.pad_module = modules
        self.page = None            # 'scale', 'drums', 'theme' liegen über der Mixerseite
        self.hits = []
        self.draw_error = None
        self.chord = 0
        self.sounding = {}
        self.menu_press = 0
        self.ip = local_ip()
        push.controller = controller
        push.hook = self.hook
        push.led_override = self.leds
        push.pad_colours = self.pad_colours
        self.pc.EXPAND_MENUS.update(MENUS)      # gemeinsames dict von state/renderer/controller
        self._patch_grid()
        self._patch_notes()
        self._patch_render()

    # ── 16 Pads statt 64 ──
    def _patch_grid(self):
        grid, module = self.grid, self.pad_module
        module.LAYOUT_CYCLE[:] = [module.LAYOUT_64, module.LAYOUT_DRUM]

        def scale_map():
            intervals = grid.scale_intervals
            base = grid.root_note + grid.octave * 12
            for row in range(8):
                for col in range(8):
                    step = (7 - row) * 4 + col        # vier Töne je Reihe, fortlaufend
                    octave, degree = divmod(step, len(intervals))
                    grid.note_map[row][col] = max(0, min(127, base + octave * 12 + intervals[degree]))
        grid._update_scale_note_map = scale_map

        def note_range():
            notes = [n for r in grid.note_map[4:] for n in r[:4] if n >= 0]
            return f'{module.midi_note_name(min(notes))}-{module.midi_note_name(max(notes))}' if notes else ''
        grid.note_range_label = note_range
        grid._update_note_map()

    def _patch_notes(self):
        on, off = self.link.send_note_on, self.link.send_note_off

        def note_on(note, velocity=100):
            grid = self.grid
            shape = CHORDS[self.chord][1] if not grid.drum_mode else (0,)
            notes = chord_notes(note, grid.scale_intervals, grid.root_note, shape)
            self.sounding[note] = notes
            self.hits = self.hits[-47:] + [(note, velocity)]
            for n in notes:
                on(n, velocity)

        def note_off(note):
            for n in self.sounding.pop(note, [note]):
                if not any(n in other for other in self.sounding.values()):
                    off(n)
        self.link.send_note_on, self.link.send_note_off = note_on, note_off

    # ── Displays ──
    def _patch_render(self):
        r = self.renderer
        original = r.render_frame

        def render(state, pad_grid=None, cr_state=None):
            try:
                r._update_chord(pad_grid, state)
                frame = self.draw(state, cr_state)
                self.draw_error = None
            except Exception as error:
                if repr(error) != self.draw_error:       # jede Störung nur einmal melden
                    self.draw_error = repr(error)
                    traceback.print_exc()
                frame = None
            return frame or original(state, pad_grid, cr_state)
        r.render_frame = render

    def draw(self, st, cr):
        """Passende Seite zeichnen; None = Seite der Bridge (Setup, XY-Pad, Accent)."""
        r, track = self.renderer, st.selected_track
        if self.page == 'theme':
            return ui.theme_page()
        if not st.nuendo_connected:
            self.ip = self.ip or local_ip()
            return ui.waiting(netmidi.hub.connected, self.ip)
        if st.expand_menu:
            return ui.menu(self.pc.EXPAND_MENUS[st.expand_menu], track, st.expand_menu)
        if st.nav_active and st.master_held:
            return ui.navigation()
        if st.accent_held:
            return None
        if self.page == 'scale':
            return ui.scales(st, self.grid, self.pad_module, CHORDS[self.chord][0], self.chord_label(),
                             QUICK_SCALES, track)
        if self.page == 'drums':
            return ui.drums(self.grid, self.pad_module, self.hits, track, self.ctrl.note_repeat.enabled)
        mode = st.mode
        if mode in ('volume', 'pan'):
            return ui.mixer(st, mode == 'pan')
        if mode == 'inserts':
            return ui.insert_params(st) if st.insert_params_mode else ui.inserts(st)
        if mode == 'channel_strip':
            if st.cs_page == 'overview':
                return ui.strip_overview(st)
            cells, pills = self.strip_layout(st)
            if st.cs_page == 'eq':
                return ui.eq(st, r, pills)
            return ui.strip_module(st, cells, pills, self.pc._VARIANT_DA_ENC_SETUP)
        if mode == 'controlroom':
            return ui.control_room(st, cr, r.CR_PAGES, r.CR_PAGE_NAMES, r._cr_value_to_db)
        if mode == 'midicc':
            return ui.midi_cc(st, r.CC_NAMES)
        simple = {'sends': ui.sends, 'device': ui.quick, 'track': ui.channel, 'browser': ui.browser}.get(mode)
        return simple(st) if simple else None

    def chord_label(self):
        notes = sorted({n for group in list(self.sounding.values()) for n in group})
        return chords.chord_name(notes, False) if len(notes) > 1 else ''

    def strip_layout(self, st):
        """Belegung der Strip-Seiten von der Bridge ablesen.

        Welcher Parameter bei welcher Modulvariante auf welchem Regler liegt, steht in
        ihrer Zeichenfunktion. Sie läuft hier ohne Bild mit, wir merken uns die Texte.
        Nebenbei setzt sie die Zustände, nach denen die Bridge die GROUP-LEDs schaltet.
        """
        r = self.renderer
        cells, pills = [['', ''] for _ in range(8)], [('', False)] * 8

        class Listener:
            def text(self, xy, text, **_):
                x, y = xy
                if y in (50, 78) and 0 <= x < 960:       # Name bzw. Wert in der Zelle
                    cells[int(x // 120)][y == 78] = text

            def textbbox(self, xy, text, **_):
                return (0, 0, len(text) * 6, 10)

            def __getattr__(self, _):
                return lambda *a, **k: None

        def pill(draw, x, top, width, height, label, on, **_):
            pills[x // 120] = ('Edit window' if label == 'Edit' else label, bool(on))
        saved = r.ImageDraw, r._draw_footer_pill, r._to_push2_frame

        class Proxy:
            Draw = staticmethod(lambda image: Listener())
        r.ImageDraw, r._draw_footer_pill, r._to_push2_frame = Proxy, pill, lambda image: None
        try:
            r._render_channel_strip_screen(st)
        finally:
            r.ImageDraw, r._draw_footer_pill, r._to_push2_frame = saved
        return cells, pills

    # ── Tasten ──
    def js(self, name_or_index):
        self.link.send_expand_command(JS.get(name_or_index, name_or_index))

    def pulse(self, cc):
        self.link.send_cc(cc, 127)
        time.sleep(0.02)
        self.link.send_cc(cc, 0)

    def menu(self, name):
        self.state.expand_menu = None if self.state.expand_menu == name else name
        self.ctrl._update_lower_row_leds()
        self.ctrl._update_upper_row_leds()

    def layout(self, name):
        self.ctrl._exit_nav(refresh_pads=False)
        self.grid.note_layout = name
        self.grid._update_note_map()
        self.ctrl._update_pad_colors()

    def strip(self, mode):
        self.state.touchstrip_mode = mode
        self.push.strip_level = 0.0
        self.ctrl._configure_touchstrip_mode()
        self.ctrl._refresh_touchstrip_leds()

    def set_scale(self, name):
        self.grid.set_scale(self.pad_module.SCALE_NAMES.index(name))
        self.ctrl._update_pad_colors()

    def hook(self, name, value):
        """True = hier erledigt, False = normale Weitergabe an die Bridge."""
        st, m = self.state, self.pad_module
        shift = self.push.shift
        pressed = bool(value)

        if name == 'SETTINGS' and (shift or self.menu_press):
            self.menu_press = time.monotonic() if pressed else 0
            if pressed:
                threading.Thread(target=self._menu_timer, args=(self.menu_press,), daemon=True).start()
            return True

        if name.startswith('SHIFT PAD '):
            self.shift_pad(int(name[10:]))
            return True

        if name == 'WHEEL':
            if shift:
                return False                    # Wert unter der Maus
            for _ in range(min(4, abs(value))):
                self.link.send_nav_command(CURSOR_RIGHT if value > 0 else CURSOR_LEFT)
            return True

        if name.startswith('KNOB ') and self.page:
            return True
        if self.page and name.startswith('DISPLAY ') and not st.expand_menu:
            i = int(name[-1]) - 1
            if pressed and self.page == 'scale':
                self.set_scale(QUICK_SCALES[i])
            elif pressed and self.page == 'theme':
                themes.use(themes.NAMES[i], save=True)
            return True
        if name.startswith('GROUP ') and shift and self.ctrl.note_repeat.enabled:
            self.push._cc(36 + ord(name[-1]) - 65, 127 if pressed else 0)
            return True
        if name.startswith('GROUP ') and self.page and not st.expand_menu:
            return True                         # sonst würde man unsichtbar Spuren stumm schalten
        if name == 'MIXER' and not shift:       # hat mit CHANNEL eine eigene Nachbartaste, also nicht umschalten
            if pressed:
                self.page = None
                st.expand_menu = None
                self.ctrl._set_mode('volume')
            return True
        if pressed and name in PAGE_BUTTONS:
            self.page = None

        action = {
            'STOP': lambda: self.link.send_cc(51, 127),
            'RESTART': None if shift else lambda: self.js('zero'),
            'CHANNEL': self.channel,
            'EVENTS': lambda: self.menu('edit'),
            'FILE': lambda: self.menu('addtrack'),
            'PAD MODE': lambda: self.drum_page(),
            'KEYBOARD': self.keyboard,
            'VARIATION': lambda: setattr(self, 'page', None if self.page == 'theme' else 'theme'),
            'CHORDS': self.next_chord,
            'PITCH': lambda: self.strip('pitchbend'),
            'MOD': lambda: self.strip('modwheel'),
            'PERFORM': lambda: self.strip('volume'),
            'NOTES': self.midi_cc,
            'MASTER PUSH': lambda: self.link.send_expand_command(5),
            'MASTER LEFT': lambda: self.link.send_nav_command(MARKER_PREV),
            'MASTER RIGHT': lambda: self.link.send_nav_command(MARKER_NEXT),
            'MASTER UP': lambda: self.up_down(True),
            'MASTER DOWN': lambda: self.up_down(False),
        }.get(name, False)
        if action is False or action is None:
            return False
        if pressed:
            action()
        return True

    def _menu_timer(self, started):
        time.sleep(1.5)
        if self.menu_press == started:
            self.on_menu()

    def channel(self):
        self.state.expand_menu = None
        if self.state.mode == 'channel_strip' and self.state.cs_page == 'overview':
            return
        self.ctrl._set_cs_page('overview')
        self.ctrl._set_mode('channel_strip')

    def keyboard(self):
        if self.grid.drum_mode or self.state.nav_active or self.state.mode == 'xy':
            if self.state.mode == 'xy':
                self.ctrl._set_mode('volume')
            self.layout(self.pad_module.LAYOUT_64)
            self.page = 'scale'
        else:
            self.page = None if self.page == 'scale' else 'scale'
        self.state.expand_menu = None

    def drum_page(self):
        self.state.expand_menu = None
        if self.grid.drum_mode and self.page == 'drums':
            self.page = None
            return
        if self.state.mode == 'xy':
            self.ctrl._set_mode('volume')
        self.layout(self.pad_module.LAYOUT_DRUM)
        self.page = 'drums'

    def next_chord(self):
        if self.grid.drum_mode:
            self.layout(self.pad_module.LAYOUT_64)
        self.chord = (self.chord + 1) % len(CHORDS)
        self.page = 'scale'

    def midi_cc(self):
        st = self.state
        st.shift_held = True
        self.ctrl._handle_button_press('Note')
        st.shift_held = False

    def up_down(self, up):
        if self.state.mode == 'sends':
            self.push.press('Up' if up else 'Down', True)
        else:
            self.link.send_nav_command(TRACK_PREV if up else TRACK_NEXT)

    def shift_pad(self, pad):
        """SHIFT + Pad: möglichst wie auf der MK3 aufgedruckt."""
        octave = {15: self.grid.octave_down, 16: self.grid.octave_up}
        if pad in octave:
            octave[pad]()
            self.ctrl._update_pad_colors()
            return
        {1: lambda: self.link.send_cc(54, 127), 3: lambda: self.link.send_cc(54, 127),
         2: lambda: self.link.send_cc(55, 127), 4: lambda: self.link.send_cc(55, 127),
         5: lambda: self.js('quantize'), 6: lambda: self.js('iterative'),
         7: lambda: self.link.send_nav_command(NUDGE_LEFT), 8: lambda: self.link.send_nav_command(NUDGE_RIGHT),
         9: lambda: self.pulse(76), 11: lambda: self.js('copy'), 12: lambda: self.js('paste'),
         13: lambda: self.js('transpose_down'), 14: lambda: self.js('transpose_up'),
         }.get(pad, lambda: None)()

    def knob(self, index, ticks):
        """Regler auf der Skalen-Seite."""
        step = self.ctrl._enc_steps(f'scale_{index}', ticks, 8)
        if not step:
            return
        g = self.grid
        if index == 0:
            g.set_root(g.root_note + step)
        elif index == 1:
            g.set_scale(g.scale_index + step)
        elif index == 2:
            (g.octave_up if step > 0 else g.octave_down)()
        elif index == 3:
            self.chord = max(0, min(len(CHORDS) - 1, self.chord + step))
        self.ctrl._update_pad_colors()

    @staticmethod
    def pad_colours():
        """Pads wie im Display: Grundton = accent, Skala = Rahmenfarbe, gedrückt = hot."""
        t = themes.current
        return {45: t['accent'], 116: t['accent'], 122: t['line'], 21: t['hot'], 117: themes.mix(t['line'], (0, 0, 0), .8)}

    def leds(self):
        st, g = self.state, self.grid
        on, dim, off = (255,) * 3, (40,) * 3, (0, 0, 0)
        lamp = lambda active: on if active else dim
        out = {n: lamp(False) for n in ('STOP', 'RESTART', 'CHORDS', 'FILE', 'EVENTS', 'NOTES')}
        out.update({n: off for n in ('SWING', 'TEMPO', 'LOCK', 'FOLLOW', 'STEP')})
        for name in ('MIXER', 'CHANNEL', 'PLUG-IN', 'BROWSE', 'MACRO', 'SETTINGS', 'SCENE', 'VOLUME'):
            out[name] = lamp(not self.page and MODE_BUTTON.get(st.mode) == name)
        accent = themes.current['accent']
        out['SAMPLING'] = accent if not self.page and MODE_BUTTON.get(st.mode) == 'SAMPLING' else themes.mix(accent, (0, 0, 0), .75)
        out['NOTES'] = lamp(st.mode == 'midicc')
        out['EVENTS'], out['FILE'] = lamp(st.expand_menu == 'edit'), lamp(st.expand_menu == 'addtrack')
        out['KEYBOARD'], out['PAD MODE'] = lamp(self.page == 'scale'), lamp(self.page == 'drums')
        out['CHORDS'] = lamp(self.chord and not g.drum_mode)
        out['RESTART'] = lamp(getattr(st, 'cycle_active', False))
        out['SHIFT'] = lamp(self.push.shift)
        for name, mode in (('PITCH', 'pitchbend'), ('MOD', 'modwheel'), ('PERFORM', 'volume')):
            out[name] = lamp(st.touchstrip_mode == mode)
        for name in ('MASTER UP', 'MASTER LEFT', 'MASTER RIGHT', 'MASTER DOWN'):
            out[name] = themes.mix(accent, (0, 0, 0), .5)
        out['VARIATION'] = lamp(self.page == 'theme')
        if self.page and not st.expand_menu:
            for i in range(8):
                out[f'GROUP {"ABCDEFGH"[i]}'] = off
                out[f'DISPLAY {i + 1}'] = {
                    'scale': lamp(g.scale_name == QUICK_SCALES[i]),
                    'theme': lamp(themes.NAMES[i] == themes.current['name'])}.get(self.page, off)
        return out
