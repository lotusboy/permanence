"""Review S-15: the unattended nightly consolidation was granted `git log`, and
`git log --output=<file>` writes any file the account can write. The history is now read through
runtime/timeline.sh, which takes only a count, and the nightly run is granted that script, not git.
Standard library only. A scratch repo; nightly-consolidate.sh is read, never run."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TIMELINE = ROOT / "runtime" / "timeline.sh"
NIGHTLY = ROOT / "runtime" / "nightly-consolidate.sh"
CONSOLIDATE = ROOT / "runtime" / "commands" / "perma-consolidate.md"


class Timeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(os.path.realpath(self.tmp.name))
        self.repo = self.base / "permanence"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        for i in range(35):
            subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t",
                            "commit", "-q", "--allow-empty", "-m", f"change {i}"], check=True)
        self.env = dict(os.environ, PERMA_DIR=str(self.repo))

    def tearDown(self):
        self.tmp.cleanup()

    def timeline(self, *args):
        return subprocess.run(["bash", str(TIMELINE), *args], capture_output=True, text=True, env=self.env)

    def git_log(self, n):
        return subprocess.run(["git", "-C", str(self.repo), "log", "--pretty=format:%ad  %s", "--date=short",
                               f"-{n}"], capture_output=True, text=True, check=True).stdout

    def test_it_prints_what_the_old_git_log_command_printed(self):
        p = self.timeline("30")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout, self.git_log(30))
        self.assertEqual(len(p.stdout.splitlines()), 30)
        self.assertEqual(self.timeline().stdout, self.git_log(30))   # 30 is the default

    def test_anything_but_one_count_is_refused_and_nothing_is_written(self):
        target = self.base / "written.txt"
        for args in (["--output=" + str(target)], ["30", "--output=" + str(target)], ["-1"], ["0"],
                     ["1001"], ["30x"], ["3 0"], ["--format=x"]):
            with self.subTest(args=args):
                p = self.timeline(*args)
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                self.assertEqual(p.stdout, "")
                self.assertIn("usage: timeline.sh", p.stderr)
        self.assertFalse(target.exists(), "a refused call wrote a file")

    def test_the_nightly_run_grants_the_timeline_script_and_no_git_command(self):
        text = NIGHTLY.read_text()
        start = text.index('"$CLAUDE_BIN" -p "/perma-consolidate')
        call = text[start:text.index('>> "$LOG"', start)]
        grants = re.findall(r'"(Bash\([^"]*\))"', call)
        self.assertGreater(len(grants), 5, call)   # the slice really holds the grant list
        self.assertEqual([g for g in grants if re.match(r"Bash\(git\b", g)], [], grants)
        for spelling in ("$PERMA", "$HOME/permanence", "~/permanence"):
            self.assertIn(f"Bash({spelling}/runtime/timeline.sh:*)", grants)

    def test_the_nightly_run_grants_no_mkdir(self):
        # A grant is a prefix: "mkdir -p <.consolidation>:*" also allowed further folders anywhere. The
        # script makes .consolidation itself before the run, so the grant is gone.
        text = NIGHTLY.read_text()
        start = text.index('"$CLAUDE_BIN" -p "/perma-consolidate')
        call = text[start:text.index('>> "$LOG"', start)]
        grants = re.findall(r'"(Bash\([^"]*\))"', call)
        self.assertGreater(len(grants), 5, call)
        self.assertEqual([g for g in grants if re.match(r"Bash\(mkdir\b", g)], [], grants)
        self.assertIn('mkdir -p "$PERMA/.consolidation"', text[:start])

    def test_the_nightly_run_grants_no_date_or_ls_and_passes_the_run_id(self):
        # The #77 review: with a shell redirect, a date or ls grant could write a file. The script makes
        # the run id and checks .git itself, so neither grant is needed.
        text = NIGHTLY.read_text()
        start = text.index('"$CLAUDE_BIN" -p "/perma-consolidate')
        call = text[start:text.index('>> "$LOG"', start)]
        grants = re.findall(r'"(Bash\([^"]*\))"', call)
        self.assertGreater(len(grants), 5, call)
        self.assertEqual([g for g in grants if re.match(r"Bash\((date|ls)\b", g)], [], grants)
        self.assertIn('"/perma-consolidate $RUN_ID"', call)
        self.assertIn('RUN_ID="$(date +%Y-%m-%d-%H%M)"', text[:start])
        command = (ROOT / "runtime" / "commands" / "perma-consolidate.md").read_text()
        self.assertIn("$ARGUMENTS", command)

    def test_the_consolidate_command_reads_the_timeline_through_the_script(self):
        step1 = re.search(r"^1\. \*\*Timeline first\*\*.*$", CONSOLIDATE.read_text(), re.M).group(0)
        self.assertIn("`~/permanence/runtime/timeline.sh 30`", step1)
        self.assertNotIn("git -C ~/permanence log", step1)


if __name__ == "__main__":
    unittest.main()
