"""CI's `install-matrix` job runs its macOS leg on a push only, and the release tag still waits for the job (W6).

GitHub's macOS runners are often short, so a pull request does not wait for one; the push to `main` runs all
three legs, and `tag-release` runs only when every one has passed. A few lines of the workflow file decide this,
and they are pinned here word for word, blank and comment-only lines left out: any edit to them fails, harmless
or not, so that whoever makes it checks that the three things still hold. Plain checks cover the rest.
Standard library only. Skips where the workflow file is absent, and where `.team/` is absent: an upgrade delivers
`runtime/` and not `.github/`, so an upgraded install holds this file beside its older workflow file."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"

TRIGGERS = """\
on:
  push:
    branches: [main]
  pull_request:
"""
TAG_WAITS = """\
    needs: [markdown-lint, link-check, redaction-scan, upgrade-path, tests, lint, install-matrix]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
"""
INSTALL_HEAD = """\
  install-matrix:
    strategy:
      fail-fast: false
      matrix:
        os: ${{ fromJSON(github.event_name == 'push' && '["ubuntu-latest", "macos-latest", "windows-latest"]' || '["ubuntu-latest", "windows-latest"]') }}
    runs-on: ${{ matrix.os }}
"""


@unittest.skipUnless(WORKFLOW.is_file(), "no .github/workflows/ci.yml here")
# shortcut: an install that holds .team/ fails here after an upgrade that brings a version of this test its own
# ci.yml does not match (a clone of main made after .team/ arrived and before this change, at its first upgrade; an
# install made fresh from a release that holds .team/, when a later release changes what this test pins), upgrade
# when the matrix's `os` line or this test next changes, or when a second test that pins a file outside the
# delivered folders is wanted: give such tests a home outside the delivered folders.
@unittest.skipUnless((ROOT / ".team").is_dir(), "no .team/ here: an install, whose workflow file an upgrade leaves as it was")
class InstallMatrixLegs(unittest.TestCase):
    def setUp(self):
        lines = WORKFLOW.read_text(encoding="utf-8").splitlines(True)
        self.text = "".join(line for line in lines if line.strip() and not line.lstrip().startswith("#"))
        self.jobs = re.split(r"^  (?=\S)", self.text, flags=re.M)[1:]
        self.install = self.found(r"^  install-matrix:\n.*?(?=^  \S|\Z)", self.text)

    def found(self, pattern, text):
        m = re.search(pattern, text, re.M | re.S)
        return m.group() if m else ""

    def head(self, job):
        """The job without its steps, wherever in the job they stand."""
        return re.sub(r"^    steps:.*\n(?:    [ -].*\n?)*", "", job, flags=re.M)

    def pinned(self, expected, found, decides):
        if found != expected:
            self.fail(f"these lines of ci.yml are pinned by this test: they decide {decides}. To change them, check that "
                      f"this still holds and change the pin in the same commit.\nexpected:\n{expected}found:\n{found or '(not found)'}")

    def test_a_pull_request_runs_the_ubuntu_and_windows_legs_and_no_macos_leg(self):
        self.pinned(INSTALL_HEAD, self.head(self.install),
                    "that a pull request runs no macOS leg, and that a push to main runs all three")
        for job in self.jobs:
            name, head = job.partition(":")[0], self.head(job)
            if name != "install-matrix" and "macos" in head.lower():
                self.fail(f"the {name} job names a macOS runner, so a pull request may wait for one. If it cannot, "
                          "change this check in the same commit.")

    def test_a_push_runs_all_three_legs(self):
        self.pinned(TRIGGERS, self.found(r"^on:\n.*?(?=^\S)", self.text),
                    "that a push to main runs all three install legs, and that a push to another branch runs none")
        # The whole `os` line is pinned in the test above; this reads its first list, the one for a push.
        legs = self.found(r"\[[^]]*\]", self.found(r"^        os: .*?$", self.install)).replace('"', "")
        self.assertEqual(legs, "[ubuntu-latest, macos-latest, windows-latest]",
                         "the first list in the `os` line, the one for a push, is not the three legs")

    def test_no_check_is_written_so_that_it_cannot_fail(self):
        """Bash with set -e goes on after `! check`, and after `check && echo OK` when more commands follow (W25)."""
        found = []
        for step in re.split(r"^      - ", self.text, flags=re.M):
            lines = [line for line in step.splitlines() if line.startswith(" " * 10)]   # the commands of its run block
            for i, line in enumerate(lines):
                rest = "\n".join(lines[i + 1:])
                if line.endswith(";;"):   # one arm of a case: what follows is what stands after esac
                    rest = re.split(r"^ *esac\b.*", rest, maxsplit=1, flags=re.M)[-1]
                heard = re.match(r" *(if|elif|while|until) ", line) or "||" in line
                if re.match(r" *(\S+\) *)?! ", line) or ("&& echo " in line and rest.strip() and not heard):
                    found.append(line.strip())
        self.assertEqual(found, [], "a check that cannot fail its step: write `check || { echo \"FAILED: ...\"; exit 1; }`")

    def test_the_release_tag_still_needs_the_install_matrix_job(self):
        tag = self.found(r"^  tag-release:\n.*?(?=^  \S|\Z)", self.text)
        self.pinned(TAG_WAITS, self.found(r"^    needs:.*?(?=^    runs-on:)", tag),
                    "that a release is tagged only after every install leg has passed")
        self.assertEqual(re.findall(r".*continue-on-error['\"]?\s*:.*", self.install), [],
                         "install-matrix has this line: unless its value is false, a failed leg can count "
                         "as passed and the release go out")


if __name__ == "__main__":
    unittest.main()
