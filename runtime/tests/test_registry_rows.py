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

    def run_raw(self, script, *args):
        """The bytes the script wrote. run_script reads text, and text mode turns "\\r\\n" into "\\n"."""
        p = subprocess.run(["bash", str(RUNTIME / script), *args], capture_output=True, env=self.env)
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

    # The first review of W11 (F1, F2, F3): what the loop's condition and the leading-bar rule must keep.
    def answers(self):
        """What the three readers say of the ghost row: its stream, its path, and --check's list."""
        return (self.run_script("resolve-stream.sh", f"{self.work}/ghost"),
                self.run_script("resolve-path.sh", "acme/ghost"),
                self.run_script("list-streams.sh", "--check"))

    def test_an_empty_line_does_not_end_the_read(self):
        # The template's registry has empty lines above its table; an owner may leave one between rows.
        ticks = f"| {self.work}/ticks | acme/ticks | below the empty lines above the table |"
        ghost = f"| {self.work}/ghost | acme/ghost | below an empty line between rows |"
        for end in ("\n", ""):
            with self.subTest(end=end):
                (self.perma / "_meta" / "REGISTRY.md").write_bytes(
                    ("# REGISTRY\n\nWhich workspace belongs to which stream.\n\n" + self.HEAD
                     + ticks + "\n\n" + ghost + end).encode())
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks"), "acme/ticks\n")
                self.assertEqual(self.run_script("resolve-path.sh", "acme/ticks"), f"{self.work}/ticks\n")
                self.assertEqual(self.answers(), ("acme/ghost\n", f"{self.work}/ghost\n", "acme/ghost\n"))

    def test_the_last_row_is_read_in_every_shape_a_row_may_have(self):
        # Indented, with no closing bar, or with a carriage return after it: each is a row when a newline
        # follows it, so it is one with no newline too. The carriage return never reaches the output:
        # the outputs are compared as bytes, since text mode would hide a carriage return before a newline.
        cells = f"| {self.work}/ghost | acme/ghost"
        shapes = {"indented": "  " + cells + " | note |",
                  "indented with a tab": "\t" + cells + " | note |",
                  "no closing bar": cells,
                  "a carriage return after it": cells + " | note |\r",
                  "no closing bar, then a carriage return": cells + "\r"}
        for end in ("\n", ""):
            for how, row in shapes.items():
                with self.subTest(end=end, last_row=how):
                    self.write_registry(row, end=end)
                    self.assertEqual((self.run_raw("resolve-stream.sh", f"{self.work}/ghost"),
                                      self.run_raw("resolve-path.sh", "acme/ghost"),
                                      self.run_raw("list-streams.sh", "--check")),
                                     (b"acme/ghost\n", f"{self.work}/ghost\n".encode(), b"acme/ghost\n"))

    def test_a_line_of_only_spaces_does_not_end_the_read(self):
        # Like an empty line, a line that holds only spaces or a tab is not a row and not the end.
        ticks = f"| {self.work}/ticks | acme/ticks | above the blank line |"
        ghost = f"| {self.work}/ghost | acme/ghost | below the blank line |"
        for end in ("\n", ""):
            for how, blank in (("spaces", "   "), ("one space", " "), ("a tab", "\t")):
                with self.subTest(end=end, blank_line=how):
                    self.write_registry(ticks, blank, ghost, end=end)
                    self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks"), "acme/ticks\n")
                    self.assertEqual(self.run_script("resolve-path.sh", "acme/ticks"), f"{self.work}/ticks\n")
                    self.assertEqual(self.answers(), ("acme/ghost\n", f"{self.work}/ghost\n", "acme/ghost\n"))

    def test_a_line_with_no_leading_bar_is_not_a_row_though_a_path_follows_a_bar(self):
        # Only the leading-bar rule passes this line over: its second cell is a path that exists, and
        # its third would be the stream. In the middle of the file, and as its last line.
        prose = f"see | {self.work}/ticks | acme/none | prose, not a row"
        ghost = f"| {self.work}/ghost | acme/ghost | the only row |"
        for where, lines, end in (("in the middle", (prose, ghost), "\n"), ("last", (ghost, prose), "\n"),
                                  ("last, no final newline", (ghost, prose), "")):
            with self.subTest(line=where):
                self.write_registry(*lines, end=end)
                self.assertEqual(self.run_script("resolve-stream.sh", f"{self.work}/ticks"), "")
                self.assertEqual(self.run_script("resolve-path.sh", "acme/none"), "")
                self.assertEqual(self.answers(), ("acme/ghost\n", f"{self.work}/ghost\n", "acme/ghost\n"))

    # A row whose stream cell names nothing (review 2026-12-24, S-15): it won by length and hid the valid
    # row of a parent folder, so the subfolder read as not registered.
    EMPTY_CELLS = {"nothing": "|", "spaces": "|   |", "a tab": "|\t|", "two backticks": "|``|",
                   "backticks and spaces": "| ` ` |", "no stream cell at all": "",
                   "a carriage return only": "|\r"}

    def assert_streams(self, expected):
        got = {folder: self.run_script("resolve-stream.sh", f"{self.work}/{folder}") for folder in expected}
        self.assertEqual(got, {folder: stream and stream + "\n" for folder, stream in expected.items()})

    def test_a_row_with_an_empty_stream_cell_never_hides_a_row_that_names_one(self):
        parent = f"| {self.work}/ticks | acme/ticks | the project |"
        deeper = f"| {self.work}/ticks/sub/deep | acme/ghost | a project inside the subfolder |"
        for how, cell in self.EMPTY_CELLS.items():
            empty = f"| {self.work}/ticks/sub {cell}"
            for order in ((empty, parent, deeper), (parent, empty, deeper), (deeper, parent, empty)):
                for end in ("\n", ""):
                    with self.subTest(cell=how, empty_row=order.index(empty) + 1, end=end):
                        self.write_registry(*order, end=end)
                        self.assert_streams({"ticks": "acme/ticks", "ticks/sub": "acme/ticks",
                                             "ticks/sub/x": "acme/ticks", "ticks/sub/deep/x": "acme/ghost",
                                             "ghost": ""})

    def test_an_empty_row_for_the_same_folder_does_not_hide_the_one_that_names_a_stream(self):
        named = f"| {self.work}/ticks | acme/ticks | the project |"
        empty = f"| {self.work}/ticks | | the same folder |"
        for rows in ((empty, named), (named, empty)):
            with self.subTest(first=rows[0]):
                self.write_registry(*rows, end="\n")
                self.assert_streams({"ticks": "acme/ticks", "ticks/sub": "acme/ticks"})

    def test_with_no_row_that_names_a_stream_the_answer_is_empty(self):
        for how, cell in self.EMPTY_CELLS.items():
            with self.subTest(cell=how):
                self.write_registry(f"| {self.work}/ticks {cell}", end="\n")
                self.assert_streams({"ticks": "", "ticks/sub": ""})

    def test_perma_meta_in_the_cell_keeps_a_subfolder_out_of_its_parents_project(self):
        self.write_registry(f"| {self.work}/ticks | acme/ticks | the project |",
                            f"| {self.work}/ticks/sub | perma-meta | not part of it |", end="\n")
        self.assert_streams({"ticks/other": "acme/ticks", "ticks/sub/x": "perma-meta"})


if __name__ == "__main__":
    unittest.main()
