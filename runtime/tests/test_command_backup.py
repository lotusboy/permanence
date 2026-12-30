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

    def test_six_edits_made_in_one_second_are_all_kept(self):
        # W15's review, F8: a second backup's name held the time to the second and nothing more.
        bin_dir = Path(self.tmp.name) / "one-second"
        bin_dir.mkdir()
        (bin_dir / "date").write_text("#!/bin/sh\necho 20261229120000\n")
        (bin_dir / "date").chmod(0o755)
        self.env["PATH"] = f"{bin_dir}{os.pathsep}{self.env['PATH']}"
        self.wire()
        edits = []
        for n in range(6):
            edits.append((self.cmds / NAME).read_text() + f"edit {n}\n")
            (self.cmds / NAME).write_text(edits[-1])
            self.wire()
        self.assertEqual(sorted((self.cmds / b).read_text() for b in self.backups()), sorted(edits))

    def test_an_edit_is_kept_when_a_second_install_runs_whole_in_the_middle(self):
        # W18's review, F2. Install B has chosen the name of its backup; install A then runs from start to end;
        # then B goes on. A stand-in tool runs A at that point: cp for the first name, date for a later one.
        for tool, earlier in (("cp", []), ("cp", ["an earlier backup\n"]), ("date", ["an earlier backup\n"])):
            with self.subTest(tool, earlier=len(earlier)):
                self.fresh()
                for text in earlier:
                    (self.cmds / f"{NAME}.perma-bak").write_text(text)
                edited = self.edit()
                self.stub(tool, f"""for last; do :; done
case "$last" in *{NAME}.perma-bak*|+*)
  if mkdir "$HOME/a-ran" 2>/dev/null; then bash "{WIRE}" > "$HOME/a.out" 2>&1; echo "$?" > "$HOME/a.exit"; fi;; esac
[ "{tool}" = date ] && {{ echo 20261229120000; exit 0; }}
exec {{real}} "$@"
""")
                self.wire()
                self.assertEqual((self.home / "a.exit").read_text(), "0\n")
                kept = [(self.cmds / b).read_text() for b in self.backups()]
                self.assertIn(edited, kept, "the owner's edit was lost")
                for text in earlier:
                    self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_text(), text)
                self.assert_new_version_installed()

    def test_an_edit_is_kept_when_a_second_install_takes_the_name_first(self):
        # As above, but install A runs at the last moment before B makes the file of its backup: B has found
        # the name free, and calls umask. A function of that name, read by B's bash at its start, runs A.
        self.fresh()
        edited = self.edit()
        start = Path(self.tmp.name) / "bash-start"
        start.write_text(f"""umask() {{
  if [ "$*" = 077 ] && mkdir "$HOME/a-ran" 2>/dev/null; then bash "{WIRE}" > "$HOME/a.out" 2>&1; echo "$?" > "$HOME/a.exit"; fi
  builtin umask "$@"
}}
""")
        self.env["BASH_ENV"] = str(start)
        self.wire()
        self.assertEqual((self.home / "a.exit").read_text(), "0\n")
        self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_text(), edited, "the owner's edit was lost")
        self.assert_new_version_installed()

    def test_a_backup_can_be_read_when_the_copys_mode_cannot(self):
        for output in ("", "  File: x\n0644 no mode\n"):   # GNU's stat -f prints text of this kind
            with self.subTest(output):
                self.fresh()
                edited = self.edit()
                self.stub("stat", f"printf '{output}'; exit 1\n")
                self.wire()
                backup = self.cmds / f"{NAME}.perma-bak"
                self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
                self.assertEqual(backup.read_text(), edited)

    def test_only_chmod_runs_between_the_backup_and_the_replacement(self):
        # W18's re-check, F15: an edit saved in that time is lost, so nothing slow may stand there.
        self.fresh()
        self.edit()
        log = Path(self.tmp.name) / "tools"
        for tool in ("cp", "chmod", "stat", "basename", "date", "find", "cat", "sed", "rm", "mkdir"):
            self.stub(tool, f"""for last; do :; done
echo "{tool} ${{last##*/}}" >> "{log}"
exec {{real}} "$@"
""")
        self.wire()
        ran = log.read_text().splitlines()
        kept = ran.index(f"cp {NAME}.perma-bak")
        self.assertEqual(ran[kept + 1:ran.index(f"cp {NAME}", kept)], [f"chmod {NAME}.perma-bak"])

    def test_a_failed_backup_never_takes_away_the_one_another_install_just_made(self):
        self.fresh()
        edited = self.edit()
        self.stub("cp", f"""for last; do :; done
case "$last" in *{NAME}.perma-bak*)
  if mkdir "$HOME/a-ran" 2>/dev/null; then
    bash "{WIRE}" > "$HOME/a.out" 2>&1; head -c 20 "$1" > "$last"; exit 1; fi;; esac
exec {{real}} "$@"
""")
        self.assertIn(f"{NAME} — FAILED to back up the installed copy", self.wire_fails())
        self.assertEqual([(self.cmds / b).read_text() for b in self.backups()], [edited])

    def test_a_backup_of_a_command_has_the_mode_of_the_copy(self):
        self.template()
        self.wire()
        for mode in (0o600, 0o640, 0o666):   # the first backup, then two under later names
            edited = self.edit(f"MODE {mode:o}")
            self.installed.chmod(mode)
            old = os.umask(0o022)
            try:
                self.wire()
            finally:
                os.umask(old)
            kept = [self.cmds / b for b in self.backups() if (self.cmds / b).read_text() == edited]
            self.assertEqual([f.stat().st_mode & 0o777 for f in kept], [mode & ~0o022])   # as cp makes a file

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

    # Review of W15, fix round 1: links, bytes that are not text, an edit during the install, and a
    # backup that cannot be made.

    def fresh(self):
        """A new HOME and template with one install in it, for the next case of a test."""
        self.tearDown()
        self.setUp()
        self.template()
        self.wire()
        self.assertTrue(self.record.is_file(), "no record was made")

    def wire_fails(self):
        p = subprocess.run(["bash", str(WIRE)], capture_output=True, text=True, env=self.env)
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def stub(self, tool, script):
        """A stand-in for one tool, first on the wire's PATH; {real} in the script is the real tool."""
        bin_ = Path(self.tmp.name) / "bin"
        bin_.mkdir(exist_ok=True)
        (bin_ / tool).write_text("#!/bin/bash\n" + script.replace("{real}", shutil.which(tool)))
        (bin_ / tool).chmod(0o755)
        self.env["PATH"] = f"{bin_}:{os.environ['PATH']}"

    def assert_every_command_is_whole(self):
        for source in self.source.parent.glob("*.md"):
            installed = (self.cmds / source.name).read_text()
            self.assertTrue(installed.startswith(source.read_text()), f"{source.name} is not the new version")
            self.assertEqual(installed.count("installed-from: "), source.read_text().count("installed-from: ") + 1)

    def check_link(self, link):
        self.fresh()
        link()
        edited = self.edit()
        self.release("version 2")
        for _ in range(2):
            self.wire()
            self.assert_every_command_is_whole()
            self.assert_one_backup(edited)

    def test_a_link_between_the_record_and_the_copy_hides_no_edit(self):
        def the_record_is_a_symbolic_link():
            self.record.unlink()
            self.record.symlink_to(self.installed)

        def the_record_is_a_hard_link():
            self.record.unlink()
            os.link(self.installed, self.record)

        def the_copy_is_a_symbolic_link():
            self.installed.unlink()
            self.installed.symlink_to(self.record)

        for link in (the_record_is_a_symbolic_link, the_record_is_a_hard_link, the_copy_is_a_symbolic_link):
            with self.subTest(link.__name__):
                self.check_link(link)

    def test_a_link_between_the_two_folders_hides_no_edit_and_empties_no_command(self):
        def the_records_folder_is_a_link():
            shutil.rmtree(self.records)
            self.records.symlink_to(self.cmds)

        def the_commands_folder_is_a_link():
            shutil.rmtree(self.cmds)
            self.cmds.symlink_to(self.records)

        for link in (the_records_folder_is_a_link, the_commands_folder_is_a_link):
            with self.subTest(link.__name__):
                self.check_link(link)

    def test_a_link_to_a_file_of_the_owners_never_changes_or_removes_it(self):
        def the_record_is_a_symbolic_link(mine):
            self.record.unlink()
            self.record.symlink_to(mine)

        def the_record_is_a_hard_link(mine):
            self.record.unlink()
            os.link(mine, self.record)

        def the_records_folder_is_a_link(mine):
            shutil.rmtree(self.records)
            self.records.symlink_to(mine.parent)

        for link in (the_record_is_a_symbolic_link, the_record_is_a_hard_link, the_records_folder_is_a_link):
            for mode in (0o755, 0o555):  # in a folder that refuses changes, the record cannot be removed
                with self.subTest(link.__name__, mode=oct(mode)):
                    self.fresh()
                    mine = Path(self.tmp.name) / "mine" / NAME
                    mine.parent.mkdir()
                    mine.write_text("a file of the owner's\n")
                    link(mine)
                    edited = self.edit()
                    self.release("version 2")
                    folder = self.records.resolve()
                    folder.chmod(mode)
                    try:
                        self.wire()
                        self.wire()
                    finally:
                        folder.chmod(0o755)
                    self.assertTrue(mine.is_file(), "the owner's file was removed")
                    self.assertEqual(mine.read_text(), "a file of the owner's\n")
                    self.assertEqual([f.name for f in mine.parent.iterdir()], [NAME])
                    self.assert_new_version_installed()
                    self.assert_one_backup(edited)

    def test_a_last_line_that_is_not_valid_text_is_kept(self):
        for locale in ("en_US.UTF-8", "C.UTF-8", "C"):
            for last in (b"my note: caf\xe9", b"\xff\xfe", b"my note\x00more"):
                with self.subTest(locale=locale, last=last):
                    self.fresh()
                    self.env["LC_ALL"] = locale
                    edited = b"\n".join(self.installed.read_bytes().split(b"\n")[:-2] + [last, b""])
                    self.installed.write_bytes(edited)
                    self.wire()
                    self.assertEqual(self.backups(), [f"{NAME}.perma-bak"])
                    self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_bytes(), edited)

    def test_an_edit_saved_while_the_install_runs_is_kept_by_the_next_one(self):
        self.template()
        # The first read of this command after its copy arrived: the owner saves an edit just before it.
        self.stub("cat", f"""copy="$HOME/.claude/commands/{NAME}"
case "$*" in *{NAME}) if [ -f "$copy" ] && [ ! -e "$HOME/saved" ]; then
  : > "$HOME/saved"; echo 'MY EDIT' >> "$copy"; fi;; esac
exec {{real}} "$@"
""")
        self.wire()
        edited = self.installed.read_text()
        self.assertTrue(edited.endswith("MY EDIT\n"), "the stub did not save an edit")
        self.release("version 2")
        self.wire()
        self.assert_new_version_installed()
        self.assert_one_backup(edited)

    def test_a_first_install_never_writes_the_record_over_the_copy(self):
        def the_folders_are_one():
            self.records.mkdir(parents=True)
            self.cmds.symlink_to(self.records)

        def the_copy_is_a_link_to_a_record_that_is_not_there_yet():
            self.records.mkdir(parents=True)
            self.cmds.mkdir()
            self.installed.symlink_to(self.record)

        # GNU cp refuses to write through a link to a missing file; macOS's cp writes through it. The
        # stand-in refuses as GNU cp does, so the refusal is run on every system.
        refuse = """for last; do :; done
if [ -L "$last" ] && [ ! -e "$last" ]; then
  echo "cp: not writing through dangling symlink '$last'" >&2; exit 1; fi
exec {real} "$@"
"""
        for link, stand_in in ((the_folders_are_one, False),
                               (the_copy_is_a_link_to_a_record_that_is_not_there_yet, False),
                               (the_copy_is_a_link_to_a_record_that_is_not_there_yet, True)):
            with self.subTest(link.__name__, cp_refuses=stand_in):
                self.tearDown()
                self.setUp()
                self.template()
                link()
                # A read that fails once the copy is there, so a record written over it would empty it.
                self.stub("cat", f"""case "$*" in *{NAME}) [ -f "$HOME/.claude/commands/{NAME}" ] && exit 1;; esac
exec {{real}} "$@"
""")
                if stand_in:
                    self.stub("cp", refuse)
                p = subprocess.run(["bash", str(WIRE)], capture_output=True, text=True, env=self.env)
                refused = f"  command: {NAME} — FAILED to copy\n" in p.stdout
                if stand_in:
                    self.assertTrue(refused, p.stdout + p.stderr)
                if not refused:
                    self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                    self.assert_every_command_is_whole()
                    continue
                self.assertIs(link, the_copy_is_a_link_to_a_record_that_is_not_there_yet, p.stdout + p.stderr)
                self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
                self.assertEqual(os.readlink(self.installed), str(self.record), "the owner's link was changed")
                self.assertFalse(self.record.exists(), "a file was made through the link")
                self.source.unlink()  # every other command is whole
                self.assert_every_command_is_whole()

    def check_backup_failed(self, out, edited, backups=()):
        self.assertEqual(self.installed.read_text(), edited, "the edited copy was replaced")
        self.assertEqual(self.backups(), list(backups))
        self.assertNotIn("kept in", out)
        self.assertIn(f"{NAME} — FAILED to back up the installed copy", out)
        self.assertNotIn(f"  command: {NAME}\n", out)
        self.assertTrue((self.cmds / self.other.name).read_text().startswith(self.other.read_text()),
                        "another command was not installed")

    def release_two(self):
        self.release("version 2")
        self.other = self.source.with_name("perma-startup.md")
        self.other.write_text(self.other.read_text() + "\nversion 2\n")

    @unittest.skipIf(os.geteuid() == 0, "root can write everywhere")
    def test_an_edited_copy_that_cannot_be_backed_up_is_not_replaced(self):
        self.template()
        self.wire()
        edited = self.edit()
        self.release_two()
        self.cmds.chmod(0o555)
        try:
            out = self.wire_fails()
        finally:
            self.cmds.chmod(0o755)
        self.check_backup_failed(out, edited)
        self.wire()  # once a backup can be made, the edit is kept and the new version arrives
        self.assert_new_version_installed()
        self.assert_one_backup(edited)

    def test_a_cut_short_backup_is_not_left_as_a_good_one(self):
        half = """for last; do :; done
case "$last" in *.perma-bak*) head -c 20 "$1" > "$last"; exit 1;; esac
exec {real} "$@"
"""
        for earlier in ([], [f"{NAME}.perma-bak"]):
            with self.subTest(earlier=earlier):
                self.fresh()
                for name in earlier:
                    (self.cmds / name).write_text("an earlier backup\n")
                edited = self.edit()
                self.release_two()
                self.stub("cp", half)
                self.check_backup_failed(self.wire_fails(), edited, earlier)
                for name in earlier:
                    self.assertEqual((self.cmds / name).read_text(), "an earlier backup\n")

    def test_the_owners_text_on_or_above_the_marker_line_is_kept(self):
        for change in ("my text {}", "{} my text", "{}\n{}"):
            with self.subTest(change):
                self.fresh()
                lines = self.installed.read_text().splitlines()
                edited = "\n".join(lines[:-1] + [change.format(lines[-1], lines[-1]), ""])
                self.installed.write_text(edited)
                self.wire()
                self.assert_one_backup(edited)

    def test_a_deleted_marker_line_alone_makes_no_backup(self):
        self.template()
        self.wire()
        self.installed.write_text("\n".join(self.installed.read_text().splitlines()[:-1] + [""]))
        self.wire()
        self.assert_every_command_is_whole()
        self.assertEqual(self.backups(), [])

    @unittest.skipIf(os.geteuid() == 0, "root can write everywhere")
    def test_a_record_that_can_only_be_emptied_is_still_kept_up_to_date(self):
        self.template()
        self.wire()
        self.records.chmod(0o555)
        try:
            for n in (2, 3):
                self.release(f"version {n}")
                self.wire()
                self.assert_new_version_installed()
        finally:
            self.records.chmod(0o755)
        self.assertEqual(self.backups(), [])


if __name__ == "__main__":
    unittest.main()
