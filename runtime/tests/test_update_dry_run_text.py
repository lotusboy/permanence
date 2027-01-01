"""What update.sh says about itself is what it does (review 2026-12-24, S-18 and S-23).

S-18: the header said a dry run makes "no writes" and its last line said "nothing changed", but every run
sets the _machinery remote and its push address, and fetches commits, the branch's ref and the tags. S-23:
the header left docs/ and design/ out of the paths it touches. Standard library only; the fixture is shared
with test_update_failures_reported."""
import os
import re
import shlex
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


class LastLineWithFilesOfTheOwners(UpgradeFixture):
    """W27: with only the owner's own files listed, the last line says what --apply would still do. It always said
    "Re-run with --apply to fetch and commit", so an owner with one file of their own never saw that an upgrade was done."""
    KEPT, CUSTOMISED = "runtime/.role", "runtime/commands/perma-brief.md"
    TODAY = "Re-run with --apply to fetch and commit the non-conflicted machinery changes."

    def own(self, *rels):
        for rel in rels:
            with open(self.inst / rel, "a") as f:
                f.write("\n# the owner's own\n")
            git(self.inst, "add", "-f", "--", rel)
        git(self.inst, "commit", "-qm", "owner: my own")

    def record(self, version):
        (self.inst / "_meta" / "VERSION").write_text(version)
        git(self.inst, "commit", "-qam", "owner: version")

    def dry_run(self, *listed):
        p = subprocess.run(["bash", str(self.inst / "runtime" / "update.sh")],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        for rel in listed:
            self.assertIn(f"\n  {rel}\n", p.stdout)
        return p.stdout, p.stdout.splitlines()[-1]

    def assert_true_whoever_did_it(self, out, last):
        """It calls no file the owner's as a fact, names /perma-upgrade, and prints no command that changes a file."""
        self.assertIn("for your own there is nothing to do, and /perma-upgrade can put right any that is not your doing", last)
        self.assertNotRegex(out, r"are your own|\bgit (-C|checkout|rm|restore)\b")

    def assert_up_to_date(self, *listed):
        out, last = self.dry_run(*listed)
        self.assertTrue(last.startswith("Already up to date"), last)
        self.assert_true_whoever_did_it(out, last)
        self.assertNotIn("Re-run", out)
        self.assertNotIn("CHANGELOG.md changed", out)
        self.assertNotIn("extra internal step", out)

    def assert_only_the_version_is_left(self, old, new, *listed):
        out, last = self.dry_run(*listed)
        self.assertNotIn("Already up to date", out)
        self.assertIn(f"recorded version is {old}. Re-run with --apply to record {new}.", last)
        self.assertNotIn(self.TODAY, out)
        self.assertNotIn("CHANGELOG.md changed", out)
        self.assertNotIn("extra internal step", out)
        # And that is what --apply does.
        code, said = self.apply()
        self.assertEqual((code, self.recorded()), (0, new), said)
        self.assertEqual(git(self.inst, "show", "--name-only", "--format=", "HEAD").split(), ["_meta/VERSION"])
        self.assert_up_to_date(*listed)

    def assert_as_today(self, *listed):
        out, last = self.dry_run(*listed)
        self.assertTrue(last.startswith("Dry run only"), last)
        self.assertTrue(last.endswith(self.TODAY), last)
        self.assertNotIn("Already up to date", out)
        return out

    def test_at_the_latest_release_it_says_already_up_to_date(self):
        self.own(self.KEPT)
        self.assert_up_to_date(self.KEPT)
        self.own(self.CUSTOMISED)
        self.assert_up_to_date(self.KEPT, self.CUSTOMISED)
        git(self.inst, "rm", "-q", "--", self.KEPT)
        git(self.inst, "commit", "-qm", "owner: no role")
        self.assert_up_to_date(self.CUSTOMISED)

    def test_the_owners_own_changelog_and_update_sh_bring_no_note(self):
        self.own("CHANGELOG.md", "runtime/update.sh")
        self.assert_up_to_date("CHANGELOG.md", "runtime/update.sh")
        self.release("v97.0.1")
        self.assert_only_the_version_is_left("v97.0.0", "v97.0.1", "CHANGELOG.md", "runtime/update.sh")

    def test_with_the_version_behind_it_says_that_apply_records_it(self):
        for n, rel in enumerate((self.KEPT, self.CUSTOMISED)):
            with self.subTest(rel):
                self.own(rel)
                self.release(f"v97.0.{n + 1}")
                self.assert_only_the_version_is_left(f"v97.0.{n}", f"v97.0.{n + 1}", rel)

    def test_a_source_with_no_tag_is_compared_by_its_commit_id(self):
        for repo in (self.src, self.inst):
            git(repo, "tag", "-d", "v97.0.0")
        first = git(self.src, "rev-parse", "HEAD").strip()
        self.record(first)
        self.own(self.KEPT, self.CUSTOMISED)
        self.assert_up_to_date(self.KEPT, self.CUSTOMISED)
        git(self.src, "commit", "-q", "--allow-empty", "-m", "nothing for an install")
        second = git(self.src, "rev-parse", "HEAD").strip()
        self.assert_only_the_version_is_left(first, second, self.KEPT, self.CUSTOMISED)

    def test_files_held_by_an_earlier_upgrade_stay_for_review_until_they_are_resolved(self):
        self.own(self.KEPT, CHANGED)
        self.release("v97.0.1", CHANGED)
        self.assertIn("need review", self.assert_as_today(self.KEPT, CHANGED))
        self.assertEqual(self.apply()[0], 0)
        self.assertTrue((self.inst / "_meta" / "UPGRADE-HELD").exists())
        self.assertIn("need review", self.assert_as_today(self.KEPT, CHANGED))
        git(self.inst, "checkout", "v97.0.1", "--", CHANGED)   # "take theirs"
        git(self.inst, "commit", "-qm", "owner: take theirs")
        out, last = self.dry_run(self.KEPT)
        self.assertIn("recorded version is v97.0.0. Re-run with --apply to record v97.0.1.", last)

    OLD, NEVER_CAME, GONE = CUSTOMISED, "runtime/commands/it's a $new one.md", "runtime/commands/perma-help.md"

    def left_behind(self):
        """What an old update.sh could leave: the version says v97.0.1, and three files of it are not as it has them.
        Nobody changed them here. The folder's name has a space."""
        moved = self.inst.parent / "my install"
        self.inst.rename(moved)
        self.inst = moved
        self.env["PERMA_DIR"] = str(moved)
        (self.src / self.NEVER_CAME).write_text("new\n")
        git(self.src, "rm", "-q", "--", self.GONE)
        self.release("v97.0.1", self.OLD)
        self.record("v97.0.1")

    def put_right(self, out):
        """Runs the page's own commands for each listed file. One of the files has an open edit: git keeps its text."""
        page = (ROOT / "runtime/commands/perma-upgrade.md").read_text().split("## Take the release's state for a file")[1]
        commands = re.findall(r"`(git -C ~/permanence [^`]*'<file>')`", page)
        self.assertEqual([c.split()[3] for c in commands], ["status", "commit", "checkout", "rm"])
        marks = re.findall(r"^  ([A-Z])\t(.*)$", out, re.M)
        self.assertEqual(sorted(marks), sorted([("M", self.OLD), ("A", self.NEVER_CAME), ("D", self.GONE)]))
        release = re.search(r"\(HEAD\.\.(.*)\):", out)[1]

        def run(command, rel):
            command = command.replace("~/permanence", shlex.quote(str(self.inst))).replace("<release>", release)
            return subprocess.run(["bash", "-c", command.replace("'<file>'", shlex.quote(rel))], check=True,
                                  capture_output=True, text=True, env=dict(os.environ, **self.env)).stdout
        (self.inst / self.OLD).write_text("an open edit\n")
        for mark, rel in marks:
            self.assertEqual(run(commands[0], rel) != "", rel == self.OLD)
            if rel == self.OLD:
                run(commands[1], rel)
                self.assertEqual(git(self.inst, "show", f"HEAD:{rel}"), "an open edit\n")
            run(commands[3 if mark == "D" else 2], rel)
        git(self.inst, "commit", "-qm", "owner: as the release has it")
        self.assertEqual(git(self.inst, "diff", "HEAD", "_machinery/main", "--", "runtime"), "")

    def test_files_that_an_old_upgrade_left_behind_are_not_called_the_owners(self):
        self.left_behind()
        self.assert_up_to_date()
        self.put_right(self.dry_run()[0])
        self.assertEqual(self.dry_run()[1], "Already up to date.")

    def test_the_same_with_the_version_behind(self):
        self.left_behind()
        self.release("v97.0.2")
        out, last = self.dry_run()
        self.assertIn("recorded version is v97.0.1. Re-run with --apply to record v97.0.2.", last)
        self.assert_true_whoever_did_it(out, last)
        self.put_right(out)
        code, said = self.apply()
        self.assertEqual((code, self.recorded()), (0, "v97.0.2"), said)
        self.assertEqual(self.dry_run()[1], "Already up to date.")

    # What stays: each of these passes at v1.17.33 too.

    def test_with_a_file_to_apply_or_to_remove_every_line_is_as_today(self):
        self.own(self.KEPT)
        self.release("v97.0.1", "runtime/update.sh")
        self.assertIn("extra internal step", self.assert_as_today(self.KEPT))
        self.assertEqual(self.apply()[0], 0)
        git(self.src, "rm", "-q", "--", self.CUSTOMISED)
        self.release("v97.0.2")
        self.assert_as_today(self.KEPT)
        self.assertEqual(self.apply()[0], 0)
        self.release("v97.0.3", "CHANGELOG.md")
        self.assertIn("CHANGELOG.md changed in this range", self.assert_as_today(self.KEPT))

    def test_at_the_latest_release_what_apply_would_still_bring_is_as_today(self):
        self.own(self.KEPT)
        (self.inst / CHANGED).chmod(0o755)                     # only its mode differs
        git(self.inst, "commit", "-qam", "owner: mode")
        self.assert_as_today(self.KEPT)
        self.assertEqual(self.apply()[0], 0)
        git(self.inst, "rm", "-rq", "--", "templates")         # a whole top folder
        git(self.inst, "commit", "-qm", "owner: no templates")
        self.assertFalse((self.inst / "templates").exists())
        self.assert_as_today(self.KEPT)

    def test_with_no_usable_version_every_line_is_as_today(self):
        self.own(self.KEPT)
        for version in ("", "v0.0.9", "1" * 40):               # none, no known ref, and an id that names no commit
            with self.subTest(version):
                self.record(version)
                self.assert_as_today(self.KEPT)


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
