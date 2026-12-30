"""CI's `tests` job, run as GitHub runs it, on small planted test files (W19).

The commands are read from `.github/workflows/ci.yml` and run in a scratch tree; no line of them is compared with a
text, so an edit that does no harm does not fail here. The real suite is never run. A workflow in which these steps
cannot be found fails, and so does a condition that this test cannot judge. Standard library only, so the few
lines of YAML it needs are read by hand."""
import fnmatch
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
LIMIT = 120  # seconds for one step; a planted one takes about one
PASS = "pass"
NEEDS_EXAMPLE = "self.assertTrue(pathlib.Path('example/one.md').is_file(), 'no example here')"
# passes only when another planted file is under way at the same moment
MEET = """\
(LOG / ME).touch()
end = time.time() + 30
while len(list(LOG.iterdir())) < 2 and time.time() < end:
    time.sleep(0.02)
self.assertGreaterEqual(len(list(LOG.iterdir())), 2)"""
# fails when more files are under way at the same moment than there are processors
COUNT = """\
(LOG / ME).touch()
for _ in range(20):
    self.assertLessEqual(len(list(LOG.iterdir())), os.cpu_count())
    time.sleep(0.02)
(LOG / ME).unlink()"""


def job():
    """The text of the `tests` job, comments and all."""
    m = re.search(r"^  tests:\n(.*?)(?=^  \S|\Z)", WORKFLOW.read_text(encoding="utf-8"), re.M | re.S)
    if not m:
        raise AssertionError("ci.yml has no `tests` job")
    return m.group(1)


# shortcut: a step's `env:` and `working-directory:` are not read, upgrade when a step of this job gets one.
def steps():
    """[{key: value}] for each step of the job that runs a command."""
    _, found, text = job().partition("    steps:\n")
    out = []
    for part in re.split(r"^      - ", text, flags=re.M)[1:]:
        # a key of the step stands at 8 columns once the dash is a blank; its value goes on while lines are deeper
        keys = dict(re.findall(r"^        ([\w-]+):[ ]*(.*(?:\n(?:          .*|[ ]*(?=\n)))*)", "        " + part, re.M))
        if "run" in keys:
            first, _, rest = keys["run"].partition("\n")
            keys["run"] = textwrap.dedent(rest) if re.match(r"[|>]", first) else first
            out.append(keys)
    if not found or len(out) < 2:
        raise AssertionError(f"the `tests` job has {len(out)} steps that run a command; its two runs need two")
    return out


def not_listed(top):
    """The test files of the tree `top` that stand in a folder below a test folder. The job and the `suite` gate name the
    files of the two test folders themselves, and the runner takes no other. `unittest discover`, which the job used
    before, went down into each folder that is a package; a file in a folder that is none ran nowhere."""
    found = []
    for folder in ("runtime/tests", ".team/tests"):
        for d, _, names in os.walk(top / folder, followlinks=True):  # discover follows a link to a folder too
            if pathlib.Path(d) != top / folder:
                found += [str(pathlib.Path(d, n).relative_to(top)) for n in names if fnmatch.fnmatchcase(n, "test*.py")]
    return sorted(found)


class EveryTestFileIsListed(unittest.TestCase):
    def test_no_test_file_stands_where_the_job_and_the_gate_do_not_look(self):
        self.assertEqual(not_listed(ROOT), [], "these files run nowhere: move them up, into the test folder itself")

    def test_the_gate_names_every_file_that_the_job_names(self):
        gates = json.loads((ROOT / ".team" / "gates.json").read_text(encoding="utf-8"))["gates"]
        words = next(g["command"] for g in gates if g["id"] == "suite").split()
        for folder in ("runtime/tests", ".team/tests"):
            self.assertIn(f"{folder}/test*.py", words)

    def test_each_form_that_discover_would_have_run_is_found(self):
        top = pathlib.Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, top, True)
        for name in ("runtime/tests/test_a.py", "runtime/tests/helpers/__init__.py", "runtime/tests/helpers/tool.py",
                     "runtime/tests/upgrade/__init__.py", "runtime/tests/upgrade/test_c.py",
                     "runtime/tests/upgrade/deep/testd.py", ".team/tests/test_b.py", ".team/tests/plain/test_e.py",
                     "elsewhere/test_f.py"):
            (top / name).parent.mkdir(parents=True, exist_ok=True)
            (top / name).write_text("")
        (top / "runtime/tests/linked").symlink_to(top / "elsewhere")
        self.assertEqual(not_listed(top), [".team/tests/plain/test_e.py", "runtime/tests/linked/test_f.py",
                                           "runtime/tests/upgrade/deep/testd.py", "runtime/tests/upgrade/test_c.py"])


class MaintenanceIsOff(unittest.TestCase):
    def test_git_reads_the_setting_of_each_job_that_copies_or_clones_a_repository(self):
        """Git ignores a setting whose name it does not know, in silence, so git itself is asked what the workflow's `env:` says."""
        text = WORKFLOW.read_text(encoding="utf-8")
        for name in ("upgrade-path", "install-matrix"):
            with self.subTest(job=name), tempfile.TemporaryDirectory() as home:
                m = re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", text, re.M | re.S)
                self.assertTrue(m, "ci.yml has no such job")
                head, _, rest = m.group(1).partition("    steps:\n")
                env = {}
                for block in (re.search(r"^env:\n((?:  .*\n)+)", text, re.M), re.search(r"^    env:\n((?:      .*\n)+)", head, re.M)):
                    env.update(re.findall(r"""^ +(\w+): *["']?(.*?)["']? *$""", block.group(1), re.M) if block else ())
                p = subprocess.run(["git", "config", "--type=bool", "maintenance.auto"], cwd=home, text=True,
                                   env={"PATH": os.environ["PATH"], "HOME": home, "GIT_CONFIG_NOSYSTEM": "1", **env},
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                self.assertEqual((p.returncode, p.stdout), (0, "false\n"), f"the env: that reaches it: {env}")
                self.assertNotIn("GIT_CONFIG", rest, "a step sets it again")


class TestsJob(unittest.TestCase):
    def setUp(self):
        self.top = pathlib.Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.top, True)
        self.tree, self.log = self.top / "tree", self.top / "log"
        for d in ("tree/runtime/tests", "tree/.team/tests", "tree/example", "log", "home", "runner", "tmp"):
            (self.top / d).mkdir(parents=True)
        (self.tree / "example" / "one.md").write_text("one\n")
        shutil.copy(ROOT / ".team" / "run-tests.sh", self.tree / ".team")

    def plant(self, path, body=PASS):
        lines = "".join(f"        {line}\n" for line in body.splitlines())
        (self.tree / path).write_text(
            f"import os, pathlib, time, unittest\nLOG = pathlib.Path({str(self.log)!r})\nME = {path.replace('/', '_')!r}\n"
            f"class T(unittest.TestCase):\n    def test_{pathlib.Path(path).stem}(self):\n{lines}", encoding="utf-8")

    def start_again(self):
        """No planted test file, and no copy of an earlier run."""
        for f in self.tree.glob("*/tests/test_*.py"):
            f.unlink()
        shutil.rmtree(self.top / "runner")
        (self.top / "runner").mkdir()

    def run_job(self):
        """[(exit code, output)] of each step, in turn, up to and with the first that fails, as GitHub does."""
        env = {"PATH": os.environ["PATH"], "HOME": str(self.top / "home"), "RUNNER_TEMP": str(self.top / "runner"),
               "TMPDIR": str(self.top / "tmp"), "GITHUB_WORKSPACE": str(self.tree), "CI": "true"}
        done = []
        for step in steps():
            for f in self.log.iterdir():
                f.unlink()
            p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]], cwd=self.tree,
                               env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=LIMIT)
            done.append((p.returncode, p.stdout))
            if p.returncode:
                break
        return done

    def assert_all_ran_twice(self, done, names):
        text = "".join(out for _, out in done)
        self.assertEqual([rc for rc, _ in done if rc], [], text)
        for name in names:
            self.assertEqual(len(re.findall(rf"^{name} \(.* ok$", text, re.M)), 2, f"{name}, by name, twice in:\n{text}")

    def test_every_file_of_both_folders_runs_in_both_runs_and_is_named(self):
        self.plant("runtime/tests/test_one.py")
        self.plant("runtime/tests/testtwo.py")
        self.plant(".team/tests/test_three.py")
        self.assert_all_ran_twice(self.run_job(), ("test_test_one", "test_testtwo", "test_test_three"))

    def test_a_file_that_always_fails_makes_the_first_run_red_and_is_named(self):
        for bad in ("runtime/tests/test_bad.py", ".team/tests/test_bad.py"):
            with self.subTest(bad=bad):
                self.start_again()
                self.plant("runtime/tests/test_one.py")
                self.plant(".team/tests/test_two.py")
                self.plant(bad, "self.fail('on purpose')")
                done = self.run_job()
                self.assertNotEqual(done[-1][0], 0, done[-1][1])
                self.assertIn(bad, done[-1][1].rstrip("\n").rpartition("\n")[2])
                text = "".join(out for _, out in done)
                self.assertEqual(len(re.findall(r"^test_test_one \(", text, re.M)), 1, "the second run started")

    def test_a_file_that_needs_example_makes_only_the_second_run_red_and_is_named(self):
        for bad in ("runtime/tests/test_bad.py", ".team/tests/test_bad.py"):
            with self.subTest(bad=bad):
                self.start_again()
                self.plant("runtime/tests/test_one.py")
                self.plant(".team/tests/test_two.py")
                self.plant(bad, NEEDS_EXAMPLE)
                done = self.run_job()
                self.assertGreater(len(done), 1, done[-1][1])
                self.assertIn("test_test_bad", "".join(out for _, out in done[:-1]))
                self.assertNotEqual(done[-1][0], 0, done[-1][1])
                self.assertIn(bad, done[-1][1].rstrip("\n").rpartition("\n")[2])
        self.assertTrue((self.tree / "example" / "one.md").is_file(), "the checkout itself lost its example/")

    def test_a_folder_with_no_test_file_is_red(self):
        for only in ("runtime/tests/test_one.py", ".team/tests/test_one.py"):
            with self.subTest(only=only):
                self.start_again()
                self.plant(only)
                self.assertNotEqual(self.run_job()[-1][0], 0)

    def test_files_run_side_by_side_and_no_more_than_one_for_each_processor(self):
        if os.cpu_count() < 2:
            self.skipTest("one processor")
        self.plant("runtime/tests/test_one.py", MEET)
        self.plant(".team/tests/test_two.py", MEET)
        self.assert_all_ran_twice(self.run_job(), ("test_test_one", "test_test_two"))
        self.start_again()
        names = [f"test_n{n}" for n in range(os.cpu_count() + 2)]
        for name in names:
            self.plant(f"runtime/tests/{name}.py", COUNT)
        self.plant(".team/tests/test_two.py")
        self.assert_all_ran_twice(self.run_job(), [f"test_{name}" for name in names])

    def test_nothing_in_the_job_lets_a_failed_or_skipped_run_count_as_passed(self):
        self.assertEqual(re.findall(r"^ *(?:- )?continue-on-error\s*:(?!\s*false\s*(?:#.*)?$).*", job(), re.M), [],
                         "GitHub would show a failed run as passed")
        self.assertEqual(re.findall(r"^    ['\"]?needs['\"]?\s*:.*", job(), re.M), [],
                         "GitHub skips this job when one that it needs fails; this test cannot judge what a pull request sees then")
        # `always()` and `!cancelled()` can only make a step run where it would not have
        safe = ("success()", "always()", "!cancelled()")
        ifs = [re.sub(r"^\$\{\{\s*|\s*\}\}$", "", v.strip("'\"")).strip()
               for v in re.findall(r"^    (?:    |  - )?if:[ ]*(.*?)[ ]*$", job(), re.M)]
        self.assertEqual([v for v in ifs if v not in safe], [],
                         "a run that this condition leaves out counts as passed; this test cannot judge it")


if __name__ == "__main__":
    unittest.main()
