"""Pictures of the layout in its present state (py2tosc draws, Chromium takes the photo)."""
import copy, os, re
import py2tosc
from svgfix import fix_svg

def picture(view, file, chrome='/usr/bin/google-chrome'):
    from playwright.sync_api import sync_playwright
    doc = py2tosc.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'MusicPI_Remote.tosc'))
    col = lambda c: '#%02x%02x%02x%02x' % tuple(round(max(0, min(1, c[k])) * 255) for k in 'rgba')
    for i, c in enumerate(doc.walk()):
        n = c.get('name')
        if not n:
            if c.control_type.value in ('LABEL', 'TEXT'): c.name = f'_l{i}'
            continue
        m = view.c[n]
        if m is None: continue
        c.set('visible', bool(m['visible']))
        if m['color']: c.color = col(m['color'])
        if m['textColor']: c.set('textColor', col(m['textColor']))
        f = m['frame']; c.frame = (f['x'], f['y'], f['w'], f['h'])
        if c.control_type.value in ('LABEL', 'TEXT'): c.value('text').default = m['values']['text'] or c.value('text').default
        elif c.control_type.value == 'FADER': c.value('x').default = m['values']['x']
    def bars(c):                                  # Regler als Balken in ihrer Farbe
        for k in list(c.children):
            if k.control_type.value == 'FADER' and k.get('visible', True):
                x0, y0, w, h = k.frame; v, up = k.value('x').default, h > w
                r = lambda f, a, q=k.color: py2tosc.box(frame=f, color=col(dict(r=q.r, g=q.g, b=q.b, a=1))[:7] + a, outline=False, corner_radius=8.0)
                at = c.children.index(k)
                full = r((x0, y0, w, h), '40'); fill = r((x0, y0 + h * (1 - v), w, h * v) if up else (x0, y0, w * v, h), 'd0')
                c.children[at:at + 1] = [full] + ([fill] if v > 0.01 else [])
            else: bars(k)
    def strip(c):
        c.children[:] = [k for k in c.children if k.get('visible', True) and k.control_type.value not in ('BUTTON', 'XY')]
        for k in c.children: strip(k)
    strip(doc.root); bars(doc.root)
    svg = fix_svg(py2tosc.to_svg(doc, clip=True), doc)
    css = '.p2t-box .p2t-shape{fill-opacity:1} .p2t-group .p2t-group > .p2t-shape{fill:none} .p2t-box .p2t-shape.p2t-outlined{fill:none}'
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome, args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1366, 'height': 1024})
        pg.set_content(f"<style>{css}</style><body style='margin:0;background:#000'>{svg}</body>")
        pg.screenshot(path=file); b.close()
