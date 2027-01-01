"""runtime/lib/block-merge.sh keeps the Permanence block when the block file's path holds a backslash
(v1.13.1). awk read backslashes in a `-v` value as escapes, so on Windows (D:\\a\\_temp\\...) the second
install run wrote an empty block and dropped both markers. A folder name with backslashes stands in
for the Windows path here. Standard library only; a scratch folder."""
import os
import shutil
import signal
import socket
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


@unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipe here")
class NoFileAtTheName(unittest.TestCase):
    """W27: a named pipe or a device at the backup's name, or as the target itself. A pipe held the merge for ever,
    /dev/null took the backup and kept nothing, and a pipe as the target was replaced without a word."""
    FIRST, AGAIN = "my own text\n", "<!-- perma:begin -->\nold\n<!-- perma:end -->\n\nmy own text\n"

    def scratch(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(os.path.realpath(tmp.name))
        (root / "block.md").write_text(BLOCK)
        (root / "home").mkdir()
        return root, root / "home" / "CLAUDE.md", root / "home" / "CLAUDE.md.perma-bak"

    def merge(self, root, dst, env=None):
        """With a limit on time and on a file's size, for the whole process group: a pipe holds the cp, not bash."""
        p = subprocess.Popen(["bash", "-c", f'ulimit -f 1024; . "{LIB}" && _perma_block_merge "$1" "$2"', "_", str(dst),
                              str(root / "block.md")], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, start_new_session=True, env=env)
        try:
            out = p.communicate(timeout=10)[0]
            return out, p.returncode
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            self.fail("the merge did not end")

    def at(self, kind, path, root):
        """Put something at the path."""
        if kind == "pipe":
            os.mkfifo(path)
        elif kind == "link to a pipe":
            os.mkfifo(root / "pipe")
            path.symlink_to(root / "pipe")
        elif kind == "link to /dev/null":
            path.symlink_to("/dev/null")
        elif kind == "pipe in a folder":
            path.mkdir()
            os.mkfifo(path / "CLAUDE.md")
        elif kind == "socket":
            here = os.getcwd()
            os.chdir(path.parent)                              # a socket's whole path may not be long
            try:
                with socket.socket(socket.AF_UNIX) as s:
                    s.bind(path.name)
            finally:
                os.chdir(here)
        elif kind == "link to no file yet":
            path.symlink_to(root / "later")
        elif kind == "link into no folder":
            path.symlink_to(root / "gone" / "later")
        elif kind == "link to itself":
            path.symlink_to(path.name)

    def things(self, root):
        """Every name under the folder, with its kind, its number and what a link holds."""
        return sorted((str(p), p.lstat().st_mode, p.lstat().st_ino, os.readlink(p) if p.is_symlink() else "")
                      for p in root.rglob("*"))

    def refused_backup(self, kinds):
        for kind in kinds:
            said = set()
            for text in (self.FIRST, self.AGAIN):
                with self.subTest(kind, text=text[:5]):
                    root, dst, bak = self.scratch()
                    dst.write_text(text)
                    self.at(kind, bak, root)
                    before = self.things(root)
                    out, rc = self.merge(root, dst)
                    self.assertEqual((rc, dst.read_text()), (1, text), out)
                    self.assertEqual(self.things(root), before)            # no private copy, and the same things
                    for words in ("WARN", "could not be backed up", "permission", "full disk", f"what stands at {bak} "):
                        self.assertIn(words, out)
                    said.add(out[out.index("WARN"):].replace(str(root), ""))
            self.assertEqual(len(said), 1, said)                           # one text, with a block and without

    def test_what_cannot_hold_a_backup_is_refused_at_once(self):
        self.refused_backup(("pipe", "link to a pipe", "pipe in a folder", "link to /dev/null"))

    def test_a_target_that_cannot_hold_a_text_is_left_as_it_is(self):
        for kind in ("pipe", "link to a pipe", "link to /dev/null", "socket"):
            with self.subTest(kind):
                root, dst, _ = self.scratch()
                self.at(kind, dst, root)
                before = self.things(root)
                out, rc = self.merge(root, dst)
                self.assertEqual(rc, 1, out)
                self.assertRegex(out, r"WARN — .*/CLAUDE\.md is neither a file nor a folder")
                self.assertEqual(self.things(root), before)

    def test_what_was_refused_before_still_is(self):
        """Passes at v1.17.33 too, but for the words on a full disk."""
        self.refused_backup(("link into no folder", "link to itself", "socket"))

    def test_a_link_to_a_file_that_is_not_there_yet_still_holds_the_backup(self):
        """Or the merge is refused: the system's cp decides, at v1.17.33 too. macOS's cp writes through such a link, and
        GNU cp does not. The stand-in refuses as GNU cp does, so the refusal is run on every system."""
        for text, cp_refuses in ((t, r) for t in (self.FIRST, self.AGAIN) for r in (False, True)):
            with self.subTest(text[:5], cp_refuses=cp_refuses):
                root, dst, bak = self.scratch()
                dst.write_text(text)
                self.at("link to no file yet", bak, root)
                env = dict(os.environ)
                if cp_refuses:
                    (root / "bin").mkdir()
                    (root / "bin" / "cp").write_text('#!/bin/bash\nfor last; do :; done\nif [ -L "$last" ] && [ ! -e "$last" ]; '
                                                     'then echo "cp: not writing through dangling symlink" >&2; exit 1; fi\n'
                                                     f'exec {shutil.which("cp")} "$@"\n')
                    (root / "bin" / "cp").chmod(0o755)
                    env["PATH"] = f"{root / 'bin'}{os.pathsep}{env['PATH']}"
                before = self.things(root)
                out, rc = self.merge(root, dst, env)
                if cp_refuses or rc:
                    self.assertEqual((rc, dst.read_text()), (1, text), out)
                    self.assertIn("could not be backed up", out)
                    self.assertEqual(self.things(root), before)
                    continue
                self.assertEqual(out, "")
                self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\n")
                self.assertEqual(((root / "later").read_text(), bak.is_symlink()), (text, True))


if __name__ == "__main__":
    unittest.main()
