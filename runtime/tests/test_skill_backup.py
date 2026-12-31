"""Work order W18: the step that writes Permanence's commands as skills, in Devin and in Antigravity.
Review S-4: each install copied SKILL.md over SKILL.md.perma-bak, so the second install after an owner's
edit wrote over the only copy of that edit. Review S-12: the folder of a command that is no longer shipped
stayed when an old backup was in it. And the same clean-up deleted an edited SKILL.md of such a command.
Every test runs for both tools, through each tool's own wire. Standard library only. Scratch HOME;
PERMA_DIR is a scratch template with three small commands."""
import locale
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEP = Path("runtime") / "lib" / "install-skills.py"
NAMES = ("perma-one", "perma-two", "perma-zed")
ROOT_USER = hasattr(os, "geteuid") and os.geteuid() == 0

# Loaded by every python3 the wire starts, when a test names a fault: one file operation goes wrong, or
# the owner saves an edit at a set moment. Only perma-one is touched. Or the locale has another character set.
FAULTS = '''
import builtins, errno, locale, os
fault, real_open, real_rename = os.environ.get("SKILL_FAULT", ""), builtins.open, os.rename

class Half:
    """A file that takes half of what is written, then has no room left."""
    def __init__(self, f): self.f = f
    def __enter__(self): return self
    def __exit__(self, *a): self.f.close()
    def __getattr__(self, name): return getattr(self.f, name)
    def write(self, data):
        self.f.write(data[:len(data) // 2]); self.f.flush()
        raise OSError(errno.ENOSPC, "No space left on device")

class LateEdit(Half):
    """The owner saves an edit as soon as the new text is there."""
    def __exit__(self, *a):
        self.f.close()
        with real_open(self.f.name, "ab") as f: f.write(b"late edit\\n")
    def write(self, data): return self.f.write(data)

def open(path, mode="r", *a, **k):
    f = real_open(path, mode, *a, **k)
    p = str(path).replace(os.sep, "/")
    if "perma-one/" not in p or not set(mode) & set("wx"): return f
    if fault == "half-backup" and "SKILL.md.perma-bak" in p: return Half(f)
    if fault == "half-skill" and p.endswith("SKILL.md"): return Half(f)
    if fault == "late-edit" and p.endswith("SKILL.md"): return LateEdit(f)
    return f
builtins.open = open

def rename(src, dst, *a, **k):
    if fault == "rename" and "perma-one" in str(src): raise OSError(errno.EXDEV, "Cross-device link")
    return real_rename(src, dst, *a, **k)
os.rename = rename

if fault.startswith("locale:"):   # the locale has this character set
    locale.getpreferredencoding = lambda *a: fault[7:]
'''


class Skills:
    """The tests, for one tool; the two classes at the end name the tool."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        top = Path(os.path.realpath(self.tmp.name))
        self.home, self.perma, self.faults = top / "home", top / "perma", top / "faults"
        self.home.mkdir()
        self.faults.mkdir()
        (self.faults / "sitecustomize.py").write_text(FAULTS)
        shutil.copytree(ROOT / "runtime" / "lib", self.perma / "runtime" / "lib")
        for block in ("devin-agents-md-block.md", "gemini-md-block.md"):
            shutil.copy(ROOT / "runtime" / block, self.perma / "runtime")
        self.cmds = self.perma / "runtime" / "commands"
        self.cmds.mkdir()
        for name in NAMES:
            self.release(name, "version 1")
        self.config = self.home / self.CONFIG
        self.skills = self.config / "skills"
        self.records = self.config / "skills-perma-installed"
        self.gone = self.config / "skills-perma-removed"
        self.one = self.skills / "perma-one" / "SKILL.md"
        self.record = self.records / "perma-one.md"
        self.env = dict(os.environ, HOME=str(self.home), PERMA_DIR=str(self.perma))
        self.env.pop("PERMA_ATTENTION_FILE", None)

    def tearDown(self):
        for folder, _, _ in os.walk(self.tmp.name):
            if not os.path.islink(folder):
                os.chmod(folder, 0o755)
        self.tmp.cleanup()

    def fresh(self):
        self.tearDown()
        self.setUp()

    def release(self, name, text):
        (self.cmds / f"{name}.md").write_text(f'---\ndescription: "About {name}"\n---\n\n# {name}\n\n{text}\n')

    def expected(self, name):
        text = (self.cmds / f"{name}.md").read_text().split("---\n", 2)[2].lstrip("\n")
        return (f'---\nname: {name}\ndescription: "About {name}"\n---\n{text}\n'
                f"<!-- installed-from: ~/permanence/runtime/commands/{name}.md -->\n").encode()

    def run_wire(self, fault="", path=None, **more):
        env = dict(self.env, **more)
        if fault:
            env.update(SKILL_FAULT=fault, PYTHONPATH=str(self.faults))
        if path:
            env["PATH"] = str(path)
        p = subprocess.run([shutil.which("bash"), str(ROOT / "runtime" / "bindings" / self.TOOL / "wire")],
                           capture_output=True, text=True, errors="replace", env=env)
        self.assertNotIn("Traceback", p.stdout + p.stderr)
        return p

    def wire(self, fault=""):
        p = self.run_wire(fault)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def wire_fails(self, fault=""):
        p = self.run_wire(fault)
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def edit(self, text="MY EDIT"):
        edited = self.one.read_bytes() + f"{text}\n".encode()
        self.one.write_bytes(edited)
        return edited

    def backups(self):
        return sorted(self.skills.glob("*/*.perma-bak*"))

    def kept(self):
        return sorted(f.read_bytes() for f in self.backups())

    def assert_installed(self, *names):
        for name in names or NAMES:
            self.assertEqual((self.skills / name / "SKILL.md").read_bytes(), self.expected(name), name)

    def lines(self, out, name="perma-one"):
        return [line for line in out.splitlines() if line.startswith(f"  skill: {name} ")]

    # Lines (1) and (2): what is kept, and what is not.

    def test_an_edit_survives_any_number_of_installs(self):
        self.wire()
        edited = self.edit()
        out = self.wire()
        self.assert_installed()
        for _ in range(2):
            self.wire()
        self.assertIn(edited, self.kept(), "the owner's edit was lost")
        self.assertEqual(self.kept(), [edited])
        self.assertIn("kept in SKILL.md.perma-bak", self.lines(out)[0])

    def test_an_unedited_copy_is_never_backed_up(self):
        for text in ("version 1", "version 1", "version 2", "version 3"):
            self.release("perma-one", text)
            self.wire()
            self.assert_installed()
        self.assertEqual(self.kept(), [])
        self.assertEqual(sorted(p.name for p in self.skills.iterdir()), list(NAMES))

    def test_without_a_record_only_a_copy_that_differs_is_kept_and_once(self):
        self.wire()
        if self.records.exists():
            shutil.rmtree(self.records)
        old = self.one.read_bytes()
        self.release("perma-one", "version 2")
        self.wire()
        self.assertEqual(self.kept(), [old])   # perma-two and perma-zed equal the new text
        self.release("perma-one", "version 3")
        self.wire()
        self.assertEqual(self.kept(), [old])
        self.assert_installed()

    def test_an_owners_own_skill_of_the_same_name_is_kept(self):
        self.one.parent.mkdir(parents=True)
        self.one.write_text("my own skill\n")
        for _ in range(3):
            self.wire()
        self.assertEqual(self.kept(), [b"my own skill\n"])
        self.assert_installed()

    def test_every_edit_is_kept_however_many_and_no_earlier_backup_is_written_over(self):
        self.wire()
        old = self.one.with_name("SKILL.md.perma-bak")
        old.write_bytes(b"from an earlier version\n")
        edits = [b"from an earlier version\n"]
        for n in range(6):
            edits.append(self.edit(f"edit {n}"))
            self.wire()
        self.assertEqual(self.kept(), sorted(edits))
        self.assertEqual(old.read_bytes(), edits[0])

    def test_a_backup_never_goes_through_a_link_with_its_name(self):
        self.wire()
        target = self.home / "not-there"
        self.one.with_name("SKILL.md.perma-bak").symlink_to(target)
        edited = self.edit()
        self.wire()
        self.assertFalse(target.exists())
        self.assertIn(edited, [f.read_bytes() for f in self.backups() if f.exists()])

    def test_bytes_that_are_not_text_are_kept_as_they_are(self):
        for edited in (b"\xff\xfe my edit\n", b"one\r\ntwo\r\n", b""):
            with self.subTest(edited):
                self.fresh()
                self.wire()
                self.one.write_bytes(edited)
                self.wire()
                self.assertEqual(self.kept(), [edited])
                self.assert_installed()

    def test_a_backup_has_the_mode_of_the_copy(self):
        self.wire()
        for mode in (0o600, 0o640):   # the first backup, then one under a later name
            edited = self.edit(f"mode {mode:o}")
            self.one.chmod(mode)
            self.wire()
            kept = [f for f in self.backups() if f.read_bytes() == edited]
            self.assertEqual([f.stat().st_mode & 0o777 for f in kept], [mode])

    @unittest.skipIf(ROOT_USER, "root can write everywhere")
    def test_an_edit_that_cannot_be_kept_is_not_replaced(self):
        for fault in ("locked", "half-backup"):
            with self.subTest(fault):
                self.fresh()
                self.wire()
                edited = self.edit()
                self.release("perma-one", "version 2")
                self.release("perma-two", "version 2")
                if fault == "locked":
                    self.one.parent.chmod(0o555)
                    out = self.wire_fails()
                    self.one.parent.chmod(0o755)
                else:
                    out = self.wire_fails(fault)
                self.assertEqual(self.one.read_bytes(), edited)
                self.assertEqual(self.kept(), [], "a cut-short backup was left as a good one")
                self.assertEqual(len(self.lines(out)), 1, out)
                self.assertIn("left as it is, not replaced", self.lines(out)[0])
                self.assert_installed("perma-two", "perma-zed")
                self.wire()   # once it can be kept, it is, and the new version arrives
                self.assertEqual(self.kept(), [edited])
                self.assert_installed()

    @unittest.skipIf(ROOT_USER, "root can read everything")
    def test_a_copy_that_cannot_be_read_is_left_and_the_others_are_installed(self):
        self.wire()
        edited = self.edit()
        self.release("perma-two", "version 2")
        self.one.chmod(0o200)
        out = self.wire_fails()
        self.one.chmod(0o644)
        self.assertEqual(self.one.read_bytes(), edited)
        self.assertIn("left as it is, not replaced", self.lines(out)[0])
        self.assert_installed("perma-two", "perma-zed")

    @unittest.skipIf(ROOT_USER, "root can write everywhere")
    def test_a_write_protected_edit_is_left_and_gets_no_backup_at_each_install(self):
        self.wire()
        edited = self.edit()
        self.one.chmod(0o444)
        for _ in range(3):
            self.assertIn("left as it is, not replaced", self.lines(self.wire_fails())[0])
        self.assertEqual(self.one.read_bytes(), edited)
        self.assertEqual(self.kept(), [])

    def test_when_the_new_text_is_cut_short_the_edit_is_still_kept(self):
        self.wire()
        edited = self.edit()
        out = self.wire_fails("half-skill")
        self.assertEqual(self.kept(), [edited])
        self.assertIn("FAILED to write", "\n".join(self.lines(out)))
        self.assertFalse(self.record.exists(), "a record vouches for a text that was not installed whole")
        self.assert_installed("perma-two", "perma-zed")
        self.wire()
        self.assertIn(edited, self.kept())
        self.assert_installed()

    # Line (3): the record.

    def test_the_record_is_the_installed_text_and_stands_outside_the_skills_folder(self):
        self.wire()
        for name in NAMES:
            self.assertEqual((self.records / f"{name}.md").read_bytes(), self.expected(name))
        self.assertNotIn(self.skills, self.records.parents)

    def test_a_record_that_cannot_be_used_hides_no_edit(self):
        def missing(_): self.record.unlink()
        def empty(_): self.record.write_bytes(b"")
        def cut_short(edited): self.record.write_bytes(edited[:40])
        def folder(_): self.record.unlink(); self.record.mkdir()
        def link_to_the_copy(_): self.record.unlink(); self.record.symlink_to(self.one)
        def hard_link_to_the_copy(_): self.record.unlink(); os.link(self.one, self.record)

        def copy_is_a_link_to_the_record(edited):
            self.record.write_bytes(edited)
            self.one.unlink()
            self.one.symlink_to(self.record)

        def another_copy_is_a_link_to_the_record(edited):
            other = self.skills / "perma-zed" / "SKILL.md"
            self.record.write_bytes(b"typed through the other skill\n")
            other.unlink()
            other.symlink_to(self.record)

        def linked_folder(edited):
            real = self.home / "elsewhere"
            self.records.rename(real)
            self.records.symlink_to(real)
            (real / "perma-one.md").write_bytes(edited)

        for bad in (missing, empty, cut_short, folder, link_to_the_copy, hard_link_to_the_copy,
                    copy_is_a_link_to_the_record, another_copy_is_a_link_to_the_record, linked_folder):
            with self.subTest(bad.__name__):
                self.fresh()
                self.wire()
                edited = self.edit()
                bad(edited)
                self.release("perma-one", "version 2")
                for _ in range(2):
                    self.wire()
                    self.assertIn(edited, self.kept(), "the owner's edit was lost")
                self.assert_installed()
                if bad is another_copy_is_a_link_to_the_record:
                    self.assertIn(b"typed through the other skill\n", self.kept())

    def test_an_emptied_copy_beside_an_empty_record_is_kept(self):
        self.wire()
        self.one.write_bytes(b"")
        self.record.write_bytes(b"")
        self.wire()
        self.assertEqual(self.kept(), [b""])

    def test_a_record_that_is_a_link_to_a_file_of_the_owners_never_changes_it(self):
        for link in (os.symlink, os.link):
            with self.subTest(link.__name__):
                self.fresh()
                mine = self.home / "mine.md"
                mine.write_text("mine\n")
                self.wire()
                self.record.unlink()
                link(mine, self.record)
                self.wire()
                self.assertEqual(mine.read_text(), "mine\n")
                self.assertTrue(self.record.samefile(mine))

    @unittest.skipIf(ROOT_USER, "root can write everywhere")
    def test_a_record_that_cannot_be_brought_up_to_date_is_not_trusted(self):
        self.wire()
        old = self.one.read_bytes()
        self.record.chmod(0o444)
        self.records.chmod(0o555)
        self.release("perma-one", "version 2")
        self.wire()
        self.one.write_bytes(old)   # the owner puts the earlier text back by hand
        self.wire()
        self.assertIn(old, self.kept())
        self.assert_installed()

    def test_an_edit_saved_while_the_install_runs_is_kept_by_the_next_one(self):
        self.wire()
        self.release("perma-one", "version 2")
        self.wire("late-edit")
        late = self.one.read_bytes()
        self.assertTrue(late.endswith(b"late edit\n"))
        self.wire()
        self.assertEqual(self.kept(), [late])

    # A SKILL.md that is a link.

    def test_a_linked_skill_stays_a_link_and_its_file_gets_the_new_text(self):
        for before in (None, b"my own text\n"):
            with self.subTest(before):
                self.fresh()
                real = self.home / "dotfiles.md"
                if before:
                    real.write_bytes(before)
                self.one.parent.mkdir(parents=True)
                self.one.symlink_to(real)
                self.wire()
                self.assertEqual(os.readlink(self.one), str(real))
                self.assertEqual(real.read_bytes(), self.expected("perma-one"))
                self.assertEqual(self.kept(), [before] if before else [])

    # Line (4): the folder of a command that is no longer shipped.

    def removed(self):
        return sorted(p for p in self.gone.glob("*/*"))

    def tree(self, folder):
        return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    def test_a_removed_commands_folder_is_moved_whole(self):
        def alone(folder): pass
        def edited(folder): self.edit()
        def not_text(folder): self.one.write_bytes(self.one.read_bytes() + b"\xff\n")
        def with_a_backup(folder): (folder / "SKILL.md.perma-bak").write_text("an earlier text\n")

        def with_the_owners_files(folder):
            (folder / "sub").mkdir()
            (folder / "sub" / "notes.txt").write_text("mine\n")

        def only_a_backup(folder): self.one.rename(folder / "SKILL.md.perma-bak")

        for shape in (alone, edited, not_text, with_a_backup, with_the_owners_files, only_a_backup):
            with self.subTest(shape.__name__):
                self.fresh()
                self.wire()
                folder = self.one.parent
                shape(folder)
                before = self.tree(folder)
                (self.cmds / "perma-one.md").unlink()
                out = self.wire()
                self.assertFalse(folder.exists())
                self.assertEqual([p.name for p in self.removed()], ["perma-one"])
                self.assertEqual(self.tree(self.removed()[0]), before)
                self.assertEqual(len(self.lines(out)), 1, out)
                self.assertIn(self.removed()[0].parent.name, self.lines(out)[0])
                self.assertIn("skills-perma-removed", self.lines(out)[0])
                self.assert_installed("perma-two", "perma-zed")

    def test_a_second_removal_leaves_the_first_one_as_it_was(self):
        edits = []
        for n in range(3):
            self.release("perma-one", "version 1")
            self.wire()
            edits.append(self.edit(f"edit {n}"))
            (self.cmds / "perma-one.md").unlink()
            self.wire()
        self.assertEqual(sorted((p / "SKILL.md").read_bytes() for p in self.removed()), sorted(edits))

    def test_what_is_the_owners_stays(self):
        self.wire()
        marked = self.expected("perma-one").decode()
        shapes = {"my-copy": {"SKILL.md": marked},                                  # another name
                  "my-old-copy": {"SKILL.md.perma-bak": marked},
                  "perma-gone": {"SKILL.md": "my own\n",                            # an old backup beside it
                                 "SKILL.md.perma-bak": marked.replace("perma-one", "perma-gone")},
                  "notes": {"notes.txt": "mine\n"}}
        for name, files in shapes.items():
            (self.skills / name).mkdir()
            for file, text in files.items():
                (self.skills / name / file).write_text(text)
        before = self.tree(self.skills)
        self.wire()
        self.assertEqual(self.tree(self.skills), before)
        self.assertFalse(self.gone.exists(), "a run that moves nothing made a folder")

    def test_a_folder_that_is_a_link_stays_with_one_line(self):
        self.wire()
        real = self.home / "dotfiles"
        self.one.parent.rename(real)
        self.one.parent.symlink_to(real)
        before = self.tree(real)
        (self.cmds / "perma-one.md").unlink()
        out = self.wire()
        self.assertTrue(self.one.parent.is_symlink())
        self.assertEqual(self.tree(real), before)
        self.assertEqual(len(self.lines(out)), 1, out)
        self.assertIn("symbolic link", self.lines(out)[0])
        self.assertFalse(self.gone.exists())

    @unittest.skipIf(ROOT_USER, "root can write everywhere")
    def test_a_move_that_fails_leaves_every_file_where_it_was(self):
        for fault in ("locked", "rename", "a file in the way"):
            with self.subTest(fault):
                self.fresh()
                self.wire()
                self.edit()
                before = self.tree(self.one.parent)
                (self.cmds / "perma-one.md").unlink()
                self.release("perma-two", "version 2")
                if fault == "a file in the way":
                    self.gone.write_text("mine\n")
                if fault == "locked":
                    self.skills.chmod(0o555)
                out = self.wire_fails("rename" if fault == "rename" else "")
                self.skills.chmod(0o755)
                self.assertEqual(self.tree(self.one.parent), before)
                self.assertEqual(len(self.lines(out)), 1, out)
                self.assertIn("left in place", self.lines(out)[0])
                self.assertIn(f"move {self.one.parent} by hand", self.lines(out)[0])
                advice = self.lines(out)[0].split("by hand")[1]
                self.assertIn(f"outside {self.skills}", advice)
                self.assertNotIn(str(self.gone), advice)   # a file may have that name
                self.assertNotIn("translate", out)   # every command was translated
                self.assertFalse(self.gone.is_dir(), "an empty folder was left behind")
                self.assert_installed("perma-two", "perma-zed")

    def test_a_failure_is_not_hidden_by_a_move_that_works(self):
        for fault in ("rename", "half-skill"):
            with self.subTest(fault):
                self.fresh()
                self.wire()
                self.edit()
                gone = ("perma-one", "perma-two") if fault == "rename" else ("perma-two",)
                for name in gone:
                    (self.cmds / f"{name}.md").unlink()
                self.wire_fails(fault)
                self.assertEqual([p.name for p in self.removed()], ["perma-two"])

    def cafe(self, folder, named, encoding):
        """The skill folder of a removed command, its marker written in `encoding`."""
        (self.skills / folder).mkdir(parents=True)
        (self.skills / folder / "SKILL.md").write_bytes(
            f"x\n<!-- installed-from: ~/permanence/runtime/commands/{named}.md -->\n".encode(encoding))

    def test_a_removed_command_is_found_by_a_marker_in_utf_8_or_latin_1_only(self):
        for encoding, found in (("utf-8", True), ("iso8859-1", True), ("cp1252", True),
                                ("cp850", False), ("mac_roman", False)):
            # A copy under another name is the owner's. The last letter of the second is, in Mac Roman, the byte
            # that the marker's has in Latin-1; that of the third is so in ISO8859-7.
            for owners in ("caf\u00e8", "caf\u00c8", "caf\u03b9"):
                with self.subTest(encoding, owners=owners):
                    self.fresh()
                    for folder in ("caf\u00e9", owners):
                        self.cafe(folder, "caf\u00e9", encoding)
                    ours = self.skills / "caf\u00e9" / "SKILL.md"
                    text = ours.read_bytes()
                    self.wire()
                    self.assertEqual([p.name for p in self.removed()], ["caf\u00e9"] if found else [])
                    self.assertEqual((self.skills / owners / "SKILL.md").read_bytes(), text)
                    self.assertEqual(ours.exists(), not found)

    def test_a_removed_command_is_found_in_a_locale_that_is_not_utf_8(self):
        latin = "en_US.ISO8859-1"
        before = locale.setlocale(locale.LC_CTYPE)
        try:
            locale.setlocale(locale.LC_CTYPE, latin)
        except locale.Error:
            self.skipTest(f"no locale {latin} here")
        finally:
            locale.setlocale(locale.LC_CTYPE, before)
        self.release("caf\u00e9", "version 1")
        self.assertEqual(self.run_wire(LC_ALL=latin).returncode, 0)
        self.assertTrue((self.skills / "caf\u00e9" / "SKILL.md").exists())
        (self.cmds / "caf\u00e9.md").unlink()
        self.assertEqual(self.run_wire(LC_ALL=latin).returncode, 0)
        self.assertEqual([p.name for p in self.removed()], ["caf\u00e9"])

    def test_a_removed_command_is_found_by_a_marker_that_only_the_locales_encoding_finds(self):
        for fault, found in (("", []), ("locale:iso8859-7", ["caf\u03b9"])):   # the Greek letter iota
            with self.subTest(fault):
                self.fresh()
                self.cafe("caf\u03b9", "caf\u03b9", "iso8859-7")
                self.wire(fault)
                self.assertEqual([p.name for p in self.removed()], found)

    def test_a_locale_whose_character_set_python_does_not_know_does_not_stop_the_clean_up(self):
        for encoding in ("utf-8", "latin-1"):
            with self.subTest(encoding):
                self.fresh()
                self.cafe("caf\u00e9", "caf\u00e9", encoding)
                self.run_wire("locale:no-such-set")   # it looks for a trace itself
                self.assertEqual([p.name for p in self.removed()], ["caf\u00e9"])

    def test_a_command_limited_to_one_tool_goes_to_that_tool_only(self):
        for tool in ("devin", "antigravity"):
            (self.cmds / f"only-{tool}.md").write_text(f"---\ndescription: x\nharness: {tool}\n---\n\n# x\n")
        out = self.wire()
        other = "antigravity" if self.TOOL == "devin" else "devin"
        self.assertEqual(sorted(p.name for p in self.skills.glob("only-*")), [f"only-{self.TOOL}"])
        self.assertIn(f"  skill: only-{other} — skipped (needs another harness", out)

    def test_a_command_for_another_tool_is_skipped(self):
        self.wire()
        (self.cmds / "perma-one.md").write_text("---\ndescription: x\nharness: other\n---\n\n# x\n")
        out = self.wire()
        self.assertIn("  skill: perma-one — skipped (needs another harness; see docs/TOOL-SUPPORT.md)", out)
        self.assertFalse(self.one.exists())
        self.assert_installed("perma-two", "perma-zed")

    # Line (5): the shared file.

    def test_without_the_shared_file_no_skill_is_touched_and_the_rest_is_done(self):
        self.wire()
        self.edit()
        (self.skills / "perma-old").mkdir()
        (self.skills / "perma-old" / "SKILL.md").write_bytes(self.expected("perma-one").replace(b"-one", b"-old"))
        self.release("perma-one", "version 2")
        before = self.tree(self.skills)
        if (self.perma / STEP).exists():
            (self.perma / STEP).unlink()
        for file in (self.HOOKS, self.STANDING):
            (self.home / file).unlink()
        out = self.wire_fails()
        self.assertIn("install-skills.py is missing", out)
        self.assertEqual(self.tree(self.skills), before)
        self.assertIn("-hook.sh", (self.home / self.HOOKS).read_text())
        self.assertIn("perma:begin", (self.home / self.STANDING).read_text())

    def test_without_python3_nothing_changes_whether_or_not_the_shared_file_is_there(self):
        tools = self.home / "tools"
        tools.mkdir()
        for tool in ("bash", "dirname", "mkdir", "grep", "head", "cut", "awk", "cat", "cp", "mv", "rm"):
            (tools / tool).symlink_to(shutil.which(tool))
        for there in (True, False):
            with self.subTest(shared_file=there):
                if not there and (self.perma / STEP).exists():
                    (self.perma / STEP).unlink()
                p = self.run_wire(path=tools)
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                self.assertIn(f"skills: python3 not found — Permanence's commands were NOT translated into "
                              f"~/{self.CONFIG}/skills/.", p.stdout)
                self.assertNotIn("is missing", p.stdout)
                self.assertFalse(self.skills.exists())


class DevinSkills(Skills, unittest.TestCase):
    TOOL, CONFIG = "devin", ".config/devin"
    HOOKS, STANDING = ".config/devin/config.json", ".config/devin/AGENTS.md"


class AntigravitySkills(Skills, unittest.TestCase):
    TOOL, CONFIG = "antigravity", ".gemini/config"
    HOOKS, STANDING = ".gemini/config/hooks.json", ".gemini/GEMINI.md"


if __name__ == "__main__":
    unittest.main()
