import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT/"orchestrator", self.tmp/"orchestrator")
    def run_tool(self, *args):
        return subprocess.run([sys.executable, str(self.tmp/"orchestrator"/"progress.py"), *args],
                              capture_output=True, text=True)
    def test_update_and_render(self):
        r = self.run_tool("update", "requirements", "100", "approved", "done")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("overall 15.0%", r.stdout)
        dash = (self.tmp/"dashboard.html").read_text(encoding="utf-8")
        self.assertIn("Overall — 15.0%", dash)
        self.assertIn("requirements — 100%", dash)
        state = json.loads((self.tmp/"orchestrator"/"state.json").read_text())
        self.assertEqual(state["tracks"]["requirements"]["status"], "done")
    def test_unknown_track_rejected(self):
        self.assertEqual(self.run_tool("update", "nope", "10", "x", "active").returncode, 2)
if __name__ == "__main__":
    unittest.main()
