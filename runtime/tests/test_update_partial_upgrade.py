"""After an upgrade that held a customised file back, the next upgrade holds only what the owner changed
(review 2026-12-24, S-2). The recorded version stays at the old release while a file is held, so every
file that upgrade delivered differed from the recorded version's copy, and the next release that touched
one listed it as "customized locally". Standard library only; the fixture is shared with
test_update_failures_reported.
"""
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import CHANGED, UpgradeFixture, git

A = CHANGED                                 # the owner customised it
B = "docs/TOOL-SUPPORT.md"                  # the owner never touched it
C = "docs/TOOLS.md"                         # the same, and a later release removes it
ADDED = "runtime/added-by-release.md"       # the held upgrade adds it
REMOVED = "docs/UPGRADE.md"                 # the held upgrade removes it
OWNER_REMOVED = "templates/QUESTIONS.template.md"   # the owner removed it before that release did


class PartialUpgrade(UpgradeFixture):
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

    def edit(self, repo, rel, line):
        with open(repo / rel, "a") as f:
            f.write(f"\n{line}\n")

    def for_review(self, out):
        """The paths listed under the "need review" line."""
        lines = iter(out.splitlines())
        if not any("need review before being applied" in line for line in lines):
            return []
        paths = []
        for line in lines:
            if not line.startswith("  "):
                break
            paths.append(line.strip())
        return sorted(paths)

    def dry_run(self):
        p = subprocess.run(["bash", str(self.inst / "runtime" / "update.sh")],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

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


if __name__ == "__main__":
    unittest.main()
