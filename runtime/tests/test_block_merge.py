"""runtime/lib/block-merge.sh keeps the Permanence block when the block file's path holds a backslash
(v1.13.1). awk read backslashes in a `-v` value as escapes, so on Windows (D:\\a\\_temp\\...) the second
install run wrote an empty block and dropped both markers. A folder name with backslashes stands in
for the Windows path here. Standard library only; a scratch folder."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[2] / "runtime" / "lib" / "block-merge.sh"


class BackslashPath(unittest.TestCase):
    def test_a_refresh_keeps_the_block_when_its_path_has_backslashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(os.path.realpath(tmp)) / "D:\\a\\_temp"
            folder.mkdir()
            src = folder / "block.md"
            src.write_text("<!-- perma:begin -->\nthe block\n<!-- perma:end -->\n")
            dst = Path(tmp) / "CLAUDE.md"
            dst.write_text("my own text\n")
            for _ in range(2):   # the first run adds the block, the second refreshes it in place
                p = subprocess.run(["bash", "-c", f'. "{LIB}" && _perma_block_merge "$1" "$2"', "_", str(dst), str(src)],
                                   capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                self.assertEqual(p.stderr, "")
            self.assertEqual(dst.read_text(), "<!-- perma:begin -->\nthe block\n<!-- perma:end -->\n\nmy own text\n")



BLOCK = "<!-- perma:begin -->\nthe block\n<!-- perma:end -->\n"


class SymlinkedTarget(unittest.TestCase):
    """Review S-13: an owner who keeps CLAUDE.md (or AGENTS.md, GEMINI.md) as a link into a dotfiles
    folder keeps the link. The block is written through it, into the file it points to, and that file
    keeps its mode. Before, a rename replaced the link with a plain file (mode 644), and the dotfiles
    copy stopped getting the block, with no message."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(self.tmp.name))
        self.src = root / "block.md"
        self.src.write_text(BLOCK)
        self.dotfiles = root / "dotfiles"
        self.dotfiles.mkdir()
        self.real = self.dotfiles / "CLAUDE.md"
        self.dst = root / "home" / "CLAUDE.md"
        self.dst.parent.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def merge(self):
        p = subprocess.run(["bash", "-c", f'. "{LIB}" && _perma_block_merge "$1" "$2"', "_",
                            str(self.dst), str(self.src)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse(Path(str(self.dst) + ".tmp").exists(), "a .tmp file was left behind")

    def assert_link_kept(self):
        self.assertTrue(self.dst.is_symlink(), "the link was replaced by a plain file")
        self.assertEqual(os.readlink(self.dst), str(self.real))

    def test_the_first_run_writes_the_block_through_the_link_and_keeps_the_mode(self):
        self.real.write_text("my own text\n")
        self.real.chmod(0o600)
        self.dst.symlink_to(self.real)
        self.merge()
        self.assert_link_kept()
        self.assertEqual(self.real.read_text(), BLOCK + "\nmy own text\n")
        self.assertEqual(self.real.stat().st_mode & 0o777, 0o600)

    def test_a_refresh_writes_the_block_through_the_link_and_keeps_the_mode(self):
        self.real.write_text("<!-- perma:begin -->\nan old block\n<!-- perma:end -->\n\nmy own text\n")
        self.real.chmod(0o600)
        self.dst.symlink_to(self.real)
        self.merge()
        self.assert_link_kept()
        self.assertEqual(self.real.read_text(), BLOCK + "\nmy own text\n")
        self.assertEqual(self.real.stat().st_mode & 0o777, 0o600)

    def test_a_link_whose_file_does_not_exist_yet_keeps_the_link_and_the_file_is_made(self):
        self.dst.symlink_to(self.real)
        self.merge()
        self.assert_link_kept()
        self.assertEqual(self.real.read_text(), BLOCK + "\n")

    def test_a_link_into_a_missing_folder_is_left_as_it_is_with_a_warning(self):
        gone = self.dotfiles / "not-there" / "CLAUDE.md"
        self.dst.symlink_to(gone)
        p = subprocess.run(["bash", "-c", f'. "{LIB}" && _perma_block_merge "$1" "$2"', "_",
                            str(self.dst), str(self.src)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("WARN", p.stdout)
        self.assertTrue(self.dst.is_symlink())
        self.assertEqual(os.readlink(self.dst), str(gone))
        self.assertFalse(Path(str(self.dst) + ".tmp").exists(), "a .tmp file was left behind")

    def test_a_link_that_cannot_be_written_is_named_for_the_installs_final_summary(self):
        # PR #59 review: install.sh repeats each file named in PERMA_ATTENTION_FILE at the end of its log.
        self.dst.symlink_to(self.dotfiles / "not-there" / "CLAUDE.md")
        attention = Path(self.tmp.name) / "attention"
        attention.write_text("")
        p = subprocess.run(["bash", "-c", f'. "{LIB}" && _perma_block_merge "$1" "$2"', "_",
                            str(self.dst), str(self.src)], capture_output=True, text=True,
                           env=dict(os.environ, PERMA_ATTENTION_FILE=str(attention)))
        self.assertEqual(p.returncode, 1)
        self.assertEqual(attention.read_text(), f"{self.dst}\n")

    def test_a_plain_file_is_still_updated(self):
        # Control: a plain file is renamed into place, as before.
        self.dst.write_text("my own text\n")
        self.merge()
        self.assertFalse(self.dst.is_symlink())
        self.assertEqual(self.dst.read_text(), BLOCK + "\nmy own text\n")


class StrayEndMarker(unittest.TestCase):
    """Review S-16: a file with a perma:end marker and no perma:begin got the block on the first merge,
    and so held one begin and two end markers, which every later merge refused."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(self.tmp.name))
        self.src, self.dst, self.attention = root / "block.md", root / "home" / "CLAUDE.md", root / "attention"
        self.src.write_text(BLOCK)
        self.dst.parent.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def merge(self, before):
        self.dst.write_bytes(before)
        self.attention.write_text("")
        return subprocess.run(["bash", "-c", f'. "{LIB}" && _perma_block_merge "$1" "$2"', "_", str(self.dst),
                               str(self.src)], capture_output=True, text=True,
                              env=dict(os.environ, PERMA_ATTENTION_FILE=str(self.attention)))

    def assert_refused(self, before, begins, ends):
        p = self.merge(before)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(p.stderr, "")
        self.assertIn(f"WARN — {self.dst} has {begins} perma:begin marker(s) and {ends} perma:end marker(s); "
                      "expected exactly one matched pair. Left COMPLETELY UNTOUCHED", p.stdout)
        self.assertEqual(self.dst.read_bytes(), before)
        self.assertEqual([f.name for f in self.dst.parent.iterdir()], ["CLAUDE.md"])
        self.assertEqual(self.attention.read_text(), f"{self.dst}\n")

    def test_a_stray_end_marker_is_refused_at_the_first_merge(self):
        self.assert_refused(b"my own text\n<!-- perma:end -->\nmore\xff\r\nno last newline", 0, 1)
        self.assert_refused(b"<!-- perma:end -->\n<!-- perma:end -->\n", 0, 2)

    def test_a_begin_marker_with_no_end_is_refused_as_before(self):
        self.assert_refused(b"<!-- perma:begin -->\nmy own text\n", 1, 0)

    def test_a_matched_pair_and_no_marker_are_merged_as_before(self):
        for before in (b"my own text\n", b"<!-- perma:begin -->\nold\n<!-- perma:end -->\n\nmy own text\n"):
            p = self.merge(before)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertEqual(self.dst.read_text(), BLOCK + "\nmy own text\n")
            self.assertEqual(self.attention.read_text(), "")


if __name__ == "__main__":
    unittest.main()
