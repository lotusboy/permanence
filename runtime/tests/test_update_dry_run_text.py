"""What update.sh says about itself is what it does (review 2026-12-24, S-18 and S-23).

S-18: the header said a dry run makes "no writes" and its last line said "nothing changed", but every run
sets the _machinery remote and its push address, and fetches commits, the branch's ref and the tags. S-23:
the header left docs/ and design/ out of the paths it touches. Standard library only; the fixture is shared
with test_update_failures_reported."""
import re
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import CHANGED, ROOT, UpgradeFixture, git

# A sentence that denies every write, in the words it has had or may get. "No file of yours changed" and
# "nothing in your files" are true, and pass.
DENIES = re.compile(r"\bnothing\s+(\w+\s+)?(chang|writ|wrote|touch|modif)|\bno\s+(writes|changes)\b"
                    r"|(chang|writ|wrote|touch|modif)\w*\s+nothing\b"
                    r"|\bnot\s+(chang|writ|touch|modif)\w*\s+anything", re.I)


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
        self.assertNotRegex(last, DENIES)
        for word in ("_machinery", "fetched", "commits", "tags", "--apply"):
            self.assertIn(word, last)


class Header(unittest.TestCase):
    """Each fact is looked for in its own part of the header, and there in one sentence or list item, by a
    few words: another wording may pass, a fact left out may not."""

    def setUp(self):
        text = (ROOT / "runtime" / "update.sh").read_text()
        self.paths = re.search(r"^PATHS=\((.*?)\)", text, re.M)[1].split()
        lines = text.splitlines()
        header = lines[:next(n for n, line in enumerate(lines) if not line.startswith("#"))]
        self.header = "\n".join(line[1:].rstrip() for line in header)
        self.parts = self.header.split("\n\n")

    def part_with(self, word):
        found = [part for part in self.parts if word in part]
        self.assertEqual(len(found), 1, f"the header's parts that hold {word}")
        return found[0]

    def assert_said(self, part, *patterns):
        """One sentence or list item of the part matches every pattern."""
        items = re.split(r";\s|\.\s|\n\s*-\s", part + "\n")
        self.assertTrue(any(all(re.search(p, item) for p in patterns) for item in items), (patterns, items))

    def test_the_header_names_every_path_the_script_can_change(self):
        part = self.part_with(".githooks/")
        self.assertIn("runtime", self.paths)
        for path in [*self.paths, ".gitignore", "_meta/VERSION", "_meta/UPGRADE-HELD"]:
            with self.subTest(path=path):                      # a folder is written with a slash after it
                name = path if re.search(r"\.md$|^\.gitignore$|^_meta/", path) else path + "/"
                self.assertRegex(part, r"(?<![\w./-])" + re.escape(name) + r"(?!\w)")
        self.assert_said(part, r"install\.sh", r"hooks")       # what the installer sets up
        # A stream folder with the name of one of these paths, one of them given.
        folders = "|".join(re.escape(p) for p in self.paths if "." not in p)
        self.assert_said(part, r"\bstream", r"machinery", rf"\b({folders})\b")

    def test_the_header_says_what_a_dry_run_writes(self):
        self.assertNotRegex(self.header, DENIES)
        part = self.part_with("_machinery")
        self.assertRegex(part, r"dry.run")
        for thing in ((r"\bremote\b", r"_machinery"), (r"\bpush",), (r"\bcommits\b",), (r"\bref\b",), (r"\btags\b",),
                      (r"\btags?\b", r"\b(replac|overwrit)")):
            with self.subTest(thing=thing):
                self.assert_said(part, *thing)


if __name__ == "__main__":
    unittest.main()
