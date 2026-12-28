"""What update.sh says about itself is what it does (review 2026-12-24, S-18 and S-23).

S-18: the header said a dry run makes "no writes" and its last line said "nothing changed", but every run
sets the _machinery remote and its push address, and fetches commits, the branch's ref and the tags. S-23:
the header left docs/ and design/ out of the paths it touches. Standard library only; the fixture is shared
with test_update_failures_reported."""
import re
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import CHANGED, ROOT, UpgradeFixture, git


class DryRunText(UpgradeFixture):
    def test_the_last_line_of_a_dry_run_says_what_it_wrote(self):
        self.release("v97.0.1", CHANGED)
        git(self.inst, "tag", "v97.0.1")                       # a local tag with the release's name
        before = git(self.inst, "rev-parse", "HEAD")
        p = subprocess.run(["bash", str(self.inst / "runtime" / "update.sh")],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        # What it did: no file and no commit of the owner's, but these things in the repository.
        self.assertEqual(git(self.inst, "rev-parse", "HEAD"), before)
        self.assertEqual(git(self.inst, "status", "--short"), "")
        release = git(self.src, "rev-parse", "HEAD")
        self.assertEqual(git(self.inst, "remote", "get-url", "_machinery").strip(), str(self.src))
        self.assertIn("never-push", git(self.inst, "remote", "get-url", "--push", "_machinery"))
        self.assertEqual(git(self.inst, "rev-parse", "refs/remotes/_machinery/main"), release)
        self.assertEqual(git(self.inst, "rev-parse", "v97.0.1^{commit}"), release)   # the tag was replaced
        # What its last line says.
        last = p.stdout.splitlines()[-1]
        self.assertTrue(last.startswith("Dry run only"), last)
        self.assertNotIn("nothing changed", last)
        for word in ("_machinery", "commits", "tags", "--apply"):
            self.assertIn(word, last)


class Header(unittest.TestCase):
    def setUp(self):
        text = (ROOT / "runtime" / "update.sh").read_text()
        self.paths = re.search(r"^PATHS=\((.*?)\)", text, re.M)[1].split()
        lines = text.splitlines()
        self.header = "\n".join(lines[:next(n for n, line in enumerate(lines) if not line.startswith("#"))])

    def test_the_header_names_every_path_the_script_can_change(self):
        self.assertIn("runtime", self.paths)
        for path in self.paths:
            with self.subTest(path=path):                      # a folder is written with a slash after it
                name = path if path.endswith(".md") else path + "/"
                self.assertRegex(self.header, r"(?<![\w./-])" + re.escape(name))
        for path in (".gitignore", "_meta/VERSION", "_meta/UPGRADE-HELD", "install.sh"):
            with self.subTest(path=path):
                self.assertIn(path, self.header)

    def test_the_header_says_what_a_dry_run_writes(self):
        self.assertNotIn("no writes", self.header)
        for word in ("_machinery", "push address", "commits", "ref", "tags"):
            with self.subTest(word=word):
                self.assertIn(word, self.header)


if __name__ == "__main__":
    unittest.main()
