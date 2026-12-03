"""schedule_task and unschedule_task leave the account's scheduled jobs alone when HOME is a scratch folder.
launchd and cron keep one job list per account, whatever HOME says. Before, a test install with a scratch
HOME replaced the account's real nightly job, because the ownership guard looked for that job under HOME.
Standard library only. The scheduler tools are stubs that record each call; no real scheduler is touched."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEDULE = ROOT / "runtime" / "schedule-task.sh"
STUB = '#!/bin/sh\necho "$(basename "$0") $*" >> "$STUB_LOG"\nexit 1\n'


@unittest.skipIf(sys.platform.startswith("win"), "the HOME guard is not checked on Windows")
class ScheduleHomeGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(self.tmp.name))
        self.home, self.perma, stubs = base / "home", base / "perma", base / "bin"
        for d in (self.home, self.perma, stubs):
            d.mkdir()
        for tool in ("launchctl", "crontab", "schtasks"):
            (stubs / tool).write_text(STUB)
            (stubs / tool).chmod(0o755)
        self.log = base / "calls.log"
        self.path = f"{stubs}{os.pathsep}{os.environ['PATH']}"

    def tearDown(self):
        self.tmp.cleanup()

    def run_bash(self, script, home):
        return subprocess.run(["bash", "-c", f'source "{SCHEDULE}"; {script}'], capture_output=True, text=True,
                              env={"HOME": str(home), "PERMA": str(self.perma), "PATH": self.path,
                                   "STUB_LOG": str(self.log)})

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def test_schedule_with_a_scratch_home_changes_nothing(self):
        p = self.run_bash('schedule_task perma-test "echo hi" "daily 05:30"', self.home)
        self.assertIn("scheduling skipped", p.stdout)
        self.assertEqual(self.calls(), "", "a scheduler tool was called")
        self.assertFalse((self.home / "Library").exists(), "a plist was written under the scratch HOME")

    def test_unschedule_with_a_scratch_home_changes_nothing(self):
        p = self.run_bash("unschedule_task perma-test", self.home)
        self.assertIn("scheduling skipped", p.stdout)
        self.assertNotIn("removed", p.stdout)
        self.assertEqual(self.calls(), "", "a scheduler tool was called")

    def test_a_home_that_does_not_exist_is_a_scratch_home(self):
        p = self.run_bash('schedule_task perma-test "echo hi" "daily 05:30"', self.home / "missing")
        self.assertIn("scheduling skipped", p.stdout)
        self.assertEqual(self.calls(), "")

    # The two cases below call only the guard, which reads and never writes.
    def account_home(self):
        p = self.run_bash("_perma_account_home", self.home)
        if not p.stdout or not Path(p.stdout).is_dir():
            self.skipTest("this account's home folder cannot be read here")
        return Path(p.stdout)

    def test_the_account_home_passes(self):
        p = self.run_bash("_perma_in_account_home perma-test", self.account_home())
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual(p.stdout, "")

    def test_an_unreadable_user_name_acts_as_before_from_any_folder(self):
        """PR #45 review: with no usable name, the guard compared HOME with the current folder."""
        home = self.account_home()
        stubs = Path(self.tmp.name) / "id-bin"
        stubs.mkdir()
        elsewhere = Path(self.tmp.name) / "elsewhere"
        elsewhere.mkdir()
        real_id = subprocess.run(["sh", "-c", "command -v id"], capture_output=True, text=True).stdout.strip()
        for name, line in (("an @ name", "echo 'alice@corp.example'"), ("no name", "exit 1")):
            (stubs / "id").write_text(f'#!/bin/sh\nif [ "$1" = -un ]; then {line}; fi\nexec {real_id} "$@"\n')
            (stubs / "id").chmod(0o755)
            for cwd in (elsewhere, home):
                with self.subTest(name=name, cwd=str(cwd)):
                    p = subprocess.run(["bash", "-c", f'source "{SCHEDULE}"; _perma_in_account_home perma-test'],
                                       capture_output=True, text=True, cwd=cwd,
                                       env={"HOME": str(home), "PERMA": str(self.perma), "STUB_LOG": str(self.log),
                                            "PATH": f"{stubs}{os.pathsep}{self.path}"})
                    self.assertEqual(p.returncode, 0, p.stdout)
                    self.assertEqual(p.stdout, "")

    def test_a_link_to_the_account_home_passes(self):
        link = Path(self.tmp.name) / "home-link"
        link.symlink_to(self.account_home())
        p = self.run_bash("_perma_in_account_home perma-test", link)
        self.assertEqual(p.returncode, 0, p.stdout)


if __name__ == "__main__":
    unittest.main()
