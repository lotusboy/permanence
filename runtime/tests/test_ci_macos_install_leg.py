"""CI's `install-matrix` job runs its macOS leg on a push only, and the release tag still waits for the job (W6).

GitHub's macOS runners are often short, so a pull request does not wait for one; the push to `main` runs all
three legs, and `tag-release` runs only when every one has passed. Standard library only: reads the workflow
file's text, and a line it cannot read fails with a message that says so. Skips where the workflow file is absent,
and where `.team/` is absent: an upgrade delivers `runtime/` and not `.github/`, so an upgraded install holds this
file beside its older workflow file."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
BY_EVENT = re.compile(r"\$\{\{ fromJSON\(github\.event_name == '(\w+)' && '(\[[^']*\])' \|\| '(\[[^']*\])'\) \}\}")


def blocks(text, indent):
    """{key: its value's text} for the keys at this indent; a value runs to the next key at the same indent."""
    parts = re.split(rf"^ {{{indent}}}([\w-]+):", text, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


@unittest.skipUnless(WORKFLOW.is_file(), "no .github/workflows/ci.yml here")
# shortcut: an install that holds .team/ fails here after an upgrade that brings a version of this test its own
# ci.yml does not match (a clone of main made after .team/ arrived and before this change, at its first upgrade; an
# install made fresh from a release that holds .team/, when a later release changes what this test pins), upgrade
# when the matrix's `os` line or this test next changes, or when a second test that pins a file outside the
# delivered folders is wanted: give such tests a home outside the delivered folders.
@unittest.skipUnless((ROOT / ".team").is_dir(), "no .team/ here: an install, whose workflow file an upgrade leaves as it was")
class InstallMatrixLegs(unittest.TestCase):
    def setUp(self):
        text = re.sub(r"^[ \t]*#.*\n|[ \t]+#.*", "", WORKFLOW.read_text(encoding="utf-8"), flags=re.M)  # without comments
        top = blocks(text, 0)
        self.assertLessEqual({"on", "jobs"}, set(top), "this test cannot find `on` and `jobs` in ci.yml")
        self.on = blocks(top["on"], 2)
        self.jobs = {name: blocks(job, 4) for name, job in blocks(top["jobs"], 2).items()}
        self.assertLessEqual({"install-matrix", "tag-release"}, set(self.jobs), "a job is missing from ci.yml")
        self.install, self.tag = self.jobs["install-matrix"], self.jobs["tag-release"]

    def names(self, value, what):
        """The names in a YAML list: `[a, b]`, one `- a` a line, or a single name."""
        self.assertRegex(value, r"\A\s*(\[[\w\s,'\"-]*\]|(-\s+[\w'\"-]+\s*)+|[\w'\"-]+)\s*\Z", f"this test cannot read {what}")
        return re.findall(r"\w[\w-]*", value)

    def legs(self, event):
        """The runners the job uses on this event: its matrix's `os`, a plain list or one list per event."""
        self.assertNotIn("if", self.install, "install-matrix has a job-level `if`, which can stop its legs")
        self.assertRegex(self.install.get("runs-on", ""), r"\A\s*\$\{\{\s*matrix\.os\s*\}\}\s*\Z",
                         "install-matrix's `runs-on` is not `${{ matrix.os }}`")
        m = re.search(r"^      matrix:\n        os: (.+)\s*\Z", self.install.get("strategy", ""), re.M)
        self.assertIsNotNone(m, "install-matrix's matrix is not one `os` line, last in `strategy`")
        by_event = BY_EVENT.fullmatch(m.group(1))
        if by_event:
            return json.loads(by_event.group(2 if event == by_event.group(1) else 3))
        return self.names(m.group(1), "the matrix's `os` value")

    def test_a_pull_request_runs_the_ubuntu_and_windows_legs_and_no_macos_leg(self):
        self.assertEqual(self.legs("pull_request"), ["ubuntu-latest", "windows-latest"])
        for name, job in self.jobs.items():
            if name != "install-matrix" and not re.fullmatch(r"\s*github\.event_name == 'push'( &&[^|]*)?\s*", job.get("if", "")):
                self.assertNotIn("macos", (job.get("runs-on", "") + job.get("strategy", "")).lower(),
                                 f"the {name} job names a macOS runner, and this test cannot see an `if` that keeps it to a push")

    def test_a_push_runs_all_three_legs(self):
        self.assertEqual(self.legs("push"), ["ubuntu-latest", "macos-latest", "windows-latest"])
        self.assertIn("push", self.on, "this test cannot find the push trigger")
        push = blocks(self.on["push"], 4)
        self.assertTrue(push or not self.on["push"].strip(), "this test cannot read the push trigger")
        self.assertLessEqual(set(push), {"branches", "tags"}, "the push trigger has a filter that can leave out a push to main")
        if push:  # a push trigger with no filter covers main
            self.assertIn("main", self.names(push.get("branches", "[]"), "the push trigger's branches"),
                          "the push trigger does not name main")

    def test_the_release_tag_still_needs_the_install_matrix_job(self):
        self.assertIn("install-matrix", self.names(self.tag.get("needs", "[]"), "tag-release's `needs`"))
        # With none of these functions in its `if`, a job runs only when every job it needs has passed.
        self.assertNotRegex(self.tag.get("if", ""), r"(?i)\b(always|cancelled|failure)\s*\(",
                            "tag-release's `if` has a function that can let it run after a job it needs has failed or was cancelled")
        self.assertNotRegex("".join(f"{k}:{v}" for k, v in self.install.items()), r"continue-on-error:(?! *false *\n)",
                            "install-matrix can count as passed when it, or a step of it, fails")


if __name__ == "__main__":
    unittest.main()
