"""Linux fixes from the 2026-12-04 whole-repo review (owner, 7 Dec: fix Linux; Windows stays untested).

- S-9: the nightly run used macOS-only tools (the ioreg idle probe, caffeinate), so on Linux it waited
  180 minutes and failed every day. Now the awake gate and caffeinate apply on macOS only.
- S-29: a crontab that could not be read was treated as empty, so scheduling replaced every job in it
  with Permanence's one line. Now an unreadable crontab is left as it is.
- S-21: generate-contents.sh tried BSD `stat` first; on GNU that call prints a filesystem block, which
  was used as the date. Now the flavour is chosen once. (On macOS this test checks the BSD path; CI's
  Ubuntu job checks the GNU path.)

Standard library only. Scratch HOME and a scratch Permanence. Linux is faked with a `uname` stub. The
scheduler tools and `claude` are stubs; no real scheduler or Claude session is reached. An `id` stub
makes the user name unreadable, so the HOME guard lets the calls through (see test_schedule_home_guard)."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"
REAL_ID = subprocess.run(["sh", "-c", "command -v id"], capture_output=True, text=True).stdout.strip()
REAL_UNAME = subprocess.run(["sh", "-c", "command -v uname"], capture_output=True, text=True).stdout.strip()

CRONTAB = r'''#!/bin/sh
# Stub crontab. CRON_MODE: none (no crontab yet), translated (none, worded by locale), warning (a
# successful read that also warns), unreadable, or existing (the table is $CRON_TABLE).
echo "crontab $*" >> "$CALLS"
if [ "$1" = -l ]; then
  case "$CRON_MODE" in
    none) echo "crontab: no crontab for tester" >&2; exit 1 ;;
    translated) if [ "$LC_ALL" = C ]; then echo "crontab: no crontab for tester" >&2
                else echo "crontab: pas de crontab pour tester" >&2; fi; exit 1 ;;
    warning) echo "crontab: warning: something minor" >&2; cat "$CRON_TABLE"; exit 0 ;;
    unreadable) echo "crontab: cannot open your crontab: Permission denied" >&2; exit 1 ;;
    existing) cat "$CRON_TABLE"; exit 0 ;;
  esac
fi
[ "$1" = - ] && cat > "$CRON_TABLE"
exit 0
'''


@unittest.skipIf(sys.platform.startswith("win"), "Linux paths, faked on macOS or run on Linux")
class LinuxPaths(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(self.tmp.name))
        self.base, self.home, self.stubs = base, base / "home", base / "bin"
        self.home.mkdir()
        self.stubs.mkdir()
        self.calls, self.table = base / "calls.log", base / "crontab.txt"
        self.stub("uname", f'#!/bin/sh\n[ "$1" = -s ] && echo Linux && exit 0\nexec {REAL_UNAME} "$@"\n')
        self.stub("id", f'#!/bin/sh\nif [ "$1" = -un ]; then exit 1; fi\nexec {REAL_ID} "$@"\n')
        self.stub("crontab", CRONTAB)
        for tool in ("launchctl", "schtasks", "caffeinate"):
            self.stub(tool, f'#!/bin/sh\necho "{tool} $*" >> "$CALLS"\nexit 0\n')
        self.env = {"HOME": str(self.home), "PATH": f"{self.stubs}{os.pathsep}{os.environ['PATH']}",
                    "CALLS": str(self.calls), "CRON_TABLE": str(self.table)}

    def tearDown(self):
        self.tmp.cleanup()

    def stub(self, name, text):
        (self.stubs / name).write_text(text)
        (self.stubs / name).chmod(0o755)

    def calls_made(self):
        return self.calls.read_text() if self.calls.exists() else ""

    # --- S-29 -------------------------------------------------------------------------------------
    def schedule(self, mode, script='schedule_task perma-test "echo hi" "daily 05:30"', **extra):
        env = dict(self.env, CRON_MODE=mode, PERMA=str(self.base / "perma"), **extra)
        return subprocess.run(["bash", "-c", f'source "{RUNTIME / "schedule-task.sh"}"; {script}'],
                              capture_output=True, text=True, env=env)

    def test_no_crontab_yet_gets_just_our_line(self):
        p = self.schedule("none")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.table.read_text(), "30 5 * * * echo hi # perma-test\n")

    def test_an_existing_crontab_keeps_its_jobs(self):
        self.table.write_text("0 9 * * * my-own-job\n")
        p = self.schedule("existing")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.table.read_text(), "0 9 * * * my-own-job\n30 5 * * * echo hi # perma-test\n")

    def test_no_crontab_on_a_translated_system_is_still_no_crontab(self):
        p = self.schedule("translated", LANG="fr_FR.UTF-8", LC_ALL="fr_FR.UTF-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.table.read_text(), "30 5 * * * echo hi # perma-test\n")

    def test_a_warning_on_a_good_read_does_not_enter_the_crontab(self):
        self.table.write_text("0 9 * * * my-own-job\n")
        p = self.schedule("warning")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.table.read_text(), "0 9 * * * my-own-job\n30 5 * * * echo hi # perma-test\n")

    def test_an_unreadable_crontab_is_left_as_it_is(self):
        self.table.write_text("0 9 * * * my-own-job\n")
        for script in ('schedule_task perma-test "echo hi" "daily 05:30"', "unschedule_task perma-test"):
            with self.subTest(script=script.split()[0]):
                p = self.schedule("unreadable", script)
                self.assertEqual(self.table.read_text(), "0 9 * * * my-own-job\n")
                self.assertNotIn("crontab -\n", self.calls_made(), "the crontab was rewritten")
                self.assertIn("could not read your crontab", p.stdout + p.stderr)
        self.assertEqual(self.schedule("unreadable").returncode, 1)

    # --- S-9 --------------------------------------------------------------------------------------
    def test_the_nightly_run_starts_at_once_on_linux_without_caffeinate(self):
        perma = self.base / "permanence"
        (perma / ".git").mkdir(parents=True)
        self.stub("claude", '#!/bin/sh\necho "claude $*" >> "$CALLS"\n'
                            'mkdir -p "$PERMA_DIR/.consolidation"\necho report > "$PERMA_DIR/.consolidation/REPORT-test.md"\n')
        # The script sets its own PATH, starting with $HOME/.local/bin. HOME is the scratch folder, so
        # the stubs go there: they come before any real claude further along that PATH.
        local_bin = self.home / ".local" / "bin"
        local_bin.mkdir(parents=True)
        for f in self.stubs.iterdir():
            (local_bin / f.name).write_text(f.read_text())
            (local_bin / f.name).chmod(0o755)
        env = dict(self.env, PERMA_DIR=str(perma), CLAUDE_CODE_OAUTH_TOKEN="not-a-real-token")
        start = time.time()
        p = subprocess.run(["bash", str(RUNTIME / "nightly-consolidate.sh")], capture_output=True, text=True,
                           env=env, timeout=60)
        log = (perma / "runtime" / "logs" / "nightly-consolidate.log").read_text()
        self.assertEqual(p.returncode, 0, log + p.stderr)
        self.assertLess(time.time() - start, 30, "the run waited")
        self.assertIn("awake gate: not macOS", log)
        self.assertNotIn("ERROR", log)
        self.assertIn("claude -p /perma-consolidate", self.calls_made())
        self.assertNotIn("caffeinate", self.calls_made())

    # --- S-21 -------------------------------------------------------------------------------------
    def test_contents_lines_carry_a_date(self):
        perma = self.base / "permanence"
        (perma / "home" / "kitchen").mkdir(parents=True)
        for f in ("PROJECT.md", "LOG.md"):
            (perma / "home" / "kitchen" / f).write_text("x\n")
        env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "PERMA_DIR": str(perma)}   # the real uname
        p = subprocess.run(["bash", str(RUNTIME / "generate-contents.sh"), "home/kitchen"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        lines = [l for l in (perma / "home" / "kitchen" / "CONTENTS.md").read_text().splitlines() if l.startswith("- ")]
        self.assertEqual(len(lines), 2, lines)
        for line in lines:
            self.assertRegex(line, r"^- \S+ — \d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
