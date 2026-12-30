"""`.team/run-tests.sh` runs its files side by side when asked (`-j N`), and no file can fail, or not run, unseen (W19).

Each test plants small test files in a scratch tree that holds a copy of the runner, and runs that copy. Standard
library only. These tests stand in `.team/tests/`, which an upgrade does not deliver, as it does not deliver the runner."""
import os
import pathlib
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

TEAM = pathlib.Path(__file__).resolve().parents[1]
HEAD = "import os, pathlib, signal, sys, time, unittest\nLOG = pathlib.Path({log!r})\nME = {me!r}\n"
TEST = "class T(unittest.TestCase):\n    def test_it(self):\n"
LIMIT = 60  # seconds; a planted run takes about one
GONE = 10  # seconds for a killed process to go: Linux lists it until its parent, or init, has cleared it


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


class Planted(unittest.TestCase):
    def setUp(self):
        self.top = pathlib.Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.top, True)
        self.log, self.tmp = self.top / "log", self.top / "tmp"
        for d in ("runtime/tests", ".team/tests", "log", "tmp"):
            (self.top / d).mkdir(parents=True)
        for name in ("run-tests.sh", "measure-tests.py"):
            shutil.copy(TEAM / name, self.top / ".team" / name)

    def plant(self, name, body="pass", pad=0, folder="runtime/tests"):
        """One planted file with one test that runs `body`; `pad` makes the file that many bytes larger."""
        path = f"{folder}/{name}"
        lines = "".join(f"        {line}\n" for line in body.splitlines())
        text = HEAD.format(log=str(self.log), me=path.replace("/", "_")) + TEST + lines + "#" * pad + "\n"
        (self.top / path).write_text(text, encoding="utf-8")
        return path

    def start(self, *args, stdin=subprocess.DEVNULL, env=None):
        """The runner, in a session of its own, so that a planted kill can never reach this test's own run. The signals
        are set back, because bash cannot trap one that its caller ignored (`nohup`: HUP; a script's `&`: INT, QUIT)."""
        def signals_back():
            for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGQUIT, signal.SIGTERM):
                signal.signal(sig, signal.SIG_DFL)
        return subprocess.Popen(["bash", ".team/run-tests.sh", *args], cwd=self.top, stdin=stdin,
                                preexec_fn=signals_back,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
                                env={**os.environ, "TMPDIR": str(self.tmp), **(env or {})})

    def run_files(self, *args, **more):
        p = self.start(*args, **more)
        try:
            out, _ = p.communicate(timeout=LIMIT)
        except subprocess.TimeoutExpired:
            p.terminate()
            self.fail(f"the runner did not end in {LIMIT} s: {args}")
        return p.returncode, out

    def last(self, out):
        return out.rstrip("\n").rpartition("\n")[2]

    def ran(self):
        return {p.name for p in self.log.iterdir()}


MARK = "(LOG / ME).touch()"
# passes only when the other files of its group are under way at the same moment
MEET = """\
(LOG / ME).touch()
end = time.time() + {wait}
while len(list(LOG.iterdir())) < {n} and time.time() < end:
    time.sleep(0.02)
self.assertGreaterEqual(len(list(LOG.iterdir())), {n})"""
# fails when more than n files are under way at the same moment
COUNT = """\
(LOG / ME).touch()
for _ in range(20):
    now = len(list(LOG.iterdir()))
    self.assertLessEqual(now, {n})
    time.sleep(0.02)
(LOG / ME).unlink()"""
ORDER = """\
with open(LOG / "order", "a") as f:
    f.write(ME + "\\n")"""


class SideBySide(Planted):
    def test_with_the_option_files_run_at_the_same_time(self):
        files = [self.plant(f"test_{n}.py", MEET.format(n=3, wait=30)) for n in "abc"]
        rc, out = self.run_files("-j", "3", *files)
        self.assertEqual(rc, 0, out)

    def test_never_more_files_at_a_time_than_the_number(self):
        files = [self.plant(f"test_{n}.py", COUNT.format(n=2)) for n in "abcdef"]
        rc, out = self.run_files("-j", "2", *files)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.last(out), "run-tests: 6 of 6 files ran; failed: none")

    def test_each_file_runs_once_though_mkdir_says_yes_to_two_callers(self):
        # as uutils 0.8.0, the `mkdir` of Ubuntu 26.04, can when two calls race; this one does so every time
        (self.top / "bin").mkdir()
        planted = self.top / "bin" / "mkdir"
        planted.write_text(f'#!/bin/sh\n"{shutil.which("mkdir")}" "$@" 2>/dev/null && exit 0\n'
                           'for last; do :; done\n[ -d "$last" ]\n')
        planted.chmod(0o755)
        files = [self.plant(f"test_{n}.py", ORDER + "\ntime.sleep(0.3)") for n in "abcdef"]
        rc, out = self.run_files("-j", "4", *files, env={"PATH": f"{planted.parent}:{os.environ['PATH']}"})
        self.assertEqual(sorted((self.log / "order").read_text().split()), [f.replace("/", "_") for f in files], out)
        self.assertEqual(rc, 0, out)

    def test_without_the_option_one_file_at_a_time_in_the_order_given(self):
        files = [self.plant(f"test_{n}.py", COUNT.format(n=1) + "\n" + ORDER.replace("LOG /", "LOG.parent /"), pad=pad)
                 for n, pad in (("a", 10), ("b", 9000), ("c", 100))]
        rc, out = self.run_files(*files)
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.top / "order").read_text().split(), [f.replace("/", "_") for f in files])
        self.assertNotIn("run-tests:", out)

    def test_the_largest_file_starts_first_and_the_smallest_last(self):
        sizes = (("test_a.py", 10, "runtime/tests"), ("test_b.py", 900, "runtime/tests"),
                 ("test_c.py", 20000, ".team/tests"), ("test_d.py", 5000, "runtime/tests"))
        a, b, c, d = [self.plant(name, ORDER, pad, folder) for name, pad, folder in sizes]
        rc, out = self.run_files("-j", "1", a, b, c, d)
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.log / "order").read_text().split(), [f.replace("/", "_") for f in (c, d, b, a)])

    def test_each_output_is_whole_under_its_files_name_in_the_order_given(self):
        body = "for n in range(8):\n    print(ME, n, flush=True)\n    time.sleep(0.03)\nsys.stdout.write(ME + ' end')"
        files = [self.plant(f"test_{n}.py", body, pad) for n, pad in (("a", 0), ("b", 500), ("c", 9000))]
        rc, out = self.run_files("-j", "3", "-v", *files)
        self.assertEqual(rc, 0, out)
        heads = [line for line in out.splitlines() if line.startswith("== ")]
        self.assertEqual(heads, [f"== {f}" for f in files])
        for f, part in zip(files, out.split("== ")[1:]):
            me = f.replace("/", "_")
            self.assertEqual(part.count("runtime_tests_"), 9, part)
            self.assertIn("".join(f"{me} {n}\n" for n in range(8)), part)
            self.assertIn(f"{me} end", part)
            self.assertIn("test_it (", part)  # -v: the name of each test
        self.assertEqual(self.last(out), "run-tests: 3 of 3 files ran; failed: none")

    def test_two_files_of_one_name_are_not_mixed_up(self):
        a = self.plant("test_same.py", MARK)
        b = self.plant("test_same.py", MARK + "\nself.fail('the second')", folder=".team/tests")
        for args in ((a, b), ("-j", "2", a, b)):
            with self.subTest(args=args):
                shutil.rmtree(self.log)
                self.log.mkdir()
                rc, out = self.run_files(*args)
                self.assertEqual(rc, 1, out)
                self.assertEqual(self.ran(), {"runtime_tests_test_same.py", ".team_tests_test_same.py"})
                if "-j" in args:
                    self.assertEqual(self.last(out), f"run-tests: 2 of 2 files ran; failed: {b}")


    def test_a_full_path_to_a_file_of_the_team_folder(self):
        self.plant("test_same.py", "self.fail('the wrong one')")
        full = str(self.top / self.plant("test_same.py", MARK, folder=".team/tests"))
        for args in ((full,), ("-j", "2", full)):
            with self.subTest(args=args):
                rc, out = self.run_files(*args)
                self.assertEqual(rc, 0, out)
                self.assertEqual(self.ran(), {".team_tests_test_same.py"})

    def test_a_commit_in_a_test_starts_no_maintenance_that_a_clone_could_meet(self):
        body = ("import subprocess\nrepo, trace = os.environ['TMPDIR'] + '/repo', LOG / 'trace'\n"
                "subprocess.run(['git', 'init', '-q', repo], check=True)\n"
                "subprocess.run(['git', '-C', repo, 'commit', '-q', '--allow-empty', '-m', 'one'], check=True,\n"
                "               env=dict(os.environ, GIT_TRACE2_EVENT=str(trace)))\n"
                "self.assertIn('\"commit\"', trace.read_text())\nself.assertNotIn('\"maintenance\"', trace.read_text())")
        a = self.plant("test_a.py", body)
        for args in ((a,), ("-j", "2", a)):
            with self.subTest(args=args):
                shutil.rmtree(self.log)
                self.log.mkdir()
                # COUNT 0: a setting that the caller has in its environment does not stand in for the runner's own
                rc, out = self.run_files(*args, env={"GIT_CONFIG_COUNT": "0"})
                self.assertEqual(rc, 0, out)

    def test_side_by_side_no_test_reads_the_standard_input_of_the_runner(self):
        a = self.plant("test_a.py", "self.assertTrue(os.path.samestat(os.fstat(0), os.stat(os.devnull)))")
        rc, out = self.run_files("-j", "2", a, stdin=subprocess.PIPE)
        self.assertEqual(rc, 0, out)


class NothingFailsUnseen(Planted):
    def bad_file(self, name, text=None, body=None, says=""):
        """A run of three files, the middle one bad: it is red, it names that file alone, and the other two still ran."""
        for folder in ("runtime/tests", ".team/tests"):
            good = [self.plant("test_a.py", MARK), self.plant("test_z.py", MARK)]
            bad = self.plant(name, body or "pass", folder=folder)
            if text is not None:
                (self.top / bad).write_text(text, encoding="utf-8")
            rc, out = self.run_files("-j", "2", good[0], bad, good[1])
            self.assertEqual(rc, 1, out)
            self.assertRegex(self.last(out), r"^run-tests: [23] of 3 files ran; failed: ")
            self.assertEqual(self.last(out).partition("failed: ")[2], bad + says, out)
            self.assertLessEqual({"runtime_tests_test_a.py", "runtime_tests_test_z.py"}, self.ran(), out)
            self.assertEqual(list(self.tmp.iterdir()), [], "a temporary folder is left")

    def test_a_file_that_fails(self):
        self.bad_file("test_bad.py", body="self.fail('on purpose')")

    def test_a_file_that_cannot_be_loaded(self):
        self.bad_file("test_bad.py", text="def broken(:\n")

    def test_a_file_with_no_test_in_it(self):
        self.bad_file("test_bad.py", text="import unittest\n")

    def test_a_file_whose_python_is_killed(self):
        self.bad_file("test_bad.py", body="os.kill(os.getpid(), signal.SIGKILL)")

    def test_a_file_that_leaves_with_success_before_its_tests_end(self):
        self.bad_file("test_bad.py", body="os._exit(0)", says=" (ran no test to its end)")

    def test_a_file_whose_own_shell_is_killed(self):
        self.bad_file("test_bad.py", body="os.kill(os.getpgrp(), signal.SIGKILL)\ntime.sleep(0.5)",
                      says=" (did not finish)")

    def test_a_file_name_with_a_space(self):  # unittest loads no such file, so it can only be red
        self.bad_file("test_b ad.py")

    def test_a_file_skipped_whole_is_not_a_failure(self):
        skipped = self.plant("test_skipped.py")
        (self.top / skipped).write_text("import unittest\nclass T(unittest.TestCase):\n    @classmethod\n"
                                        "    def setUpClass(cls):\n        raise unittest.SkipTest('not here')\n"
                                        "    def test_it(self):\n        pass\n", encoding="utf-8")
        rc, out = self.run_files("-j", "2", skipped, self.plant("test_a.py"))
        self.assertEqual(rc, 0, out)

    def test_a_name_that_does_not_exist(self):
        a = self.plant("test_a.py", MARK)
        for missing in ("runtime/tests/test_none.py", ".team/tests/test_a.py", ".team/tests/test_*.py"):
            with self.subTest(missing=missing):
                rc, out = self.run_files("-j", "2", a, missing)
                self.assertEqual(rc, 2, out)
                self.assertIn(f"run-tests: no such test file: {missing}", out)
                self.assertEqual(self.ran(), set(), "a file ran, though the list is wrong")
        rc, out = self.run_files(".team/tests/test_a.py")
        self.assertEqual((rc, out), (1, "run-tests: no such test file: .team/tests/test_a.py\n"))

    def test_no_file_at_all(self):
        for args in ((), ("-j", "2"), ("-j", "2", "-v")):
            with self.subTest(args=args):
                rc, out = self.run_files(*args)
                self.assertEqual((rc, out), (2, "run-tests: name one or more test files\n"))

    def test_the_option_without_a_usable_number(self):
        a = self.plant("test_a.py", MARK)
        for args in (("-j",), ("-j", a), ("-j", "", a), ("-j", "0", a), ("-j", "-1", a), ("-j", "two", a),
                     ("-j", "2x", a), ("-j", "99999999999999999999", a)):
            with self.subTest(args=args):
                rc, out = self.run_files(*args)
                self.assertEqual(rc, 2, out)
                self.assertIn("run-tests: -j needs a number", out)
        self.assertEqual(self.ran(), set())

    def test_no_place_for_the_results(self):
        a = self.plant("test_a.py", MARK)
        self.tmp.rmdir()
        self.tmp.write_text("not a folder")
        rc, out = self.run_files("-j", "2", a)
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("failed: none", out)

    def test_a_result_that_cannot_be_written(self):
        # the file's own result folder loses its write permission while its test runs
        if os.geteuid() == 0:
            self.skipTest("root writes everywhere")
        body = ("d = pathlib.Path(os.environ['HOME']).parents[1]\nd.chmod(0o500)")
        a = self.plant("test_a.py", body)
        rc, out = self.run_files("-j", "1", a)
        for d in self.tmp.rglob("*"):
            if d.is_dir():
                d.chmod(0o700)
        self.assertNotEqual(rc, 0, out)
        self.assertIn(f"run-tests: 0 of 1 files ran; failed: {a} (did not finish)", out)


class Stopped(Planted):
    def test_a_run_stopped_by_hand_is_red_and_leaves_nothing_behind(self):
        body = "(LOG / (ME + '.%d' % os.getpid())).touch()\ntime.sleep(120)"
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with self.subTest(sig=sig.name):
                self.setUp()  # a scratch tree of its own: a case that fails leaves nothing to the next one
                files = [self.plant(f"test_{n}.py", body) for n in "abc"]
                p = self.start("-j", "2", *files)
                end = time.time() + LIMIT
                while len(self.ran()) < 2 and p.poll() is None and time.time() < end:
                    time.sleep(0.02)
                self.assertEqual(len(self.ran()), 2, "the files did not start")
                p.send_signal(sig)
                out, _ = p.communicate(timeout=LIMIT)
                self.assertEqual(p.returncode, 128 + sig, out)
                self.assertNotIn("failed: none", out)
                pids = [int(name.rpartition(".")[2]) for name in self.ran()]
                self.assertEqual(len(pids), 2, "a file started after the stop")
                end = time.time() + GONE
                for pid in pids:
                    while alive(pid) and time.time() < end:
                        time.sleep(0.02)
                    with self.assertRaises(ProcessLookupError, msg="a test still runs"):
                        os.kill(pid, 0)
                self.assertEqual(list(self.tmp.iterdir()), [], "a temporary folder is left")

    def test_a_signal_goes_only_to_a_worker_that_still_runs(self):
        # bash reads the file that BASH_ENV names first: it writes down each `kill` of the runner, then does it
        (self.top / "note").write_text(f'kill() {{ echo "$*" >> "{self.top}/kills"; builtin kill "$@"; }}\n')
        env, kills = {"BASH_ENV": str(self.top / "note")}, self.top / "kills"
        group = "(LOG / (ME + '.%d' % os.getpgrp())).touch()\n"
        short, long = self.plant("test_s.py", group), self.plant("test_l.py", group + "time.sleep(120)")
        rc, out = self.run_files("-j", "2", short, env=env)
        self.assertEqual(rc, 0, out)
        self.assertFalse(kills.exists(), "a normal end sent a signal")
        for f in self.log.iterdir():
            f.unlink()

        def worker(me):
            return next((int(n.rpartition(".")[2]) for n in self.ran() if me in n), None)
        p = self.start("-j", "2", short, long, env=env)
        end = time.time() + LIMIT
        while not (worker("test_l") and worker("test_s") and not alive(worker("test_s"))) and time.time() < end:
            time.sleep(0.02)
        p.send_signal(signal.SIGTERM)
        out, _ = p.communicate(timeout=LIMIT)
        self.assertEqual(p.returncode, 143, out)
        self.assertEqual(kills.read_text(), f"-KILL -- -{worker('test_l')}\n")

    def test_a_test_gets_the_same_signals_as_without_the_option(self):
        a = self.plant("test_a.py", "self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)")
        for args in ((a,), ("-j", "2", a)):
            with self.subTest(args=args):
                rc, out = self.run_files(*args)
                self.assertEqual(rc, 0, out)


class Measured(Planted):
    def measure(self, *files):
        return subprocess.run(["python3", ".team/measure-tests.py", "out.json", *files], cwd=self.top,
                              capture_output=True, text=True, timeout=LIMIT)

    def test_the_measuring_script_reads_a_file_of_the_team_folder(self):
        p = self.measure(self.plant("test_a.py", folder=".team/tests"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((self.top / "out.json").read_text(), '{\n "test_a.T.test_it": "pass"\n}\n')

    def test_the_measuring_script_measures_a_file_named_twice_once(self):
        a = self.plant("test_a.py")
        p = self.measure(a, a, f"./{a}", str(self.top / a))
        self.assertEqual((p.returncode, p.stdout), (0, "measure-tests: 1 tests: 1 pass\n"), p.stderr)

    def test_the_measuring_script_refuses_two_files_whose_results_share_a_key(self):
        p = self.measure(self.plant("test_a.py", "self.fail()"), self.plant("test_a.py", folder=".team/tests"))
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertIn("test_a.T.test_it", p.stderr)
        self.assertFalse((self.top / "out.json").exists())


if __name__ == "__main__":
    unittest.main()
