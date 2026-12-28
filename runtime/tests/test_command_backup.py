"""Review S-28: the Claude Code wire copied every installed command to <name>.perma-bak on every run.
Run one saved an owner's edit there; run two replaced it with run one's fresh copy, and the edit was
gone. Now a command is backed up only when the installed copy differs from what is about to be
installed, and an existing backup is never overwritten. Standard library only. Scratch HOME;
PERMA_DIR is this checkout, which wire only reads.
Review S-17: a release that changes a command left a backup of every untouched copy of it. The tests
that change a command's source do it in a scratch copy of the template, named by PERMA_DIR."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIRE = ROOT / "runtime" / "bindings" / "claude-code" / "wire"
NAME = "perma-brief.md"


class CommandBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.cmds = self.home / ".claude" / "commands"
        self.home.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), PERMA_DIR=str(ROOT))
        self.env.pop("PERMA_ATTENTION_FILE", None)

    def tearDown(self):
        self.tmp.cleanup()

    def wire(self):
        p = subprocess.run(["bash", str(WIRE)], capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def backups(self):
        return sorted(f.name for f in self.cmds.glob("*.perma-bak*"))

    def test_an_owners_edit_survives_any_number_of_runs(self):
        self.wire()
        installed = self.cmds / NAME
        edited = installed.read_text().replace("# ", "# MY EDIT ", 1)
        installed.write_text(edited)
        out = self.wire()
        for _ in range(2):
            self.wire()
        self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_text(), edited, "the owner's edit was lost")
        self.assertEqual(self.backups(), [f"{NAME}.perma-bak"])
        self.assertIn(f"{NAME} — the installed copy differed from this version; it is kept in {NAME}.perma-bak", out)

    def test_runs_with_nothing_changed_make_no_backups(self):
        for _ in range(3):
            self.wire()
        self.assertEqual(self.backups(), [])

    def test_a_second_difference_is_kept_beside_the_first_backup(self):
        self.wire()
        installed = self.cmds / NAME
        first = installed.read_text() + "first edit\n"
        installed.write_text(first)
        self.wire()
        second = installed.read_text() + "second edit\n"
        installed.write_text(second)
        self.wire()
        self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_text(), first)
        stamped = [b for b in self.backups() if b != f"{NAME}.perma-bak"]
        self.assertEqual(len(stamped), 1, self.backups())
        self.assertEqual((self.cmds / stamped[0]).read_text(), second)

    # Review S-17: the source changes between two runs.

    def template(self):
        """A scratch copy of what the wire reads, so that a command's source can change."""
        self.perma = Path(self.tmp.name) / "perma"
        for part in ("commands", "lib"):
            shutil.copytree(ROOT / "runtime" / part, self.perma / "runtime" / part)
        shutil.copy(ROOT / "runtime" / "claude-md-block.md", self.perma / "runtime")
        self.env["PERMA_DIR"] = str(self.perma)
        self.source = self.perma / "runtime" / "commands" / NAME
        self.installed = self.cmds / NAME
        self.records = self.home / ".claude" / "commands-perma-installed"
        self.record = self.records / NAME

    def release(self, text):
        """A release that changes the command."""
        self.source.write_text(self.source.read_text() + f"\n{text}\n")

    def edit(self, text="MY EDIT"):
        edited = self.installed.read_text().replace("# ", f"# {text} ", 1)
        self.assertIn(text, edited)
        self.installed.write_text(edited)
        return edited

    def install_without_record(self):
        """The command as a version from before the record left it: the source and the marker line."""
        self.cmds.mkdir(parents=True)
        self.installed.write_text(
            self.source.read_text() + f"\n<!-- installed-from: ~/permanence/runtime/commands/{NAME} @ abc1234"
            " — edit the source in Permanence, then re-run ~/permanence/runtime/install.sh -->\n")

    def assert_new_version_installed(self):
        self.assertTrue(self.installed.read_text().startswith(self.source.read_text()), "not the new version")
        self.assertIn("installed-from: ", self.installed.read_text().splitlines()[-1])

    def assert_one_backup(self, content):
        self.assertEqual(self.backups(), [f"{NAME}.perma-bak"])
        self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_bytes(), content.encode())

    def test_a_changed_source_leaves_no_backup_of_an_untouched_copy(self):
        self.template()
        self.wire()
        self.release("version 2")
        self.wire()
        self.assert_new_version_installed()
        self.assertEqual(self.backups(), [])

    def test_three_changed_sources_in_a_row_leave_no_backup(self):
        self.template()
        self.wire()
        for n in (2, 3, 4):
            self.release(f"version {n}")
            self.wire()
            self.assert_new_version_installed()
        self.assertEqual(self.backups(), [])

    def test_a_changed_source_keeps_an_edited_copy(self):
        self.template()
        self.wire()
        edited = self.edit()
        self.release("version 2")
        self.wire()
        self.assert_new_version_installed()
        self.assert_one_backup(edited)

    def test_after_a_kept_edit_the_next_change_adds_no_backup(self):
        self.template()
        self.wire()
        edited = self.edit()
        for n in (2, 3):
            self.release(f"version {n}")
            self.wire()
            self.assert_new_version_installed()
        self.assert_one_backup(edited)

    def test_without_a_record_an_edited_copy_is_kept(self):
        self.template()
        self.install_without_record()
        edited = self.edit()
        self.wire()
        self.assert_new_version_installed()
        self.assert_one_backup(edited)

    def test_the_first_run_makes_the_record_the_next_ones_use(self):
        self.template()
        self.install_without_record()
        self.wire()
        for n in (2, 3):
            self.release(f"version {n}")
            self.wire()
            self.assert_new_version_installed()
        self.assertEqual(self.backups(), [])

    def test_an_owners_own_file_is_kept_without_a_record(self):
        self.template()
        self.cmds.mkdir(parents=True)
        self.installed.write_text("# my own command\n")
        self.wire()
        self.assert_new_version_installed()
        self.assert_one_backup("# my own command\n")

    def test_an_owners_own_file_is_kept_with_a_record_from_an_earlier_install(self):
        self.template()
        self.wire()
        self.installed.write_text("# my own command\n")
        self.wire()
        self.assert_new_version_installed()
        self.assert_one_backup("# my own command\n")

    def test_an_edit_in_place_of_the_marker_line_is_kept(self):
        self.template()
        self.wire()
        edited = "\n".join(self.installed.read_text().splitlines()[:-1] + ["my own last line", ""])
        self.installed.write_text(edited)
        self.wire()
        self.assert_one_backup(edited)

    def test_with_the_record_emptied_an_edited_copy_is_kept(self):
        for edited in ("# MY EDIT\n", ""):  # an emptied copy is an edit too: an empty record must not match it
            with self.subTest(edited=edited):
                self.tearDown()
                self.setUp()
                self.template()
                self.wire()
                self.installed.write_text(edited)
                self.records.mkdir(exist_ok=True)
                self.record.write_text("")
                self.release("version 2")
                self.wire()
                self.assert_new_version_installed()
                self.assert_one_backup(edited)

    def test_a_record_that_cannot_be_used_keeps_an_edited_copy(self):
        def unreadable():
            self.record.chmod(0)

        def a_folder_in_its_place():
            self.record.unlink()
            self.record.mkdir()

        def a_file_in_place_of_the_records_folder():
            shutil.rmtree(self.records)
            self.records.write_text("")

        for spoil in (unreadable, a_folder_in_its_place, a_file_in_place_of_the_records_folder):
            with self.subTest(spoil.__name__):
                self.tearDown()
                self.setUp()
                self.template()
                self.wire()
                self.assertTrue(self.record.is_file(), "no record was made")
                spoil()
                edited = self.edit()
                self.release("version 2")
                self.wire()
                self.assert_new_version_installed()
                self.assert_one_backup(edited)

    @unittest.skipIf(os.geteuid() == 0, "root can write everywhere")
    def test_an_old_record_that_cannot_be_replaced_is_not_trusted(self):
        self.template()
        self.wire()
        first = self.installed.read_text()
        self.assertTrue(self.record.is_file(), "no record was made")
        self.record.chmod(0o444)
        self.records.chmod(0o555)
        try:
            self.release("version 2")
            self.wire()
            for kept in self.cmds.glob("*.perma-bak*"):
                kept.unlink()
            self.installed.write_text(first)  # the owner puts the first version back
            self.wire()
        finally:
            self.records.chmod(0o755)
        self.assert_new_version_installed()
        self.assert_one_backup(first)

    @unittest.skipIf(os.geteuid() == 0, "root can write everywhere")
    def test_a_failed_install_does_not_record_the_edited_copy(self):
        self.template()
        self.wire()
        edited = self.edit()
        self.release("version 2")
        self.installed.chmod(0o444)
        p = subprocess.run(["bash", str(WIRE)], capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(self.installed.read_text(), edited)
        self.installed.chmod(0o644)
        (self.cmds / f"{NAME}.perma-bak").unlink()
        self.wire()
        self.assert_new_version_installed()
        self.assert_one_backup(edited)


if __name__ == "__main__":
    unittest.main()
