"""Review S-16: install.sh said "nightly consolidate: daily at 05:30" and "done." when no job was
scheduled, and always exited 0, so update.sh could not see a failed install.
Now schedule_task returns 0 (scheduled), 2 (skipped on purpose) or 1 (the scheduler refused it);
install.sh prints the consolidate line from that, counts a refusal as a failure and exits with its
failure flag; update.sh reports that failure after its commit and exits 1.
Standard library only. Scratch HOME and scratch copies of this checkout. The scheduler tools are stubs,
and the real ones are never reached. To get past the HOME guard without the real home folder, an `id`
stub makes the user name unreadable: the guard then acts as before (see test_schedule_home_guard)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from runtime.tests.test_update_failures_reported import CHANGED, UpgradeFixture

ROOT = Path(__file__).resolve().parents[2]
SCHEDULE = ROOT / "runtime" / "schedule-task.sh"
REAL_ID = subprocess.run(["sh", "-c", "command -v id"], capture_output=True, text=True).stdout.strip()


def stub_tools(folder, scheduler_exit, unreadable_name):
    """launchctl, crontab and schtasks exit with scheduler_exit. With unreadable_name, `id -un` fails."""
    folder.mkdir(exist_ok=True)
    for tool in ("launchctl", "crontab", "schtasks"):
        (folder / tool).write_text(f"#!/bin/sh\nexit {scheduler_exit}\n")
        (folder / tool).chmod(0o755)
    if unreadable_name:
        (folder / "id").write_text(f'#!/bin/sh\nif [ "$1" = -un ]; then exit 1; fi\nexec {REAL_ID} "$@"\n')
        (folder / "id").chmod(0o755)


@unittest.skipIf(sys.platform.startswith("win"), "the HOME guard is not checked on Windows")
class ScheduleTaskStatus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(os.path.realpath(self.tmp.name))
        self.home = self.base / "home"
        self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def schedule(self, scheduler_exit, unreadable_name):
        stubs = self.base / "bin"
        stub_tools(stubs, scheduler_exit, unreadable_name)
        return subprocess.run(
            ["bash", "-c", f'source "{SCHEDULE}"; schedule_task perma-test "echo hi" "daily 05:30"'],
            capture_output=True, text=True,
            env={"HOME": str(self.home), "PERMA": str(self.base / "perma"),
                 "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"})

    def test_a_scratch_home_is_skipped_with_status_2(self):
        p = self.schedule(0, unreadable_name=False)
        self.assertEqual(p.returncode, 2, p.stdout)
        self.assertIn("scheduling skipped", p.stdout)

    def test_a_scheduler_that_refuses_gives_status_1_and_says_failed(self):
        p = self.schedule(1, unreadable_name=True)
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAILED", p.stdout)
        self.assertNotIn("scheduled (", p.stdout)

    def test_a_scheduler_that_accepts_gives_status_0(self):
        p = self.schedule(0, unreadable_name=True)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("perma-test scheduled", p.stdout)


@unittest.skipIf(sys.platform.startswith("win"), "the HOME guard is not checked on Windows")
class InstallStatus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(os.path.realpath(self.tmp.name))
        self.perma, self.home = self.base / "permanence", self.base / "home"
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard"],
                               capture_output=True, text=True, check=True).stdout.split("\n")
        for rel in filter(None, files):
            src = ROOT / rel
            if src.is_file() and "__pycache__" not in rel:
                (self.perma / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, self.perma / rel)
        git = ["git", "-C", str(self.perma), "-c", "user.email=ci@example.com", "-c", "user.name=CI"]
        subprocess.run(["git", "init", "-q", str(self.perma)], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "scratch"], check=True)
        self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def install(self, scheduler_exit, unreadable_name):
        stubs = self.base / "bin"
        stub_tools(stubs, scheduler_exit, unreadable_name)
        return subprocess.run(["bash", str(self.perma / "runtime" / "install.sh")], capture_output=True, text=True,
                              env={"HOME": str(self.home), "PERMA_DIR": str(self.perma),
                                   "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"})

    def test_a_refused_schedule_fails_the_install(self):
        p = self.install(1, unreadable_name=True)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("nightly consolidate: NOT scheduled — FAILED", p.stdout)
        self.assertNotIn("daily at", p.stdout)
        self.assertTrue(p.stdout.rstrip().splitlines()[-1].startswith("done, WITH FAILURES"), p.stdout)

    def test_a_skipped_schedule_is_reported_and_is_not_a_failure(self):
        p = self.install(0, unreadable_name=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("nightly consolidate: NOT scheduled — skipped", p.stdout)
        self.assertNotIn("daily at", p.stdout)
        self.assertEqual(p.stdout.rstrip().splitlines()[-1], "done.")

    def test_a_scheduled_job_says_daily_at(self):
        p = self.install(0, unreadable_name=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("nightly consolidate: daily at 05:30", p.stdout)
        self.assertEqual(p.stdout.rstrip().splitlines()[-1], "done.")


@unittest.skipIf(sys.platform.startswith("win"), "the HOME guard is not checked on Windows")
class UpdateReportsInstallFailure(UpgradeFixture):
    def test_a_failed_install_is_reported_after_the_commit_and_the_run_exits_1(self):
        self.release("v97.0.1", CHANGED)
        stub_tools(Path(self.env["PATH"].split(os.pathsep)[0]), 1, unreadable_name=True)
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("done, WITH FAILURES", out)
        self.assertIn("install.sh reported a failure", out)
        self.assertIn("committed, but install.sh failed", out)
        self.assertNotIn("✅", out)   # no success line, before the failure or after it
        self.assertEqual(self.recorded(), "v97.0.1")   # the upgrade itself is committed


if __name__ == "__main__":
    unittest.main()
