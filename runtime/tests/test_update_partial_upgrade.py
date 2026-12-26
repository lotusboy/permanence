"""After an upgrade that held a customised file back, the next upgrade holds only what the owner changed
(review 2026-12-24, S-2). The recorded version stays at the old release while a file is held, so every
file that upgrade delivered differed from the recorded version's copy, and the next release that touched
one listed it as "customized locally". Now such an upgrade records which release it delivered and which
files it held (RECORD). A file is the owner's when it differs from the copy last delivered; equal text in
some other release proves nothing (review of W7, F1 and F2). Standard library only; the fixture is shared
with test_update_failures_reported.
"""
import os
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import CHANGED, UpgradeFixture, git

A = CHANGED                                 # the owner customised it
B = "docs/TOOL-SUPPORT.md"                  # the owner never touched it
C = "docs/TOOLS.md"                         # the same, and a later release removes it
ADDED = "runtime/added-by-release.md"       # the held upgrade adds it
REMOVED = "docs/UPGRADE.md"                 # the held upgrade removes it
OWNER_REMOVED = "templates/QUESTIONS.template.md"   # the owner removed it before that release did
RECORD = "_meta/UPGRADE-HELD"               # what a held upgrade records


class Steps(UpgradeFixture):
    """One helper for each kind of step: the template's, the owner's, the upgrade's."""

    def edit(self, repo, rel, line):
        with open(repo / rel, "a") as f:
            f.write(f"\n{line}\n")

    def template(self, version, *changed, **kinds):
        """The next release: changed files get one more line; add= and drop= name one file each."""
        for rel in changed:
            self.edit(self.src, rel, f"# changed in {version}")
        if "add" in kinds:
            (self.src / kinds["add"]).write_text(f"added in {version}\n")
        if "drop" in kinds:
            (self.src / kinds["drop"]).unlink()
        self.release(version)

    def owner_edits(self, *rels):
        for rel in rels:
            self.edit(self.inst, rel, "the owner's own line")
        git(self.inst, "commit", "-qm", "owner: edit", "--", *rels)

    def owner_writes(self, rel, text):
        (self.inst / rel).write_text(text)
        git(self.inst, "add", "--", rel)
        git(self.inst, "commit", "--allow-empty", "-qm", "owner: write", "--", rel)

    def owner_takes(self, version, *rels):
        """The owner puts a release's copy in place: "Take theirs", or a return to an older copy."""
        git(self.inst, "fetch", "-q", "--tags", str(self.src))
        git(self.inst, "checkout", "-q", version, "--", *rels)
        git(self.inst, "commit", "-qm", f"owner: the copy of {version}", "--", *rels)

    def owner_removes(self, rel, *how):
        git(self.inst, "rm", "-q", rel)
        git(self.inst, "commit", "-q", *(how or ("-m", "owner: remove")))

    def upgrade(self):
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        return out

    def dry_run(self):
        p = subprocess.run(["bash", str(self.inst / "runtime" / "update.sh")],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def under(self, heading, out):
        """The paths listed under the line that holds the heading."""
        lines = iter(out.splitlines())
        if not any(heading in line for line in lines):
            return []
        paths = []
        for line in lines:
            if not line.startswith("  "):
                break
            paths.append(line.strip())
        return sorted(paths)

    def for_review(self, out):
        return self.under("need review before being applied", out)

    def record(self):
        """The record as committed, one list per line; None when there is none."""
        if not git(self.inst, "ls-tree", "HEAD", "--", RECORD):
            return None
        return [line.split("\t") for line in git(self.inst, "show", f"HEAD:{RECORD}").splitlines()]

    def edit_record(self, message):
        """The owner changes the record, not what it says, and commits that."""
        self.edit(self.inst, RECORD, "")
        git(self.inst, "commit", "-qm", message, "--", RECORD)

    def squash_everything(self):
        tree = git(self.inst, "write-tree").strip()
        git(self.inst, "reset", "-q", "--hard", git(self.inst, "commit-tree", tree, "-m", "import").strip())

    def assert_left_alone(self, rel, heading="need review before being applied"):
        """The dry run lists the path under the heading, and the apply leaves the owner's state as it is."""
        f = self.inst / rel
        before = f.read_text() if f.exists() else None
        self.assertIn(rel, self.under(heading, self.dry_run()))
        self.upgrade()
        self.assertEqual(f.read_text() if f.exists() else None, before)

    def assert_delivered(self, *rels):
        for rel in rels:
            self.assertEqual((self.inst / rel).read_text(), (self.src / rel).read_text())


class PartialUpgrade(Steps):
    def setUp(self):
        """v97.0.1 changes A, B and C, adds one file and removes two. Its upgrade holds A only."""
        super().setUp()
        self.edit(self.inst, A, "the owner's own line")
        (self.inst / OWNER_REMOVED).unlink()
        git(self.inst, "commit", "-qam", "customise A, remove a file")
        self.edit(self.src, B, "B in v97.0.1")
        self.edit(self.src, C, "C in v97.0.1")
        (self.src / ADDED).write_text("added in v97.0.1\n")
        for rel in (REMOVED, OWNER_REMOVED):
            (self.src / rel).unlink()
        self.release("v97.0.1", A)
        code, self.first = self.apply()
        self.assertEqual(code, 0, self.first)
        self.assertEqual(self.for_review(self.first), [A])
        for rel in (B, C, ADDED):
            self.assertEqual((self.inst / rel).read_text(), (self.src / rel).read_text())
        self.assertFalse((self.inst / REMOVED).exists())

    def test_a_a_file_the_held_upgrade_delivered_takes_the_next_change(self):
        (self.src / REMOVED).write_text("back in v97.0.2\n")   # the held upgrade removed it, not the owner
        self.release("v97.0.2", B)
        self.assertEqual(self.for_review(self.dry_run()), [A])
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        for rel in (B, REMOVED):
            self.assertEqual((self.inst / rel).read_text(), (self.src / rel).read_text())
        self.assertIn("the owner's own line", (self.inst / A).read_text())

    def test_b_a_file_the_held_upgrade_delivered_is_removed_with_the_release(self):
        for rel in (C, ADDED):
            (self.src / rel).unlink()
        self.release("v97.0.2")
        out = self.dry_run()
        self.assertEqual(self.for_review(out), [A])
        self.assertNotIn("file(s) you added", out)
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertFalse((self.inst / C).exists())             # the held upgrade brought a newer copy
        self.assertFalse((self.inst / ADDED).exists())         # the held upgrade brought the file itself
        self.assertIn("the owner's own line", (self.inst / A).read_text())

    def test_c_a_file_the_owner_changed_after_the_held_upgrade_is_still_held(self):
        for rel in (B, C, ADDED):
            self.edit(self.inst, rel, "the owner's later line")
        git(self.inst, "commit", "-qam", "edit three delivered files")
        for rel in (C, ADDED):
            (self.src / rel).unlink()
        (self.src / OWNER_REMOVED).write_text("back in v97.0.2\n")
        self.release("v97.0.2", B)
        out = self.dry_run()
        self.assertEqual(self.for_review(out), sorted([A, B, C, OWNER_REMOVED]))
        self.assertIn("1 file(s) you added", out)              # ADDED: kept, not deleted
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        for rel in (B, C, ADDED):
            self.assertIn("the owner's later line", (self.inst / rel).read_text())
        self.assertFalse((self.inst / OWNER_REMOVED).exists())

    def test_d_the_recorded_version_stays_while_a_file_is_held(self):
        self.assertIn("recorded version stays v97.0.0", self.first)
        self.assertEqual(self.recorded(), "v97.0.0")
        self.release("v97.0.2", B)
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.recorded(), "v97.0.0")


class OwnersChange(Steps):
    """What the owner did stays, and is listed, whatever text or commit subject it happens to have."""
    KEPT = "file(s) you added are not in the template"

    def setUp(self):
        super().setUp()
        self.owner_edits(A)

    # The owner's text equals some release's copy (F1).
    def test_the_owner_goes_back_to_an_earlier_release_of_a_delivered_file(self):
        self.template("v97.0.1", B)
        self.template("v97.0.2", A, B)
        self.upgrade()
        self.owner_takes("v97.0.1", B)
        self.assert_left_alone(B)                              # the same release again
        self.template("v97.0.3", B)
        self.assert_left_alone(B)

    def test_the_owner_goes_back_and_the_next_release_drops_the_file(self):
        self.template("v97.0.1", B)
        self.template("v97.0.2", A, B)
        self.upgrade()
        self.owner_takes("v97.0.1", B)
        self.template("v97.0.3", drop=B)
        self.assert_left_alone(B)

    def test_the_owner_restores_a_file_a_release_dropped(self):
        self.template("v97.0.1", A, add=ADDED)
        self.upgrade()
        self.template("v97.0.2", drop=ADDED)
        self.upgrade()
        self.owner_writes(ADDED, "added in v97.0.1\n")
        self.assert_left_alone(ADDED, self.KEPT)               # the same release again
        self.template("v97.0.3", B)
        self.assert_left_alone(ADDED, self.KEPT)

    # The owner's removal (F2, F3).
    def removed_file_returns(self, version, rel=REMOVED):
        self.template(version, add=rel)
        self.assert_left_alone(rel)
        self.assertFalse((self.inst / rel).exists())

    def test_a_removal_amended_into_the_upgrades_commit(self):
        self.template("v97.0.1", A)
        self.template("v97.0.2", B)
        self.upgrade()
        self.owner_removes(REMOVED, "--amend", "--no-edit")
        self.removed_file_returns("v97.0.3")

    def test_a_removal_in_a_commit_named_like_the_upgrades(self):
        self.template("v97.0.1", A)
        self.template("v97.0.2", B)
        self.upgrade()
        self.owner_removes(REMOVED, "-m", "perma-upgrade: the owner chose to drop docs/UPGRADE.md")
        self.removed_file_returns("v97.0.3")

    def restored_after_the_upgrade_removed_it(self):
        text = (self.src / REMOVED).read_text()
        self.template("v97.0.1", A, drop=REMOVED)
        self.upgrade()
        self.assertFalse((self.inst / REMOVED).exists())
        self.owner_writes(REMOVED, text)

    def test_a_removal_inside_a_merge_after_an_upgrade_removed_the_file_once(self):
        self.restored_after_the_upgrade_removed_it()
        git(self.inst, "checkout", "-q", "-b", "side")
        self.owner_writes("docs/n.md", "n\n")
        git(self.inst, "checkout", "-q", "main")
        git(self.inst, "merge", "-q", "--no-ff", "--no-commit", "side")
        self.owner_removes(REMOVED, "-m", "merge side, and drop the file")
        self.removed_file_returns("v97.0.2")

    def test_a_restore_and_a_removal_on_a_merged_branch(self):
        text = (self.src / REMOVED).read_text()
        self.template("v97.0.1", A, drop=REMOVED)
        self.upgrade()
        git(self.inst, "checkout", "-q", "-b", "side")
        self.owner_writes(REMOVED, text)
        self.owner_removes(REMOVED)
        git(self.inst, "checkout", "-q", "main")
        git(self.inst, "merge", "-q", "--no-ff", "--no-edit", "side")
        self.removed_file_returns("v97.0.2")

    def test_a_removal_after_a_restore_is_still_known_one_held_upgrade_later(self):
        self.restored_after_the_upgrade_removed_it()
        self.owner_removes(REMOVED)
        self.template("v97.0.2", B)
        self.upgrade()
        self.removed_file_returns("v97.0.3")

    # The same removal, after something was done to the record (F10).
    def restored_then_removed(self):
        self.restored_after_the_upgrade_removed_it()
        self.owner_removes(REMOVED)

    def test_a_removal_before_all_history_is_squashed(self):
        self.restored_then_removed()
        self.squash_everything()
        self.removed_file_returns("v97.0.2")

    def test_a_removal_before_the_owner_edits_the_record(self):
        self.restored_then_removed()
        self.edit_record("owner: the record")
        self.removed_file_returns("v97.0.2")

    def test_a_removal_before_the_owner_edits_the_record_under_the_upgrades_subject(self):
        self.restored_then_removed()
        self.edit_record("perma-upgrade: partial machinery update, 1 file(s) held for review (src)")
        self.removed_file_returns("v97.0.2")

    def test_a_removal_before_a_later_held_upgrade_is_reverted(self):
        self.restored_then_removed()
        self.template("v97.0.2", B)
        self.upgrade()
        git(self.inst, "revert", "--no-edit", "HEAD")
        self.removed_file_returns("v97.0.3")

    def test_a_removal_of_a_file_the_held_upgrade_added(self):
        self.template("v97.0.1", A, add=ADDED)
        self.upgrade()
        self.owner_removes(ADDED)
        self.removed_file_returns("v97.0.2", ADDED)


class NothingHeld(Steps):
    """No file was ever held, so there is no record: the recorded version decides, as it always did."""

    def test_the_owners_file_with_the_text_a_skipped_release_shipped_is_kept(self):
        self.owner_writes(ADDED, "added in v97.0.1\n")
        self.template("v97.0.1", B, add=ADDED)
        self.template("v97.0.2", B, drop=ADDED)
        self.assert_left_alone(ADDED, "file(s) you added are not in the template")

    def test_a_file_the_owner_took_early_from_a_later_release_is_listed(self):
        self.template("v97.0.1", B)
        self.owner_takes("v97.0.1", B)
        self.template("v97.0.2", B)
        self.assert_left_alone(B)

    def test_a_full_upgrade_leaves_no_record(self):
        self.template("v97.0.1", B)
        self.upgrade()
        self.assertEqual(self.recorded(), "v97.0.1")
        self.assertFalse((self.inst / RECORD).exists())


class HeldRecord(Steps):
    """The record itself: written with a held upgrade, followed by the next one, gone with the last file."""

    def setUp(self):
        super().setUp()
        self.owner_edits(A)

    def forget(self):
        """The install as a held upgrade by an earlier update.sh leaves it: no record."""
        if self.record() is not None:
            self.owner_removes(RECORD)

    def test_the_held_upgrades_own_commit_records_the_release_and_the_held_file(self):
        self.template("v97.0.1", A, B, drop=REMOVED)
        self.upgrade()
        self.assertEqual(self.record(), [["recorded", "v97.0.0"], ["delivered", "v97.0.1"],
                                         ["held", "v97.0.0", A], ["removed", "v97.0.1", REMOVED]])
        committed = git(self.inst, "show", "--name-only", "--format=", "HEAD").split()
        self.assertIn(B, committed)
        self.assertIn(RECORD, committed)
        self.assertEqual(self.recorded(), "v97.0.0")
        # The same run again changes nothing.
        head = git(self.inst, "rev-parse", "HEAD")
        self.assertIn("Nothing applied", self.upgrade())
        self.assertEqual(git(self.inst, "rev-parse", "HEAD"), head)

    def test_a_held_upgrade_that_also_changes_update_sh_is_recorded(self):
        self.template("v97.0.1", A, B, "runtime/update.sh")
        self.assertIn("re-checking with the updated script", self.upgrade())
        self.assertEqual(self.record()[1:], [["delivered", "v97.0.1"], ["held", "v97.0.0", A]])
        self.template("v97.0.2", B)
        self.assertEqual(self.for_review(self.dry_run()), [A])

    def test_three_held_upgrades_in_a_row(self):
        for i in (1, 2, 3):
            self.template(f"v97.0.{i}", A, B)
            self.assertEqual(self.for_review(self.dry_run()), [A])
            self.upgrade()
            self.assert_delivered(B)
            self.assertIn(["held", "v97.0.0", A], self.record())    # still based on the first release
        self.assertEqual(self.recorded(), "v97.0.0")

    def test_a_file_held_later_is_recorded_with_the_release_it_is_based_on(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.owner_edits(B)
        self.template("v97.0.2", B)
        self.assert_left_alone(B)
        self.assertIn(["held", "v97.0.1", B], self.record())
        self.template("v97.0.3", C)
        self.assert_left_alone(B)                              # held again, though v97.0.3 left it alone
        self.owner_takes("v97.0.1", B)                         # the edit is undone: the base, untouched
        self.assertEqual(self.for_review(self.dry_run()), [A])
        self.upgrade()
        self.assert_delivered(B)

    def test_take_theirs_on_one_of_two_held_files(self):
        self.owner_edits(B)
        self.template("v97.0.1", A, B)
        self.assertEqual(self.for_review(self.upgrade()), sorted([A, B]))
        self.owner_takes("v97.0.1", B)
        self.template("v97.0.2", A, B)
        self.assertEqual(self.for_review(self.dry_run()), [A])
        self.upgrade()
        self.assert_delivered(B)
        self.assertEqual([line for line in self.record() if line[0] == "held"], [["held", "v97.0.0", A]])

    def test_take_theirs_amended_into_the_upgrades_commit(self):
        """/perma-upgrade, Phase 5: "add it to the same commit". The record stays trusted."""
        self.owner_edits(B)
        self.template("v97.0.1", A, B, C)
        self.upgrade()
        git(self.inst, "checkout", "-q", "v97.0.1", "--", B)
        git(self.inst, "commit", "-q", "--amend", "--no-edit")
        self.template("v97.0.2", B, C)
        self.assertEqual(self.for_review(self.dry_run()), [A])

    def test_the_last_held_file_is_resolved_and_the_record_goes(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.assertIsNotNone(self.record())
        self.owner_takes("v97.0.1", A)                         # everything matches the release now
        self.upgrade()
        self.assertEqual(self.recorded(), "v97.0.1")
        self.assertIsNone(self.record())
        self.assertFalse((self.inst / RECORD).exists())

    def test_the_last_held_file_is_resolved_and_the_next_release_lands_in_full(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.assertIsNotNone(self.record())
        self.owner_takes("v97.0.1", A)
        self.template("v97.0.2", A, B)
        self.assertEqual(self.for_review(self.upgrade()), [])
        self.assert_delivered(A, B)
        self.assertEqual(self.recorded(), "v97.0.2")
        self.assertIsNone(self.record())
        self.assertEqual(git(self.inst, "status", "--porcelain"), "")

    def test_with_no_record_the_recorded_version_decides_and_take_theirs_ends_it(self):
        self.template("v97.0.1", A, B, C)
        self.upgrade()
        self.forget()
        self.template("v97.0.2", B, drop=C)
        for rel in (A, B, C):                                  # B and C: one last false entry each
            self.assert_left_alone(rel)
        self.owner_takes("v97.0.2", B)
        self.template("v97.0.3", B)
        self.assertNotIn(B, self.for_review(self.dry_run()))
        self.upgrade()
        self.assert_delivered(B)

    def test_a_record_made_under_another_recorded_version_is_not_used(self):
        """An older update.sh moves the version and leaves the record behind."""
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", A, B)
        self.owner_takes("v97.0.2", A, B)
        (self.inst / "_meta/VERSION").write_text("v97.0.2")
        git(self.inst, "commit", "-qam", "as an older update.sh would")
        self.owner_takes("v97.0.1", B)
        self.template("v97.0.3", B)
        self.assert_left_alone(B)

    def test_a_record_is_not_used_after_an_older_update_sh_held_files_back(self):
        """An older update.sh, put back by the owner, delivers a release and does not touch the record."""
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", A, B)
        git(self.inst, "fetch", "-q", "--tags", str(self.src))
        git(self.inst, "checkout", "-q", "v97.0.2", "--", B)
        git(self.inst, "commit", "-qm", "perma-upgrade: partial machinery update, 1 file(s) left for review (src)")
        self.owner_takes("v97.0.1", B)
        self.template("v97.0.3", B)
        self.assert_left_alone(B)

    def test_a_record_is_not_used_after_an_older_update_sh_stopped_between_its_passes(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", A, B)
        git(self.inst, "fetch", "-q", "--tags", str(self.src))
        git(self.inst, "checkout", "-q", "v97.0.2", "--", B)
        git(self.inst, "commit", "-qm",
            "perma-upgrade: machinery refreshed (update.sh itself changed — continuing with the updated script) (src)")
        self.owner_takes("v97.0.1", B)
        self.template("v97.0.3", B)
        self.assert_left_alone(B)

    # A record that would no longer be true is not left in force (F9).
    def test_an_upgrade_that_stops_between_its_two_passes_leaves_no_record_in_force(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        script = self.src / "runtime/update.sh"
        script.write_text(script.read_text().replace(
            "set -uo pipefail\n", 'set -uo pipefail\n[ -e "$HOME/stop" ] && { echo "Fetch failed"; exit 1; }\n', 1))
        self.template("v97.0.2", A, B)
        stop = self.inst.parent / "home" / "stop"
        stop.write_text("")
        code, out = self.apply()
        stop.unlink()
        self.assertEqual(code, 1, out)
        self.assertIn("re-checking with the updated script", out)
        self.assert_delivered(B)                               # the first pass brought v97.0.2's copy
        self.owner_takes("v97.0.1", B)
        self.assert_left_alone(B)

    def test_the_second_pass_still_goes_by_the_earlier_record(self):
        self.template("v97.0.1", A, B, drop=REMOVED)
        self.upgrade()
        self.owner_edits(B)
        self.template("v97.0.2", A, B, "runtime/update.sh")
        self.assertIn("re-checking with the updated script", self.upgrade())
        self.assertEqual(self.record(), [["recorded", "v97.0.0"], ["delivered", "v97.0.2"], ["held", "v97.0.1", B],
                                         ["held", "v97.0.0", A], ["removed", "v97.0.1", REMOVED]])

    def lock(self, path, mode):
        old = path.stat().st_mode
        os.chmod(path, mode)
        self.addCleanup(os.chmod, path, old)

    def assert_stopped(self):
        head = git(self.inst, "rev-parse", "HEAD")
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("❌ Upgrade", out)
        self.assertIn(RECORD, out)
        self.assertNotIn("✅", out)
        self.assertEqual(git(self.inst, "rev-parse", "HEAD"), head)

    def test_a_record_that_cannot_be_replaced_stops_the_upgrade(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", A, B)
        self.lock(self.inst / RECORD, 0o444)
        self.lock(self.inst / "_meta", 0o555)
        self.assert_stopped()
        self.assertEqual(git(self.inst, "status", "--porcelain"), "")    # the files are put back

    def test_a_record_that_cannot_be_written_stops_the_upgrade(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", A)                            # nothing to apply, only the record to write
        self.lock(self.inst / RECORD, 0o444)
        self.assert_stopped()

    # The advice printed when the files have landed and the commit has not, followed to the letter (W8).
    LOCK = ': > "$PERMA_DIR/.git/index.lock"'
    OWNERS_WORK = [" M notes/log.md", "?? design/mine.md"]     # an open edit, a file never committed

    def install_meets(self, fault):
        """From the next release on, install.sh runs the fault, but only while advice() says so."""
        script = self.src / "runtime/install.sh"
        script.write_text(script.read_text().replace("set -u\n", f'set -u\n[ -e "$HOME/fault" ] && {{ {fault}; }}\n', 1))

    def advice(self, what_failed):
        """The upgrade stops, with the owner's own work open beside it. The lines after the failure."""
        (self.inst / "notes").mkdir()
        self.owner_writes("notes/log.md", "a log\n")
        self.edit(self.inst, "notes/log.md", "half a thought")
        (self.inst / "design/mine.md").write_text("never committed\n")
        flag = self.inst.parent / "home" / "fault"
        flag.write_text("")
        code, out = self.apply()
        flag.unlink()
        self.assertEqual(code, 1, out)
        self.assertNotIn("✅", out)
        self.assertIn(f"❌ Upgrade not committed: {what_failed} failed", out)
        return out.split("❌ Upgrade not committed")[1].splitlines()

    def commands(self, advice):
        return [line for line in advice if line.strip().startswith(("git -C ", "for "))]

    def follow_the_advice(self, what_failed, mend, owners=OWNERS_WORK):
        """The owner mends the fault, then runs each printed command. Only the owner's work stays open."""
        advice = self.advice(what_failed)
        mend()
        for line in self.commands(advice):
            subprocess.run(line, shell=True, capture_output=True, env=self.env)
        self.assertEqual(git(self.inst, "status", "--porcelain").splitlines(), owners)

    def the_record_cannot_be_written(self):
        self.install_meets('mkdir "$PERMA_DIR/_meta/UPGRADE-HELD"')
        self.template("v97.0.2", A, B)
        self.follow_the_advice(f"writing {RECORD}", (self.inst / RECORD).rmdir)
        self.assert_delivered(B)
        self.assertIsNone(self.record())

    def unlock(self):
        (self.inst / ".git" / "index.lock").unlink()

    def git_add_fails(self):
        self.install_meets(self.LOCK)
        self.template("v97.0.2", A, B)
        self.follow_the_advice("git add", self.unlock)
        self.assert_delivered(B)
        self.assertIsNone(self.record())

    def test_the_advice_after_a_failed_record_write_leaves_no_earlier_record(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.the_record_cannot_be_written()
        self.owner_takes("v97.0.1", B)
        self.assert_left_alone(B)

    def test_the_advice_after_a_failed_record_write_on_a_first_held_upgrade(self):
        self.template("v97.0.1", A, B)                         # never installed, so there is no record yet
        self.the_record_cannot_be_written()
        self.owner_takes("v97.0.1", B)
        self.assert_left_alone(B)

    def test_the_advice_after_a_failed_git_add_leaves_no_earlier_record(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.git_add_fails()
        self.owner_takes("v97.0.1", B)
        self.assert_left_alone(B)

    def test_the_advice_after_a_failed_git_add_commits_the_version_too(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.owner_takes("v97.0.1", A)                         # nothing is held any more
        self.git_add_fails()
        self.assertEqual(git(self.inst, "show", "HEAD:_meta/VERSION"), "v97.0.2")

    def test_the_advice_after_a_failed_git_add_covers_the_lines_install_sh_added_to_gitignore(self):
        ignore = (self.inst / ".gitignore").read_text()
        self.owner_writes(".gitignore", ignore.replace(".pytest_cache/\n", ""))
        self.install_meets(self.LOCK)
        self.template("v97.0.1", B)
        self.follow_the_advice("git add", self.unlock)
        self.assertIn(".pytest_cache/\n", git(self.inst, "show", "HEAD:.gitignore"))

    def test_the_advice_leaves_the_owners_open_edit_of_gitignore_alone(self):
        self.edit(self.inst, ".gitignore", "half-a-rule")
        self.install_meets(self.LOCK)
        self.template("v97.0.1", B)
        self.follow_the_advice("git add", self.unlock, [" M .gitignore", *self.OWNERS_WORK])

    def the_owner_stops_tracking_the_version(self):
        git(self.inst, "rm", "-q", "--cached", "_meta/VERSION")
        git(self.inst, "commit", "-qm", "owner: stop tracking the version")

    def test_the_advice_after_a_failed_git_add_of_a_version_git_does_not_know(self):
        self.the_owner_stops_tracking_the_version()
        self.install_meets(self.LOCK)
        self.template("v97.0.1", B)
        self.follow_the_advice("git add", self.unlock)
        self.assertEqual(git(self.inst, "show", "HEAD:_meta/VERSION"), "v97.0.1")

    def test_the_advice_never_commits_a_version_file_the_upgrade_did_not_write(self):
        self.the_owner_stops_tracking_the_version()
        self.install_meets(self.LOCK)
        self.template("v97.0.1", A, B)                         # A is held, so the version stays
        self.follow_the_advice("git add", self.unlock, [" M notes/log.md", "?? _meta/VERSION", "?? design/mine.md"])

    def test_the_advice_after_a_failed_removal_of_the_record_stages_first(self):
        self.install_meets(f'chmod 555 "$PERMA_DIR/_meta"; chmod +x "$PERMA_DIR/{B}"')
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.owner_takes("v97.0.1", A)                         # nothing is held any more: the record goes
        self.addCleanup(os.chmod, self.inst / "_meta", 0o755)
        self.follow_the_advice(f"removing {RECORD}", lambda: os.chmod(self.inst / "_meta", 0o755))
        self.assertEqual(git(self.inst, "show", "HEAD:_meta/VERSION"), "v97.0.1")
        self.template("v97.0.2", B)
        self.assertEqual(self.for_review(self.upgrade()), [])
        self.assertIsNone(self.record())

    def assert_only_a_new_run_is_advised(self, what_failed):
        advice = self.advice(what_failed)
        self.assertEqual(self.commands(advice), [])
        self.assertNotIn("in place", "\n".join(advice))
        self.assertIn("--apply again", "\n".join(advice))

    def nothing_to_apply(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", A)

    def test_the_advice_when_nothing_was_applied_and_the_record_cannot_be_written(self):
        self.nothing_to_apply()
        self.lock(self.inst / RECORD, 0o444)
        before = self.record()
        self.assert_only_a_new_run_is_advised(f"writing {RECORD}")
        self.assertEqual(self.record(), before)                # it still says what is in place
        os.chmod(self.inst / RECORD, 0o644)
        self.upgrade()
        self.assertIn(["delivered", "v97.0.2"], self.record())

    def test_the_advice_when_nothing_was_applied_and_git_add_fails(self):
        self.install_meets(self.LOCK)
        self.nothing_to_apply()
        self.assert_only_a_new_run_is_advised("git add")
        self.unlock()
        self.upgrade()
        self.assertIn(["delivered", "v97.0.2"], self.record())

    def test_a_write_protected_record_is_replaced_and_true(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        os.chmod(self.inst / RECORD, 0o444)
        self.template("v97.0.2", A, B)
        self.upgrade()
        self.assertIn(["delivered", "v97.0.2"], self.record())
        self.owner_takes("v97.0.1", B)
        self.assert_left_alone(B)

    # What must not be asked: files the owner never touched (F13).
    def test_a_file_that_is_new_in_a_later_release_is_delivered(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", add=ADDED)
        self.assertEqual(self.for_review(self.upgrade()), [A])
        self.assert_delivered(ADDED)

    def test_a_file_an_upgrade_removed_returns_after_an_unrelated_commit(self):
        self.template("v97.0.1", A, drop=REMOVED)
        self.upgrade()
        self.owner_writes("docs/n.md", "n\n")
        self.template("v97.0.2", add=REMOVED)
        self.assertEqual(self.for_review(self.upgrade()), [A])
        self.assert_delivered(REMOVED)
        self.assertNotIn("removed", [line[0] for line in self.record()])

    def test_a_held_upgrade_by_an_older_update_sh_before_the_record_does_not_count_against_it(self):
        git(self.inst, "commit", "-q", "--allow-empty", "-m",
            "perma-upgrade: partial machinery update, 1 file(s) left for review (src)")
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", B)
        self.assertEqual(self.for_review(self.dry_run()), [A])

    def test_a_source_with_no_tags_gets_a_record_too(self):
        for repo in (self.src, self.inst):
            git(repo, "tag", "-d", "v97.0.0")
        self.owner_writes("_meta/VERSION", git(self.inst, "rev-parse", "HEAD~1").strip())   # before the edit of A
        for label in ("one", "two"):
            for rel in (A, B):
                self.edit(self.src, rel, label)
            git(self.src, "commit", "-qam", label)
            self.assertEqual(self.for_review(self.upgrade()), [A])
            self.assert_delivered(B)

    def test_each_held_file_keeps_its_own_base(self):
        self.template("v97.0.1", A, OWNER_REMOVED)             # a path that sorts after A
        self.upgrade()
        self.owner_edits(OWNER_REMOVED)
        self.template("v97.0.2", OWNER_REMOVED)
        self.assertEqual(self.for_review(self.upgrade()), [A, OWNER_REMOVED])
        self.owner_takes("v97.0.1", OWNER_REMOVED)             # the edit is undone
        self.assertEqual(self.for_review(self.dry_run()), [A])

    def test_the_committed_record_counts_not_the_working_copy(self):
        self.template("v97.0.1", A, B)
        self.upgrade()
        (self.inst / RECORD).unlink()
        self.template("v97.0.2", B)
        self.assertEqual(self.for_review(self.dry_run()), [A])

    def test_the_record_is_written_when_the_owner_ignores_the_meta_folder(self):
        self.owner_writes(".gitignore", (self.inst / ".gitignore").read_text() + "_meta/\n")
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.assertIn(["held", "v97.0.0", A], self.record())


if __name__ == "__main__":
    unittest.main()
