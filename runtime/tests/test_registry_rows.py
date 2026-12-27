"""Registry rows that used to fail with no signal (review 2026-12-04, S-24).

- A path or stream cell written in backticks, as Markdown invites: the path resolved to nothing, and
  the stream came back with its backticks. Now backticks are stripped from both cells, in every
  registry reader (resolve-stream.sh, resolve-path.sh, list-streams.sh).
- A row naming a stream with no folder: both session hooks told the session to read files that do
  not exist. Now they say the folder is missing.
Not covered: a row whose letter case differs from the working folder still matches nothing.

And a last row with no newline after it (review 2026-12-24, S-5): the three readers never saw it, so the
project registered last read as not registered. Now each row is read the same way whatever ends the file.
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

    # A registry whose last row has no newline after it (S-5). "\n" is there as the control: each
    # answer must be the same for both endings.
    HEAD = "| workspace | stream | note |\n|---|---|---|\n"

    def write_registry(self, *lines, end):
        (self.perma / "_meta" / "REGISTRY.md").write_bytes((self.HEAD + "\n".join(lines) + end).encode())

    def last_rows(self):
        """Ways to write the ghost row, the last one in the file: plain, and as Markdown invites."""
        return {"plain": f"| {self.work}/ghost | acme/ghost | the row added last |",
                "backticks and a trailing slash": f"| `{self.work}/ghost/` | `acme/ghost` | the row added last |"}

    def test_the_last_row_gives_its_stream_with_no_final_newline(self):
        for end in ("\n", ""):
            for how, row in self.last_rows().items():
                with self.subTest(end=end, row=how):
                    self.write_registry(row, end=end)
                    self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ghost"), "acme/ghost\n")
                    self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ghost/sub"),
                                     "acme/ghost\n")
                    self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks"), "")

    def test_the_last_row_gives_its_path_with_no_final_newline(self):
        for end in ("\n", ""):
            with self.subTest(end=end):
                self.write_registry(self.last_rows()["plain"], end=end)
                self.assertEqual(self.run_script("resolve-path.sh", "acme/ghost"), f"{self.work}/ghost\n")
                self.assertEqual(self.run_script("resolve-path.sh", "acme/ticks"), "")
                # Two rows for one stream: both paths, in the file's order, the last row's included.
                self.write_registry(f"| {self.work}/ticks | acme/ghost | an earlier row, same stream |",
                                    self.last_rows()["plain"], end=end)
                self.assertEqual(self.run_script("resolve-path.sh", "acme/ghost"),
                                 f"{self.work}/ticks\n{self.work}/ghost\n")

    def test_earlier_rows_keep_their_answers_and_the_longest_path_still_wins(self):
        ticks = f"| `{self.work}/ticks` | `acme/ticks` | an earlier row |"
        ghost = f"| {self.work}/ghost | acme/ghost | an earlier row |"
        deep = f"| {self.work}/ticks/deep | acme/deep | a longer path under ticks |"
        for end in ("\n", ""):
            with self.subTest(end=end, last="the longer path"):
                self.write_registry(ticks, ghost, deep, end=end)
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks"), "acme/ticks\n")
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks/other"), "acme/ticks\n")
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ghost"), "acme/ghost\n")
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks/deep/x"), "acme/deep\n")
                self.assertEqual(self.run_script("resolve-path.sh", "acme/ticks"), f"{self.work}/ticks\n")
                self.assertEqual(self.run_script("resolve-path.sh", "acme/ghost"), f"{self.work}/ghost\n")
                self.assertEqual(self.run_script("resolve-path.sh", "acme/deep"), f"{self.work}/ticks/deep\n")
            with self.subTest(end=end, last="the shorter path"):
                # The last row matches too, but it is not the longest: being last gives it no weight.
                self.write_registry(deep, ghost, ticks, end=end)
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks/deep/x"), "acme/deep\n")
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks/other"), "acme/ticks\n")
                self.assertEqual(self.run_script("resolve-path.sh", "acme/ticks"), f"{self.work}/ticks\n")

    def test_a_last_line_that_is_not_a_row_is_still_passed_over(self):
        ghost = f"| {self.work}/ghost | acme/ghost | the only row |"
        not_rows = {"no leading bar": f"{self.work}/ticks | acme/none | not a row",
                    "first cell is not a path": "| ticks | acme/none | not a row |",
                    "spaces only": "   ",
                    "a carriage return only": "\r"}
        for end in ("\n", ""):
            for how, line in not_rows.items():
                with self.subTest(end=end, last_line=how):
                    self.write_registry(ghost, line, end=end)
                    self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ghost"), "acme/ghost\n")
                    self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks"), "")
                    self.assertEqual(self.run_script("resolve-path.sh", "acme/ghost"), f"{self.work}/ghost\n")
                    self.assertEqual(self.run_script("resolve-path.sh", "acme/none"), "")
                    self.assertEqual(self.run_script("list-streams.sh", "--check"), "acme/ghost\n")


if __name__ == "__main__":
    unittest.main()
