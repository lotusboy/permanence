"""Programme groups were removed in 1.17.18. An install from before may still hold _meta/GROUPS.md, which
nothing reads now, so perma-help.sh says so; with no such file it says nothing about groups.
Standard library only."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "perma-help.sh"


def help_output(with_groups_file):
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "_meta").mkdir()
        if with_groups_file:
            (Path(t) / "_meta" / "GROUPS.md").write_text("# GROUPS\n| `g` | `/w/repo` | `docs/programme/` | `x.md` |\n")
        env = dict(os.environ, PERMA_DIR=t, HOME=t)
        return subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env).stdout


class OldGroupsFile(unittest.TestCase):
    def test_a_leftover_groups_file_is_named(self):
        self.assertIn("_meta/GROUPS.md is no longer read", help_output(True))

    def test_nothing_about_groups_without_it(self):
        out = help_output(False).lower()
        self.assertNotIn("groups.md", out)
        self.assertNotIn("programme", out)
        self.assertNotIn("register-group", out)


class Headings(unittest.TestCase):
    def test_the_heading_over_perma_list_is_finding(self):
        # It was "Finding and talking"; /perma-list is the only command under it now.
        self.assertIn("\n\033[1mFinding\033[0m\n", help_output(False))


if __name__ == "__main__":
    unittest.main()
