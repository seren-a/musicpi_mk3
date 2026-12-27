"""Loads the built layout into the TouchOSC mock (from seren-a's TouchOSC tools)."""
import importlib, os, sys
import py2tosc

class View:
    def __init__(self, tosc, lua_version=None):
        lua = importlib.import_module("lupa." + (lua_version or os.environ.get("LUA", "lua51")))
        self.doc = py2tosc.load(tosc)
        self.L = lua.LuaRuntime(unpack_returned_tuples=True); self.g = self.L.globals()
        self.L.execute(open(os.path.join(os.path.dirname(__file__), 'tosc_mock.lua')).read())
        self.L.execute("""function sendMIDI(m, conns) local b = {} for i = 1, #m do b[i] = m[i] end
          sent[#sent+1] = {kind='midi', bytes=b} end""")
        for c in self.doc.walk():
            n = c.get("name")
            if n:
                f = c.frame
                self.g.makeControl(n, c.control_type.value, f.x, f.y, f.w, f.h, c.get("visible", True))
        # real TouchOSC: restricted globals (strict sandbox), callbacks the script doesn't define are optional
        for cb in ("init", "update", "onReceiveMIDI", "onReceiveNotify", "onReceiveOSC"):
            self.L.execute(f"function {cb}() end")
        self.L.execute(open(os.path.join(os.path.dirname(__file__), 'tosc_strict.lua')).read())
        self.L.execute(self.doc.root.get("script"))
        self.c = self.g.controls
        self.L.execute("init()")
        self.tick()
    def run(self, code): return self.L.execute(code)
    def tick(self, ms=16, n=1):
        for _ in range(n): self.run(f"clock = clock + {ms}; update()")
    def osc(self, path, *args):
        t = ",".join("{tag='s',value=%s}" % repr(a) if isinstance(a, str) else "{tag='f',value=%r}" % a for a in args)
        self.run(f"onReceiveOSC({{{path!r}, {{{t}}}}}, {{true}})")
    def sent(self):
        out = [(m.path, list(m.args.values())) for m in self.g.sent.values() if m.kind == 'osc']
        self.run("sent = {}"); return out
    def text(self, n): return self.c[n]['values']['text']
    # fingers
    def button(self, n): self.run(f"onReceiveNotify('btn','{n}')")
    def down(self, n, x=None, y=None):
        self.c[n]['values']['touch'] = True
        if x is not None: self.c[n]['values']['x'] = x
        if y is not None: self.c[n]['values']['y'] = y
        self.run(f"onReceiveNotify('down','{n}')")
    def move(self, n, x, y=None):
        self.c[n]['values']['x'] = x
        if y is not None: self.c[n]['values']['y'] = y
        else: self.run(f"onReceiveNotify('fad','{n}')")
    def up(self, n):
        self.c[n]['values']['touch'] = False; self.run(f"onReceiveNotify('up','{n}')")
