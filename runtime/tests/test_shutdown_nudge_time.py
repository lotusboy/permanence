"""Review S-27: `shutdown-nudge.sh --install <time>` did not check the time. "5pm" failed in the
schedule's arithmetic after the scheduler file had been opened, which left a half-written file. Now the
time is checked first, with the same HH:MM test install.sh uses, and a bad time schedules nothing.
Standard library only. A scratch Permanence and a scratch HOME. The scheduler tools are stubs that log
each call; an `id` stub makes the user name unreadable so the HOME guard lets the call reach the
scheduler code (see test_schedule_home_guard), and no real scheduler is ever reached."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"
REAL_ID = subprocess.run(["sh", "-c", "command -v id"], capture_output=True, text=True).stdout.strip()


@unittest.skipIf(sys.platform.startswith("win"), "the HOME guard is not checked on Windows")
class ShutdownNudgeTime(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(self.tmp.name))
        self.perma, self.home, stubs = base / "permanence", base / "home", base / "bin"
        (self.perma / "runtime").mkdir(parents=True)
        for f in ("shutdown-nudge.sh", "schedule-task.sh"):
            os.symlink(RUNTIME / f, self.perma / "runtime" / f)
        self.home.mkdir()
        stubs.mkdir()
        self.calls = base / "calls.log"
        for tool in ("launchctl", "crontab", "schtasks"):
            # `crontab -` reads the new table from a pipe, as the real one does; exiting without reading
            # it broke the pipe, which shutdown-nudge.sh's pipefail turned into a failure on Linux.
            (stubs / tool).write_text(f'#!/bin/sh\necho "$(basename "$0") $*" >> "{self.calls}"\n'
                                      '[ "$1" = - ] && cat >/dev/null\nexit 0\n')
            (stubs / tool).chmod(0o755)
        (stubs / "id").write_text(f'#!/bin/sh\nif [ "$1" = -un ]; then exit 1; fi\nexec {REAL_ID} "$@"\n')
        (stubs / "id").chmod(0o755)
        self.env = {"HOME": str(self.home), "PERMA_DIR": str(self.perma),
                    "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"}

    def tearDown(self):
        self.tmp.cleanup()

    def install(self, when):
        return subprocess.run(["bash", str(self.perma / "runtime" / "shutdown-nudge.sh"), "--install", when],
                              capture_output=True, text=True, env=self.env)

    def test_a_bad_time_schedules_nothing_and_says_why(self):
        for when in ("5pm", "24:00", "7:5", "17:60", "17:00 extra"):
            with self.subTest(when=when):
                p = self.install(when)
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                self.assertIn("expected HH:MM", p.stderr)
                self.assertFalse((self.home / "Library").exists(), "a scheduler file was written")
                self.assertFalse(self.calls.exists(), "a scheduler tool was called")

    def test_a_good_time_still_schedules(self):
        p = self.install("17:30")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("perma-shutdown-nudge scheduled", p.stdout)


if __name__ == "__main__":
    unittest.main()
