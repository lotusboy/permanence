"""Review S-25: each stream's events cursor is a count of outbox lines already shown. When the outbox
was cleared (removed, or emptied) and a new event arrived, the outbox held fewer lines than the cursor,
so nothing was delivered until it grew past the old count. Now a cursor larger than the outbox starts
again from the top. An empty outbox also used to count as "0<newline>0", which no comparison could read.
Both listeners share the cursor, so both are checked. Standard library only. A scratch Permanence; the
real scripts run against it through PERMA_DIR."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"
STREAM = "work/bakehouse"


def event(n, message):
    return json.dumps({"id": str(n), "ts": "t", "source": "home/other", "target": STREAM, "message": message}) + "\n"


class EventsCursor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(self.tmp.name))
        self.perma = base / "permanence"
        (self.perma / "_meta").mkdir(parents=True)
        (self.perma / "runtime").mkdir()
        os.symlink(RUNTIME / "resolve-stream.sh", self.perma / "runtime" / "resolve-stream.sh")
        self.project = base / "workspaces" / "bakehouse"
        self.project.mkdir(parents=True)
        (self.perma / "_meta" / "REGISTRY.md").write_text(
            "| workspace | stream | note |\n|---|---|---|\n"
            f"| {self.project} | {STREAM} | a project |\n")
        self.outbox = self.perma / "_meta" / "events.jsonl"
        self.env = {"HOME": str(base / "home"), "PATH": os.environ["PATH"], "PERMA_DIR": str(self.perma),
                    "CLAUDE_CWD": str(self.project)}

    def tearDown(self):
        self.tmp.cleanup()

    def listen(self, script):
        p = subprocess.run(["bash", str(RUNTIME / script)], input=json.dumps({"cwd": str(self.project)}),
                           capture_output=True, text=True, env=self.env, cwd=self.project)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, "")
        return p.stdout

    def test_after_the_outbox_is_cleared_the_next_event_is_delivered(self):
        for script in ("events-listen.sh", "stop-listen.sh"):
            for clear in ("remove", "empty"):
                with self.subTest(script=script, clear=clear):
                    for f in (self.perma / "_meta").glob(".events-seen/*"):
                        f.unlink()
                    self.outbox.write_text(event(1, "one") + event(2, "two") + event(3, "three"))
                    self.assertIn("three", self.listen(script))          # cursor now 3
                    if clear == "remove":
                        self.outbox.unlink()
                    else:
                        self.outbox.write_text("")
                        self.assertNotIn("•", self.listen(script))       # an empty outbox: nothing, no error
                    self.outbox.write_text(event(4, "after the clear"))
                    self.assertIn("after the clear", self.listen(script))
                    self.assertNotIn("after the clear", self.listen(script))   # shown once only


if __name__ == "__main__":
    unittest.main()
