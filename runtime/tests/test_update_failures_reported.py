"""update.sh --apply stops and says so when git fails; it never follows a failure with a success line
(review 2026-12-04, S-3 and S-5). Before v1.17.5 a failed checkout was hidden: the new version was
recorded and the files that never arrived were listed as "yours" for good. A failed commit printed
"committed" and exited 0. Standard library only. A scratch template and a scratch install, both copies
of this checkout; the scheduler tools are stubs."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHANGED = "runtime/roles/pm.md"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.email=ci@example.com", "-c", "user.name=CI",
                           *args], capture_output=True, text=True, check=True).stdout


class UpgradeFixture(unittest.TestCase):
    """A scratch template at v97.0.0 and a scratch install of it; shared with test_update_untracked_files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)                      # runs after any later cleanup
        base = Path(os.path.realpath(self.tmp.name))
        self.src, self.inst, home, stubs = base / "src", base / "install", base / "home", base / "bin"
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard"],
                               capture_output=True, text=True, check=True).stdout.split("\n")
        for rel in filter(None, files):
            f = ROOT / rel
            if f.is_file() and "__pycache__" not in rel:
                (self.src / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, self.src / rel)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.src)], check=True)
        self.release("v97.0.0")
        subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "-q", "--branch", "v97.0.0",
                        str(self.src), str(self.inst)], check=True)
        git(self.inst, "checkout", "-q", "-B", "main")
        git(self.inst, "config", "user.email", "ci@example.com")
        git(self.inst, "config", "user.name", "CI")
        home.mkdir()
        stubs.mkdir()
        for tool in ("launchctl", "crontab", "schtasks"):   # no real scheduler is touched
            (stubs / tool).write_text("#!/bin/sh\nexit 0\n")
            (stubs / tool).chmod(0o755)
        self.env = {"HOME": str(home), "PERMA_DIR": str(self.inst), "PERMA_UPDATE_SOURCE": str(self.src),
                    "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"}

    def release(self, version, change=None):
        """The template's next release. change: a repo-relative file that gets one more line."""
        if change:
            with open(self.src / change, "a") as f:
                f.write(f"\n# changed in {version}\n")
        (self.src / "_meta" / "VERSION").write_text(version)
        git(self.src, "add", "-A")
        git(self.src, "commit", "-qm", version)
        git(self.src, "tag", version)

    def apply(self):
        p = subprocess.run(["bash", str(self.inst / "runtime" / "update.sh"), "--apply"],
                           capture_output=True, text=True, env=self.env)
        return p.returncode, p.stdout + p.stderr

    def recorded(self):
        return (self.inst / "_meta" / "VERSION").read_text().strip()

    def commit_fails(self):
        """Every commit in the install fails, as a blocking pre-commit hook or a missing identity would."""
        git(self.inst, "config", "commit.gpgsign", "true")
        git(self.inst, "config", "gpg.program", "false")


class UpdateFailuresReported(UpgradeFixture):
    def test_a_failed_checkout_stops_the_run_and_records_nothing(self):
        self.release("v97.0.1", CHANGED)
        before = git(self.inst, "rev-parse", "HEAD")
        lock = self.inst / ".git" / "index.lock"   # a git process that was stopped left its lock
        lock.write_text("")
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("Upgrade stopped: git could not write the new machinery files", out)
        self.assertIn("index.lock", out)                       # git's own message is shown
        self.assertNotIn("✅", out)
        self.assertNotIn("re-running install.sh", out)
        self.assertEqual(self.recorded(), "v97.0.0")
        self.assertEqual(git(self.inst, "rev-parse", "HEAD"), before)
        # Once the cause is gone, the next run delivers the release; nothing is left listed as "yours".
        lock.unlink()
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.recorded(), "v97.0.1")
        self.assertEqual(git(self.inst, "diff", "HEAD", "v97.0.1", "--", "runtime"), "")

    def test_a_checkout_that_fails_partway_is_put_back_and_the_next_run_finishes(self):
        """PR #51 review: git wrote one file, then failed on another. Before the undo, the next run
        refused over the staged files, and committing them left a stale working copy that the run
        after that refused too."""
        with open(self.src / "runtime/commands/perma-brief.md", "a") as f:
            f.write("\n# changed in v97.0.1\n")
        (self.src / "runtime/commands/added-by-release.md").write_text("new in v97.0.1\n")
        self.release("v97.0.1", CHANGED)                       # commands/ is written before roles/
        before = git(self.inst, "rev-parse", "HEAD")
        roles = self.inst / "runtime" / "roles"
        os.chmod(roles, 0o555)                                 # git cannot replace a file in here
        self.addCleanup(os.chmod, roles, 0o755)
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("Upgrade stopped: git could not write the new machinery files", out)
        self.assertIn("were put back as they were", out)
        self.assertNotIn("✅", out)
        self.assertEqual(self.recorded(), "v97.0.0")
        self.assertEqual(git(self.inst, "rev-parse", "HEAD"), before)
        self.assertEqual(git(self.inst, "status", "--short", "--", "runtime"), "")   # nothing left behind
        self.assertFalse((self.inst / "runtime/commands/added-by-release.md").exists())
        os.chmod(roles, 0o755)
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.recorded(), "v97.0.1")
        self.assertEqual(git(self.inst, "diff", "HEAD", "v97.0.1", "--", "runtime"), "")

    def test_a_failed_commit_is_reported_and_the_changes_stay_staged(self):
        self.release("v97.0.1", CHANGED)
        before = git(self.inst, "rev-parse", "HEAD")
        self.commit_fails()
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("Upgrade not committed: git commit failed", out)
        self.assertNotIn("✅", out)
        self.assertEqual(git(self.inst, "rev-parse", "HEAD"), before)
        self.assertIn(CHANGED, git(self.inst, "diff", "--cached", "--name-only"))
        # The printed command finishes the upgrade once the cause is fixed.
        git(self.inst, "config", "commit.gpgsign", "false")
        cmd = next(line.strip() for line in out.splitlines() if line.strip().startswith("git -C "))
        subprocess.run(cmd, shell=True, check=True, capture_output=True, env=dict(os.environ, **self.env))
        self.assertEqual(git(self.inst, "show", "HEAD:_meta/VERSION").strip(), "v97.0.1")
        code, out = self.apply()
        self.assertEqual(code, 0, out)
        self.assertIn("Already up to date", out)

    def test_a_failed_commit_when_only_the_version_is_recorded(self):
        self.release("v97.0.1")                                 # no machinery file changed
        self.commit_fails()
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("Upgrade not committed", out)
        self.assertNotIn("✅", out)

    def test_a_failed_commit_after_update_sh_changed_stops_before_the_restart(self):
        self.release("v97.0.1", "runtime/update.sh")
        self.commit_fails()
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("Upgrade not committed", out)
        self.assertNotIn("re-checking with the updated script", out)
        self.assertNotIn("✅", out)
        self.assertEqual(self.recorded(), "v97.0.0")


if __name__ == "__main__":
    unittest.main()
