"""Review S-22: install.sh adds the ignore rules the machinery needs to the end of the owner's
.gitignore. When the file's last line had no final newline, the new rule joined onto it:
"_personal/secrets.env" became "_personal/secrets.env__pycache__/", so the owner's last rule stopped
working and the file it protected showed up for the next `git add -A`. Now a final newline is added
first. Standard library only. The real install.sh, in a scratch copy of this checkout with a scratch
HOME; the scheduler tools are stubs."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES = ["__pycache__/", "*.pyc", ".pytest_cache/"]


class InstallGitignore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(self.tmp.name))
        self.perma, self.home, stubs = base / "permanence", base / "home", base / "bin"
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
        stubs.mkdir()
        for tool in ("launchctl", "crontab", "schtasks"):   # no real scheduler is touched
            (stubs / tool).write_text("#!/bin/sh\nexit 0\n")
            (stubs / tool).chmod(0o755)
        self.env = {"HOME": str(self.home), "PERMA_DIR": str(self.perma),
                    "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"}

    def tearDown(self):
        self.tmp.cleanup()

    def install(self):
        p = subprocess.run(["bash", str(self.perma / "runtime" / "install.sh")], capture_output=True,
                           text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_a_last_line_with_no_newline_keeps_working(self):
        (self.perma / ".gitignore").write_text("logs/\n_personal/secrets.env")   # no final newline
        (self.perma / "_personal").mkdir(exist_ok=True)
        (self.perma / "_personal" / "secrets.env").write_text("x\n")
        self.install()
        self.assertEqual((self.perma / ".gitignore").read_text(),
                         "logs/\n_personal/secrets.env\n" + "".join(r + "\n" for r in RULES))
        ignored = subprocess.run(["git", "-C", str(self.perma), "check-ignore", "-q", "_personal/secrets.env"])
        self.assertEqual(ignored.returncode, 0, "the owner's last rule no longer ignores its file")

    def test_a_file_that_ends_with_a_newline_gets_no_blank_line(self):
        (self.perma / ".gitignore").write_text("logs/\n")
        self.install()
        self.assertEqual((self.perma / ".gitignore").read_text(), "logs/\n" + "".join(r + "\n" for r in RULES))

    def test_a_second_run_adds_nothing(self):
        (self.perma / ".gitignore").write_text("logs/")
        self.install()
        first = (self.perma / ".gitignore").read_text()
        self.install()
        self.assertEqual((self.perma / ".gitignore").read_text(), first)


if __name__ == "__main__":
    unittest.main()
