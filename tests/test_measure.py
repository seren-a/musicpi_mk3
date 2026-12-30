"""python3 tests/test_measure.py: the unattended measuring, with a pretend DAW."""
import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.join(HERE, "../store/musicpi.py")
sys.path.insert(0, os.path.join(HERE, "../store"))
import measure

DAW = """#!/usr/bin/env python3
import json, os, sys, time
def say(x): print("MEASURE " + json.dumps(x), flush=True)
what = sys.argv[2]
kinds = dict(good="synth", dear="effect", crash="synth", hang="effect", mute="synth", awake="effect", none="synth", page="page")
if what == "list": print("something else"); [say(dict(id=k, name=k.capitalize(), kind=v)) for k, v in kinds.items()]; sys.exit()
open(os.environ["HOME"] + "/asked", "a").write(what + "\\n")
if what == "crash": os.abort()
if what == "hang": time.sleep(60)
if what == "none": sys.exit(0)
if what == "page": say(dict(id=what, name="Page", kind="page", draw_ms=14, draw_worst_ms=20)); sys.exit()
t = lambda v: dict(mean=v, high=v * 1.2, worst=v * 1.5)
r = dict(id=what, name=what.capitalize(), kind=kinds[what], idle=t(1), after=t(9 if what == "awake" else .1), peak_db=-120 if what == "mute" else -6, ram_mb=3, realtime=True)
if r["kind"] == "synth": r.update(one=t(2), four=t(4), eight=t(8))
else: r["music"] = t(50 if what == "dear" else 10)
say(r)
"""


class Measure(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.home = self.t.name
        with open(self.home + "/daw", "w") as f: f.write(DAW)
        os.chmod(self.home + "/daw", 0o755)
    def tearDown(self): self.t.cleanup()
    def run_it(self, *a):
        env = dict(os.environ, HOME=self.home, MUSICPI_ROOT=self.home + "/r", MUSICPI_TEST="1", MUSICPI_DAW=self.home + "/daw", MUSICPI_MEASURE_LIMIT="2", XDG_RUNTIME_DIR=self.home)
        return subprocess.run([sys.executable, PROGRAM, "measure", *a], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    def asked(self):
        try: return open(self.home + "/asked").read().split()
        except OSError: return []

    def test_goes_through_everything_and_on_from_there(self):
        r = self.run_it(); self.assertEqual(r.returncode, 0, r.stderr)
        data = json.load(open(self.home + "/maschinepi/measure/results.json"))["results"]
        grades = {k: measure.grade(v) for k, v in data.items()}
        self.assertEqual(grades, dict(good="good", dear="too much", crash="broken", hang="broken", mute="good", awake="good", none="broken", page="heavy"))
        self.assertIn("SIGABRT", data["crash"]["wrong"]); self.assertEqual(data["hang"]["wrong"], "hangs")
        self.assertIn("kein Ton", measure.remarks(data["mute"])[0]); self.assertIn("rechnet in der Stille weiter", measure.remarks(data["awake"]))
        page = open(self.home + "/maschinepi/measure/report.html").read()
        self.assertIn('<head><meta charset="UTF-8">', page)
        for x in ("stürzt ab", "hängt", "Was sich an der DAW", "Dear"): self.assertIn(x, page)
        n = len(self.asked()); self.run_it(); self.assertEqual(len(self.asked()), n, "nothing twice")
        self.run_it("dear"); self.assertEqual(self.asked()[n:], ["dear"])
        self.run_it("--again"); self.assertEqual(len(self.asked()), 2 * n + 1)
    def test_an_older_daw_says_so(self):
        with open(self.home + "/daw", "w") as f: f.write("#!/bin/sh\necho hello\n")
        r = self.run_it(); self.assertNotEqual(r.returncode, 0); self.assertIn("update daw", r.stdout + r.stderr)


class Program(unittest.TestCase):
    def test_what_the_terminal_calls_can_be_started(self):
        """The terminal starts musicpi.py itself, so it has to stay executable through every update."""
        import tarfile
        catalog = json.load(open(os.path.join(HERE, "../catalog.json")))["plugins"]
        with tarfile.open(os.path.join(HERE, "..", next(p["url"] for p in catalog if p["id"] == "store"))) as t:
            self.assertTrue(t.getmember("store/musicpi.py").mode & 0o111)
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, MUSICPI_ROOT=home + "/r", MUSICPI_TEST="1")
            here = home + "/r"; shutil.copytree(os.path.join(HERE, "../store"), here); os.makedirs(home + "/new/store/bin")
            os.chmod(here + "/musicpi.py", 0o755)
            shutil.copy(here + "/musicpi.py", home + "/new/store/musicpi.py"); os.chmod(home + "/new/store/musicpi.py", 0o644)
            code = f"import sys; sys.path.insert(0, {here!r}); import musicpi; musicpi.fresh_bridge = lambda: None; musicpi.app(dict(id='store', version='9', source='x'), {home + '/new'!r})"
            r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([here + "/musicpi.py", "measure", "--help"], env=env, capture_output=True, text=True); self.assertIn("one at a time", r.stdout, r.stderr)


if __name__ == "__main__": unittest.main()
