"""update.sh --apply leaves the owner's uncommitted files alone (review 2026-12-04, S-2 and S-7).

S-2: a file of the owner's, never committed, at a path a release adds was replaced by the checkout and
lost; the dry run listed the path as a plain addition. S-7: the upgrade commit staged every untracked
file under the machinery paths (a draft in design/, the per-install settings in runtime/) as
"machinery refreshed". Standard library only; the fixture is shared with test_update_failures_reported.
"""
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import CHANGED, UpgradeFixture, git

NEW = "runtime/added-by-release.md"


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


if __name__ == "__main__":
    unittest.main()
