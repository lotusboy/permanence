"""Every Markdown file a release delivers passes the people-rule pre-commit hook (PR #51 review).

Installs set core.hooksPath=.githooks, so .githooks/pre-commit runs on the upgrade's own commit. Since
v1.17.5 update.sh stops when that commit fails. A release line that matched one of the hook's patterns
would therefore stop every owner's upgrade. This test stages every Markdown file under update.sh's
PATHS, as wholly new files, in a scratch repo and runs the hook on them: a stricter check than an
upgrade's diff, which holds only the changed lines. Standard library only.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".githooks" / "pre-commit"
# git must use the scratch repo, not a repo named by the caller's environment (inside a git hook, say).
ENV = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}


def upgrade_paths():
    """update.sh's PATHS=( ... ) list, read from the script so the two cannot drift apart."""
    m = re.search(r"^PATHS=\(([^)]*)\)", (ROOT / "runtime" / "update.sh").read_text(), re.M)
    return m.group(1).split()


class ReleaseDocsPassPeopleRule(unittest.TestCase):
    def test_the_paths_are_read(self):
        self.assertIn("CHANGELOG.md", upgrade_paths())
        self.assertIn("runtime", upgrade_paths())

    def test_no_delivered_markdown_line_trips_the_hook(self):
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", *upgrade_paths()],
                               capture_output=True, text=True, check=True, env=ENV).stdout.split("\0")
        md = [f for f in files if f.endswith(".md")]
        self.assertGreater(len(md), 20)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", str(repo)], check=True, env=ENV)
            for rel in md:
                (repo / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, repo / rel)
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=ENV)
            p = subprocess.run(["bash", str(HOOK)], cwd=str(repo), capture_output=True, text=True, env=ENV)
            self.assertEqual(p.returncode, 0,
                             "A delivered Markdown line trips the people-rule hook, so every owner's "
                             "upgrade commit would stop. Reword it (the top-level README.md and "
                             ".githooks/ are exempt):\n" + p.stderr)

    def test_the_check_can_fail(self):
        """The same run on a file holding a phrase the hook flags (about a thing, not a person)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", str(repo)], check=True, env=ENV)
            (repo / "CHANGELOG.md").write_text("The parser has a character flaw in its error path.\n")
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=ENV)
            p = subprocess.run(["bash", str(HOOK)], cwd=str(repo), capture_output=True, text=True, env=ENV)
            self.assertEqual(p.returncode, 1, p.stderr)


if __name__ == "__main__":
    unittest.main()
