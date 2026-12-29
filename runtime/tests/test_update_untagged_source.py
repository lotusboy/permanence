"""update.sh from a source with no tags (review 2026-12-04, S-23). With no tag to name the target,
update.sh recorded the literal text "FETCH_HEAD" as the installed version. On the next run that name
meant whatever had just been fetched, so the recorded version and the target were the same commit, and
every later template change read as the owner's own. Now the commit id is recorded. Standard library
only; the fixture is shared with test_update_failures_reported."""
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import CHANGED, UpgradeFixture, git


class UntaggedSource(UpgradeFixture):
    def untagged_change(self, label):
        with open(self.src / CHANGED, "a") as f:
            f.write(f"\n# {label}\n")
        git(self.src, "commit", "-qam", label)
        return git(self.src, "rev-parse", "HEAD").strip()

    def test_the_commit_id_is_recorded_and_each_later_change_still_arrives(self):
        for repo in (self.src, self.inst):
            git(repo, "tag", "-d", "v97.0.0")
        # An install that already records a commit id, as this fix does. (An install recording a tag
        # name its source does not have is the finding's other half, not fixed here.)
        (self.inst / "_meta" / "VERSION").write_text(git(self.inst, "rev-parse", "HEAD").strip())
        git(self.inst, "commit", "-qam", "record the commit id")
        first = self.untagged_change("first untagged change")
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.recorded(), first)
        self.assertRegex(self.recorded(), r"^[0-9a-f]{40}$")
        second = self.untagged_change("second untagged change")
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertNotIn("need review", out)                   # the template's change is not "yours"
        self.assertEqual(self.recorded(), second)
        self.assertIn("# second untagged change", (self.inst / CHANGED).read_text())
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertIn("Already up to date", out)


class ChangedSource(UpgradeFixture):
    def test_a_dry_run_points_an_existing_machinery_remote_at_the_new_source(self):
        """W16 review, F9: with the line that does this taken out, every test passed. The run then read
        the old source and named its releases."""
        old = self.src.parent / "old-source"
        git(self.src.parent, "clone", "-q", str(self.src), str(old))
        git(self.inst, "remote", "add", "_machinery", str(old))
        self.release("v97.0.1", CHANGED)                       # only the new source has it
        p = subprocess.run(["bash", str(self.inst / "runtime" / "update.sh")],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(git(self.inst, "remote", "get-url", "_machinery").strip(), str(self.src))
        self.assertEqual(git(self.inst, "rev-parse", "refs/remotes/_machinery/main"),
                         git(self.src, "rev-parse", "HEAD"))
        self.assertIn("v97.0.1", p.stdout)


if __name__ == "__main__":
    unittest.main()
