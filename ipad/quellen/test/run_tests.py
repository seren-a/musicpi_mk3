"""Checks of the layout script without a MusicPI. LUA=lua51|lua54 python3 test/run_tests.py"""
import os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from view_harness import View
TOSC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'MusicPI_Remote.tosc')
bad = 0
def ok(what, cond, more=''):
    global bad
    if not cond: bad += 1; print('FAIL', what, more)
def near(a, b, e=0.02): return abs(a - b) <= e

def fresh(n=4, source=0):
    v = View(TOSC); v.tick(16); v.sent()
    v.osc('/st/list', n, source, 0, 0, 5)
    v.osc('/st/names', *[f'Klang {i + 1}' for i in range(n)])
    v.osc('/st/pan', *[-0.6, 0.0, 0.6, 0.9][:n]); v.osc('/st/gain', *[0.0] * n)
    v.osc('/st/flags', *[4] * n); v.osc('/st/depth', *[0.0, 50.0, 80.0, 20.0][:n])
    v.osc('/st/room', 40.0, 1.2, 14.0, 1.0, 4.0, 7.0, 10.0, 13.0)
    v.osc('/st/eq', 0); v.osc('/st/master', *[1.0] * 37); v.osc('/st/mastergain', -3.0)
    v.osc('/st/transport', 0, 0, 120.0, '1.1'); v.tick(16); v.sent()
    return v
def at(pan, depth):
    t = depth / 100; return 0.5 + pan * (0.48 - 0.2 * t) * 0.88, 1 - (712 - 582 * t) / 808
def paths(s): return [p for p, _ in s]

# names are unique, so a script never talks to the wrong control
v = View(TOSC)
names = [c.get('name') for c in v.doc.walk() if c.get('name') and c.control_type.value not in ('GROUP',)]
twice = [n for n, k in collections.Counter(names).items() if k > 1 and not n.startswith('_') and n not in ('label', 'box', 'text')]
ok('unique names', not twice, twice[:5])
v.tick(16); s = v.sent()
ok('says hello first', any(p == '/hello' and a[0] == 9001 and a[1] == 1 for p, a in s), s)
ok('looking', 'sucht' in v.text('status'))

v = fresh()
ok('connected', 'verbunden' in v.text('status'), v.text('status'))
ok('names', v.text('sel2_name') == 'Klang 2')
v.tick(4000); ok('lost connection is shown', 'sucht' in v.text('status'))
s = [a for p, a in v.sent() if p == '/hello']; ok('asks again', s and s[-1][1] in (0, 1), s)

# stage: tap selects and moves nothing, drag moves by the same amount
v = fresh(); x, y = at(0, 50); v.down('stage_xy', x + .01, y); v.tick(16); v.tick(16); s = v.sent()
ok('tap selects', ('/select', [1]) in [(p, [int(q) for q in a]) for p, a in s], s); ok('tap does not move', '/ch/pan' not in paths(s))
x2, y2 = at(0.5, 90); v.move('stage_xy', x2 + .01, y2); v.tick(16); s = dict(v.sent())
ok('pan', '/ch/pan' in s and s['/ch/pan'][0] == 1 and near(s['/ch/pan'][1], .5, .06), s)
ok('depth', '/ch/depth' in s and near(s['/ch/depth'][1], 90, 1), s)
v.osc('/st/pan', 0.0, 0.0, 0.0, 0.0); v.tick(16); ok('old echo is ignored', 'R' in v.text('s_pan_txt'), v.text('s_pan_txt'))
v.move('stage_xy', 5.0, 9.0); v.tick(16); s = dict(v.sent()); ok('stays inside', s['/ch/pan'][1] <= 1 and s['/ch/depth'][1] <= 100, s)
v.up('stage_xy'); v.tick(600); v.osc('/st/pan', 0.0, -0.4, 0.0, 0.0); v.tick(16); ok('echo returns', v.text('s_pan_txt') == 'L 40', v.text('s_pan_txt'))
v = fresh(source=2); x, y = at(0, 0); v.down('stage_xy', x, y); v.tick(16); v.tick(16); v.move('stage_xy', x + .1, y + .3); v.tick(16)
ok('groups have no depth', '/ch/depth' not in paths(v.sent()))
v = fresh(0); v.down('stage_xy', .5, .5); v.tick(16); v.move('stage_xy', .6, .6); v.tick(16); v.up('stage_xy')
v.down('s_pan'); v.move('s_pan', .8); v.up('s_pan'); v.button('s_mute'); v.button('sel3'); v.button('c2_solo')
ok('empty project sends nothing', not [p for p in paths(v.sent()) if p.startswith('/ch')])

# faders, double tap
v = fresh(); v.down('s_gain'); v.move('s_gain', 1.0); s = v.sent(); ok('gain top', near(dict(s)['/ch/gain'][1], 6), s)
v.move('s_gain', 0.0); ok('gain bottom', dict(v.sent())['/ch/gain'][1] == -100); v.up('s_gain')
v.down('s_gain'); s = dict(v.sent()); ok('double tap', s.get('/ch/gain', [0, 9])[1] == 0, s)
v.move('s_gain', 0.1); ok('finger still down after double tap', not v.sent()); v.up('s_gain')
v.tick(1000); v.down('s_gain'); v.move('s_gain', .5); ok('fader works again', '/ch/gain' in paths(v.sent())); v.up('s_gain')

# mute, sources, groups, transport
v = fresh(); v.button('s_mute'); ok('mute', v.sent() == [('/ch/mute', [0, 1])]); v.button('s_mute'); ok('unmute', v.sent() == [('/ch/mute', [0, 0])])
v.button('src2'); ok('source', ('/source', [2]) in v.sent()); v.button('grp2'); ok('group', '/group' in paths(v.sent()))
v = fresh(); v.button('bpm_up'); ok('tempo', v.sent() == [('/tempo', [121])]); v.button('play'); ok('play', paths(v.sent()) == ['/play'])

# pages, EQ, master
v = fresh()
for i, p in ((2, 1), (3, 2), (4, 3), (1, 0)):
    v.button(f'pg{i}'); v.tick(16); ok('page', ('/page', [p]) in v.sent())
    ok('one page visible', [bool(v.c[f'page{k}']['visible']) for k in range(1, 5)] == [k == i for k in range(1, 5)])
v.button('pg3'); v.osc('/st/eq', 1, 80., 400., 3000., 9000., 0., 0., 0., 0., .5, .5, .5, .5); v.osc('/st/eqcurve', *[3.0] * 64); v.tick(16); v.sent()
import math; x = math.log(400 / 20) / math.log(1000)
v.down('eq_xy', x, .5); v.tick(16); v.tick(16); ok('eq tap moves nothing', not [p for p in paths(v.sent()) if p.startswith('/eq')])
v.move('eq_xy', x, .75); v.tick(16); s = dict(v.sent()); ok('eq drag', near(s['/eq/gain'][1], 10, .1) and s['/eq/gain'][0] == 1 and near(s['/eq/freq'][1], 400, 3), s); v.up('eq_xy')
v.button('pg4'); v.tick(16); v.sent(); v.button('li_on'); ok('limiter off', v.sent() == [('/master/set', [33, 0])])
v.down('li_ceil'); v.move('li_ceil', .5); ok('ceiling', v.sent()[-1] == ('/master/set', [35, -6])); v.up('li_ceil')
v.osc('/st/meters', *[-9.0] * 23); v.osc('/st/spectrum', *[-30.0] * 64); v.tick(16); ok('meters', v.text('v_ls') == '-9.0', v.text('v_ls'))

# odd or short messages must not stop the script
for p in ('/st/list', '/st/names', '/st/pan', '/st/gain', '/st/flags', '/st/depth', '/st/level', '/st/room', '/st/eq', '/st/eqcurve', '/st/master',
          '/st/mastergain', '/st/transport', '/st/info', '/st/meters', '/st/spectrum', '/what'):
    for pg in (1, 2, 3, 4):
        v = fresh(); v.button(f'pg{pg}')
        try: v.osc(p); v.tick(16); v.osc(p, 1); v.tick(16)
        except Exception as e: ok(f'short {p} on page {pg}', False, str(e).splitlines()[0])
print('problems:', bad); sys.exit(bool(bad))
