"""CI's `install-matrix` job runs its macOS leg on a push only, and the release tag still waits for the job (W6).

GitHub's macOS runners are often short, so a pull request does not wait for one; the push to `main` runs all
three legs, and `tag-release` needs them. Standard library only: reads the workflow file's text. Skips where
the workflow file is absent, and where `.team/` is absent: an upgrade delivers `runtime/` and not `.github/`,
so an upgraded install holds this file beside its older workflow file."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
BY_EVENT = re.compile(r"\$\{\{ fromJSON\(github\.event_name == '(\w+)' && '(\[[^']*\])' \|\| '(\[[^']*\])'\) \}\}")


@unittest.skipUnless(WORKFLOW.is_file(), "no .github/workflows/ci.yml here")
# shortcut: an install made fresh from a release that holds .team/ fails here after an upgrade that changes this
# matrix again, upgrade when the matrix's `os` line or this test next changes, or when a second test that pins a
# file outside the delivered folders is wanted: give such tests a home outside the delivered folders.
@unittest.skipUnless((ROOT / ".team").is_dir(), "no .team/ here: an install, whose workflow file an upgrade leaves as it was")
class InstallMatrixLegs(unittest.TestCase):
    def job(self, name):
        """The job's lines, without comment lines."""
        text = WORKFLOW.read_text(encoding="utf-8")
        m = re.search(rf"^  {name}:\n((?:(?:    .*)?\n)*)", text, re.M)
        self.assertIsNotNone(m, f"no {name} job in ci.yml")
        return "".join(line for line in m.group(1).splitlines(True) if not line.lstrip().startswith("#"))

    def legs(self, event):
        """The `os` list the job's matrix has on this event: a plain list, or one list per event."""
        m = re.search(r"^      matrix:\n        os: (.+)\n    \S", self.job("install-matrix"), re.M)
        self.assertIsNotNone(m, "install-matrix's matrix is not one `os` line")
        value = m.group(1)
        by_event = BY_EVENT.fullmatch(value)
        if by_event:
            return json.loads(by_event.group(2 if event == by_event.group(1) else 3))
        self.assertRegex(value, r"^\[[\w, -]+\]$", "this test cannot read the matrix's `os` value")
        return value[1:-1].split(", ")

    def test_a_pull_request_runs_the_ubuntu_and_windows_legs_and_no_macos_leg(self):
        self.assertEqual(self.legs("pull_request"), ["ubuntu-latest", "windows-latest"])

    def test_a_push_runs_all_three_legs(self):
        self.assertEqual(self.legs("push"), ["ubuntu-latest", "macos-latest", "windows-latest"])

    def test_the_release_tag_still_needs_the_install_matrix_job(self):
        m = re.search(r"^    needs: \[(.+)\]$", self.job("tag-release"), re.M)
        self.assertIsNotNone(m, "tag-release has no `needs` list")
        self.assertIn("install-matrix", m.group(1).split(", "))


if __name__ == "__main__":
    unittest.main()
