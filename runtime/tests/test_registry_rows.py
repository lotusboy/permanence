"""Registry rows that used to fail with no signal (review 2026-12-04, S-24).

- A path or stream cell written in backticks, as Markdown invites: the path resolved to nothing, and
  the stream came back with its backticks. Now backticks are stripped from both cells, in every
  registry reader (resolve-stream.sh, resolve-path.sh, list-streams.sh).
- A row naming a stream with no folder: both session hooks told the session to read files that do
  not exist. Now they say the folder is missing.
Not covered: a row whose letter case differs from the working folder still matches nothing.
Standard library only. A scratch Permanence; the real scripts run against it through PERMA_DIR."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"


class RegistryRows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(self.tmp.name))
        self.perma, self.work = base / "permanence", base / "work"
        (self.perma / "_meta").mkdir(parents=True)
        (self.perma / "runtime").mkdir()
        for f in ("resolve-stream.sh", "resolve-path.sh", "list-streams.sh"):
            os.symlink(RUNTIME / f, self.perma / "runtime" / f)
        for ws in ("ticks", "ghost"):
            (self.work / ws).mkdir(parents=True)
        (self.perma / "acme" / "ticks").mkdir(parents=True)
        (self.perma / "acme" / "ticks" / "PROJECT.md").write_text("# p\n")
        (self.perma / "_meta" / "REGISTRY.md").write_text(
            "| workspace | stream | note |\n|---|---|---|\n"
            f"| `{self.work}/ticks` | `acme/ticks` | both cells in backticks |\n"
            f"| {self.work}/ghost | acme/ghost | no such stream folder |\n")
        self.env = {"HOME": str(base / "home"), "PATH": os.environ["PATH"], "PERMA_DIR": str(self.perma)}

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, script, *args, stdin=None, cwd=None):
        p = subprocess.run(["bash", str(RUNTIME / script), *args], input=stdin, capture_output=True,
                           text=True, env=self.env, cwd=cwd)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def test_backticked_cells_resolve(self):
        self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks"), "acme/ticks\n")
        self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks/sub"), "acme/ticks\n")
        self.assertEqual(self.run_script("resolve-path.sh", "acme/ticks"), f"{self.work}/ticks\n")
        self.assertNotIn("`", self.run_script("list-streams.sh", "--check"))

    def test_a_missing_stream_folder_is_said_not_read(self):
        ghost = str(self.work / "ghost")
        start = self.run_script("session-start.sh", stdin=json.dumps({"cwd": ghost}), cwd=ghost)
        self.assertIn("acme/ghost", start)
        self.assertIn("has no folder", start)
        self.assertNotIn("read the stream's operational files now", start)
        load = self.run_script("session-load.sh", stdin=json.dumps({"cwd": ghost}), cwd=ghost)
        self.assertIn("has no folder", load)
        self.assertNotIn("Before answering, read its current context now", load)

    def test_a_present_stream_folder_still_loads(self):
        ticks = str(self.work / "ticks")
        start = self.run_script("session-start.sh", stdin=json.dumps({"cwd": ticks}), cwd=ticks)
        self.assertIn("Registered stream for this workspace: acme/ticks", start)
        self.assertIn("read the stream's operational files now", start)
        load = self.run_script("session-load.sh", stdin=json.dumps({"cwd": ticks}), cwd=ticks)
        self.assertIn("Before answering, read its current context now", load)


if __name__ == "__main__":
    unittest.main()
