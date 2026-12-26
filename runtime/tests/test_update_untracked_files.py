"""update.sh --apply leaves the owner's uncommitted files alone (review 2026-12-04, S-2 and S-7).

S-2: a file of the owner's, never committed, at a path a release adds was replaced by the checkout and
lost; the dry run listed the path as a plain addition. S-7: the upgrade commit staged every untracked
file under the machinery paths (a draft in design/, the per-install settings in runtime/) as
"machinery refreshed". W9: a file of the owner's in the way of a new file (at a parent path, or inside a
folder the release turns into a file) was removed the same way, and a run that stopped partway deleted an
owner's file that equals the release's copy. Standard library only; the fixture is shared with
test_update_failures_reported.
"""
import os
import re
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import CHANGED, UpgradeFixture, git

NEW = "runtime/added-by-release.md"
PLACE = "runtime/newdir"                    # the owner's, where the release needs a folder
UNDER = "runtime/newdir/tool.sh"            # what the release adds there
MINE = "MY OWN NOTES\n"


class UntrackedFilesLeftAlone(UpgradeFixture):
    def release_adding(self, version, content):
        (self.src / NEW).write_text(content)
        self.release(version)

    def dry_run(self):
        p = subprocess.run(["bash", str(self.inst / "runtime" / "update.sh")],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def test_an_uncommitted_file_at_a_path_the_release_adds_is_flagged_not_overwritten(self):
        self.release_adding("v97.0.1", "from the template\n")
        (self.inst / NEW).write_text("MY OWN TOOL - not committed\n")
        out = self.dry_run()
        self.assertIn("never committed, sit at a path this release adds", out)
        self.assertIn("need review before being applied", out)
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual((self.inst / NEW).read_text(), "MY OWN TOOL - not committed\n")
        self.assertEqual(self.recorded(), "v97.0.0")            # held back until it is resolved
        self.assertNotIn(NEW, git(self.inst, "ls-files", "--", NEW))

    def test_the_same_content_is_not_a_clash(self):
        self.release_adding("v97.0.1", "from the template\n")
        (self.inst / NEW).write_text("from the template\n")
        out = self.dry_run()
        self.assertNotIn("never committed", out)
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.recorded(), "v97.0.1")
        self.assertEqual(git(self.inst, "diff", "HEAD", "v97.0.1", "--", "runtime"), "")

    def test_the_upgrade_commit_holds_no_untracked_file_of_the_owners(self):
        self.release("v97.0.1", CHANGED)
        mine = ["design/my-draft.md", "runtime/.role", "templates/mine.md"]
        for rel in mine:
            (self.inst / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.inst / rel).write_text("the owner's own, not committed\n")
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.recorded(), "v97.0.1")
        committed = git(self.inst, "show", "--name-only", "--format=", "HEAD").split()
        self.assertIn(CHANGED, committed)
        for rel in mine:
            self.assertNotIn(rel, committed)
            self.assertEqual((self.inst / rel).read_text(), "the owner's own, not committed\n")
        self.assertEqual(sorted(git(self.inst, "ls-files", "--others", "--exclude-standard", "--", *mine).split()),
                         sorted(mine))
        # The next run is clean: the untracked files do not block it.
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertIn("Already up to date", out)

    # W9: what on disk would writing the release's file remove? (a) to (e) of the work order.
    def on_disk(self, rel):
        """What is at the path itself: a link's target, a file's text, or None for anything else."""
        f = self.inst / rel
        return os.readlink(f) if f.is_symlink() else f.read_text() if f.is_file() else None

    def assert_held(self, path, in_the_way, version="v97.0.0", mine=None):
        """What is in the way stays. The dry run and the apply name it and list the path for review.
        mine: the owner's file, when a folder (a name that ends in "/") is what is in the way."""
        before = self.on_disk(mine or in_the_way)
        self.assertIsNotNone(before)
        out = self.dry_run()
        code, applied = self.apply()
        self.assertEqual(self.on_disk(mine or in_the_way), before, applied)
        self.assertEqual(code, 0, applied)
        for text in (out, applied):
            self.assertIn(f"  {path}  (in the way: {in_the_way})\n", text)
            self.assertIn(f"\n  {path}\n", text.split("need review before being applied", 1)[-1])
            self.assertNotIn("never committed", text)
        self.assertEqual(self.recorded(), version)

    def release_adding_a_folder(self):
        (self.src / PLACE).mkdir()
        (self.src / UNDER).write_text("from the template\n")
        self.release("v97.0.1")

    def test_a_an_uncommitted_file_where_the_release_needs_a_folder_stays(self):
        self.release_adding_a_folder()
        (self.inst / PLACE).write_text(MINE)
        self.assert_held(UNDER, PLACE)
        # Once it is moved, the next run delivers the release.
        (self.inst / PLACE).rename(self.inst / "runtime" / "moved.md")
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual((self.inst / UNDER).read_text(), "from the template\n")
        self.assertEqual(self.recorded(), "v97.0.1")
        # The owner takes it out again. The next release leaves it as it was, so nothing is written there
        # and nothing is in the way.
        git(self.inst, "rm", "-q", "--", UNDER)
        git(self.inst, "commit", "-qm", "owner: remove")
        (self.inst / PLACE).write_text(MINE)
        self.release("v97.0.2", CHANGED)
        self.assertNotIn("in the way", self.dry_run())
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.recorded(), "v97.0.2")
        self.assertEqual((self.inst / PLACE).read_text(), MINE)

    def test_b_a_committed_file_where_the_release_needs_a_folder_stays(self):
        self.release_adding_a_folder()
        (self.inst / PLACE).write_text(MINE)
        git(self.inst, "add", "--", PLACE)
        git(self.inst, "commit", "-qm", "owner: my notes")
        self.assertIn(f"will be KEPT, not deleted:\n  {PLACE}\n", self.dry_run())
        self.assert_held(UNDER, PLACE)
        self.assertEqual(git(self.inst, "status", "--porcelain"), "")

    def test_c_a_link_where_the_release_needs_a_folder_stays(self):
        self.release_adding_a_folder()
        elsewhere = self.inst.parent / "elsewhere"
        elsewhere.mkdir()
        (self.inst / PLACE).symlink_to(elsewhere)
        self.assert_held(UNDER, PLACE)
        self.assertEqual(list(elsewhere.iterdir()), [])

    def release_turning_its_folder_into_a_file(self):
        self.release_adding_a_folder()
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        (self.src / UNDER).unlink()
        (self.src / PLACE).rmdir()
        (self.src / PLACE).write_text("a file now\n")
        self.release("v97.0.2")

    def test_d_a_file_in_a_folder_the_release_turns_into_a_file_stays(self):
        """A committed file, then the same file uncommitted. The release's own file there is not in the way."""
        self.release_turning_its_folder_into_a_file()
        self.assertNotIn("in the way", self.dry_run())
        mine = f"{PLACE}/z-mine.md"
        (self.inst / mine).write_text(MINE)
        git(self.inst, "add", "--", mine)
        git(self.inst, "commit", "-qm", "owner: my notes")
        self.assert_held(PLACE, f"{PLACE}/", version="v97.0.1", mine=mine)
        git(self.inst, "rm", "-q", "--cached", "--", mine)
        git(self.inst, "commit", "-qm", "owner: no longer in git")
        self.assert_held(PLACE, f"{PLACE}/", version="v97.0.1", mine=mine)

    def test_e_a_run_that_stops_partway_leaves_an_equal_file_of_the_owners(self):
        gone = "templates/QUESTIONS.template.md"
        (self.src / gone).unlink()
        also = "runtime/also-added.md"
        (self.src / also).write_text("the same text\n")
        self.release_adding("v97.0.1", "the same text\n")
        for rel in (NEW, also):
            (self.inst / rel).write_text("the same text\n")
        folder = (self.inst / gone).parent
        self.addCleanup(os.chmod, folder, folder.stat().st_mode)
        os.chmod(folder, 0o555)                                # git cannot remove a file in here
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("Upgrade stopped: git could not remove the files this release deletes", out)
        for rel in (NEW, also):
            self.assertEqual(self.on_disk(rel), "the same text\n", f"the owner's {rel} is gone")
        self.assertNotIn("put back as they were", out)         # git had touched no other file
        self.assertEqual(git(self.inst, "status", "--porcelain"), f"?? {NEW}\n?? {also}\n")

    # Review of W9, F1: only the first file in a folder was named, so moving it left the others to be lost.
    def move_what_is_named_and_take_the_release(self, committed):
        """The steps of /perma-upgrade, to the letter, for two files in a folder where the release adds a file."""
        (self.src / PLACE).write_text("from the template\n")
        self.release("v97.0.1")
        (self.inst / PLACE).mkdir()
        mine = {name: f"mine: {name}\n" for name in ("one.md", "two.md")}
        for name, text in mine.items():
            (self.inst / PLACE / name).write_text(text)
        for name in committed:
            git(self.inst, "add", "--", f"{PLACE}/{name}")
            git(self.inst, "commit", "-qm", "owner: my notes")
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual({n: self.on_disk(f"{PLACE}/{n}") for n in mine}, mine)
        named = re.search(rf"^  {PLACE}  \(in the way: (.*)\)$", self.dry_run(), re.M).group(1)
        moved = self.inst / "moved"
        (self.inst / named).rename(moved)
        self.assertEqual({n: self.on_disk(f"moved/{n}") for n in mine}, mine, f"only {named} was named")
        if committed:
            git(self.inst, "commit", "-qam", "owner: move")
        self.assertNotIn("in the way", self.dry_run())
        git(self.inst, "checkout", "-q", "v97.0.1", "--", PLACE)
        self.assertEqual(self.on_disk(PLACE), "from the template\n")
        self.assertEqual({n: self.on_disk(f"moved/{n}") for n in mine}, mine)

    def test_f_two_uncommitted_files_in_a_folder_in_the_way(self):
        self.move_what_is_named_and_take_the_release(committed=())

    def test_g_a_committed_and_an_uncommitted_file_in_a_folder_in_the_way(self):
        self.move_what_is_named_and_take_the_release(committed=("one.md",))

    # Review of W9, F6: what the script already did right, and no test held.
    def test_h_an_ignored_file_in_a_folder_the_release_turns_into_a_file_stays(self):
        self.release_turning_its_folder_into_a_file()
        mine = f"{PLACE}/tool"                                  # the start of the release's tool.sh, on purpose
        (self.inst / ".git" / "info" / "exclude").write_text(f"{mine}\n")
        (self.inst / mine).write_text(MINE)
        self.assert_held(PLACE, f"{PLACE}/", version="v97.0.1", mine=mine)

    def test_i_a_file_two_folders_up_stays(self):
        (self.src / PLACE / "deep").mkdir(parents=True)
        (self.src / PLACE / "deep" / "tool.sh").write_text("from the template\n")
        self.release("v97.0.1")
        (self.inst / PLACE).write_text(MINE)
        self.assert_held(f"{PLACE}/deep/tool.sh", PLACE)

    def test_j_a_link_to_a_folder_at_the_exact_path_is_a_file_of_the_owners(self):
        self.release_adding("v97.0.1", "from the template\n")
        (self.inst / NEW).symlink_to(self.inst.parent)
        out = self.dry_run()
        self.assertIn(f"never committed, sit at a path this release adds. They are flagged for review below, "
                      f"not overwritten:\n  {NEW}\n", out)
        self.assertNotIn("in the way", out)
        self.apply()
        self.assertEqual(self.on_disk(NEW), str(self.inst.parent))

    def test_k_a_path_already_in_review_is_listed_once(self):
        self.release_adding_a_folder()
        (self.inst / PLACE).write_text(MINE)
        (self.inst / "_meta" / "VERSION").write_text("")        # no version: every file is in review
        out = self.dry_run()
        self.assertIn("in the way", out)
        self.assertEqual(out.splitlines().count(f"  {UNDER}"), 1, out)


if __name__ == "__main__":
    unittest.main()
