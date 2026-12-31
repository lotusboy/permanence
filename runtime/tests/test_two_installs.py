"""W24: two installs at the same moment. The second waits for the first, a killed install blocks nobody, and a
file that an install changes is never seen, or left, half-written.

No test hopes for a race: one install is stopped at a known point, or a stub tool does the second program's work
at a known point. Every process has a 1 MB limit on file size and a time limit, and is killed at the end: without
them the old fault fills the disk. Standard library only; scratch folders."""
import json
import os
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[1]
BLOCK = "<!-- perma:begin -->\nthe block\n<!-- perma:end -->\n"
OLD = "<!-- perma:begin -->\nold\n<!-- perma:end -->\n\nmy own text\n"
WAITS = "Waiting for it to end"
SETTINGS = {"claude-code": ".claude/settings.json", "antigravity": ".gemini/config/hooks.json",
            "devin": ".config/devin/config.json"}


def limits():
    os.setsid()
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))


class Scratch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(os.path.realpath(tmp.name))
        self.home, self.perma, self.bin = self.root / "home", self.root / "permanence", self.root / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        shutil.copytree(RUNTIME, self.perma / "runtime", ignore=shutil.ignore_patterns("tests", "__pycache__", "logs"))

    def start(self, *command, stubs=False, **env):
        env = dict(os.environ, HOME=str(self.home), PERMA_DIR=str(self.perma), **env)
        env.pop("PERMA_ATTENTION_FILE", None)
        if stubs:
            env["PATH"] = f"{self.bin}{os.pathsep}{env['PATH']}"
        out = open(self.root / f"out{time.monotonic_ns()}", "w+")
        p = subprocess.Popen([str(c) for c in command], stdin=subprocess.DEVNULL, stdout=out, stderr=out, env=env,
                             preexec_fn=limits)
        p.out = out.name
        self.addCleanup(out.close)
        self.addCleanup(self.end, p)
        return p

    def end(self, p):
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
        p.wait(10)

    def install(self, **kw):
        return self.start("bash", self.perma / "runtime" / "install.sh", **kw)

    def said(self, p):
        return Path(p.out).read_text()

    def until(self, true, what):
        stop = time.monotonic() + 30
        while not true():
            self.assertLess(time.monotonic(), stop, what)
            time.sleep(0.02)

    def stub(self, tool, text):
        (self.bin / tool).write_text("#!/bin/bash\n" + text)
        (self.bin / tool).chmod(0o755)


class OneAtATime(Scratch):
    def stopped_install(self):
        """An install that stands still in step 4, inside a program that it started, until self.go()."""
        d = self.perma / "runtime" / "bindings" / "aa-stop"
        d.mkdir()
        (d / "detect").write_text('#!/bin/bash\n[ -e "$HOME/at" ] && exit 1\n: > "$HOME/at"\n'
                                  'for ((i = 0; i < 600; i++)); do [ -e "$HOME/go" ] && exit 1; sleep 0.1; done\nexit 1\n')
        (d / "detect").chmod(0o755)
        p = self.install()
        self.until((self.home / "at").exists, "the first install did not reach its stop")
        return p

    def go(self):
        (self.home / "go").touch()

    def whole(self):
        self.assertEqual((self.home / ".claude/CLAUDE.md").read_text().count("<!-- perma:begin"), 1)
        self.assertIn("hooks", json.loads((self.home / SETTINGS["claude-code"]).read_text()))
        self.assertEqual((self.home / ".perma-install.lock").read_bytes(), b"")

    def test_a_second_install_waits_and_then_both_end_right(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude/CLAUDE.md").write_text("my own text\n")
        a = self.stopped_install()
        b = self.install()
        self.until(lambda: WAITS in self.said(b), "the second install did not wait")
        self.assertNotIn("runtime @", self.said(b), "it went on beside the first")
        self.go()
        self.assertEqual((a.wait(60), b.wait(60)), (0, 0), self.said(a) + self.said(b))
        self.assertEqual(self.said(b).count(WAITS), 1)
        self.whole()
        self.assertTrue((self.home / ".claude/CLAUDE.md").read_text().endswith("\nmy own text\n"))

    def test_a_killed_install_holds_the_lock_only_while_its_program_runs(self):
        a = self.stopped_install()
        os.kill(a.pid, signal.SIGKILL)
        a.wait(10)
        b = self.install()
        self.until(lambda: WAITS in self.said(b), "the killed install's program still runs, and nobody waited for it")
        self.go()
        self.assertEqual(b.wait(60), 0, self.said(b))
        self.whole()

    def test_an_install_that_waited_long_enough_stops_and_says_what_to_do(self):
        self.stopped_install()
        self.stub("sleep", "exit 0\n")   # 300 tries, with no second between them
        b = self.install(stubs=True)
        self.assertEqual(b.wait(60), 1, self.said(b))
        last = self.said(b).splitlines()[-1]
        self.assertIn("FAILED", last)
        self.assertIn("re-run install.sh", last)
        self.assertFalse((self.home / ".claude").exists(), "it wrote something")

    def test_with_no_lock_to_be_had_one_line_says_so_and_the_install_goes_on(self):
        broken = "exit 69\n"
        for name, make in (("a folder at its name", (self.home / ".perma-install.lock").mkdir),
                           ("tools that do not work", lambda: (self.stub("flock", broken), self.stub("perl", broken)))):
            with self.subTest(name):
                make()
                p = self.install(stubs=True)
                self.assertEqual(p.wait(60), 0, self.said(p))
                self.assertEqual(self.said(p).count("install lock: none can be had here"), 1)
                self.assertNotIn(WAITS, self.said(p))
                shutil.rmtree(self.home / ".perma-install.lock", ignore_errors=True)

    def test_the_personal_script_may_install_and_what_it_leaves_running_holds_no_lock(self):
        script = self.perma / "_personal/claude/install-personal.sh"
        script.parent.mkdir(parents=True)
        script.write_text('#!/bin/bash\n[ -e "$HOME/ran" ] && exit 0\n: > "$HOME/ran"\n'
                          'bash "$PERMA_DIR/runtime/install.sh"\nsleep 50 > /dev/null 2>&1 &\n')
        script.chmod(0o755)
        for _ in range(2):
            p = self.install()
            self.assertEqual(p.wait(60), 0, self.said(p))
            self.assertNotIn(WAITS, self.said(p))
        self.whole()


class WholeFiles(Scratch):
    def merge(self):
        src = self.root / "block.md"
        src.write_text(BLOCK)
        p = self.start("bash", "-c", '. "$0" && _perma_block_merge "$1" "$2"', RUNTIME / "lib/block-merge.sh",
                       self.home / "CLAUDE.md", src, stubs=True)
        self.assertEqual(p.wait(30), 0, self.said(p))
        self.assertEqual([f for f in os.listdir(self.home) if ".tmp" in f], [], "a private copy was left")

    def test_a_second_merge_that_ends_inside_the_first_does_no_harm(self):
        dst = self.home / "CLAUDE.md"
        dst.write_text("my own text\n")
        self.stub("mv", f'if [ -z "$IN" ]; then IN=1 bash -c \'. "$0" && _perma_block_merge "$1" "$2"\' '
                        f'"{RUNTIME}/lib/block-merge.sh" "{dst}" "{self.root}/block.md" || exit 9; fi\n'
                        f'exec {shutil.which("mv")} "$@"\n')
        self.merge()
        self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\n")

    def test_what_another_program_writes_during_a_merge_is_kept(self):
        dst = self.home / "CLAUDE.md"
        dst.write_text(OLD)
        self.stub("awk", f'{shutil.which("awk")} "$@" || exit\n[ -e "{self.root}/late" ] || '
                         f'{{ : > "{self.root}/late"; echo "a late line" >> "{dst}"; }}\n')
        self.merge()
        self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\na late line\n")
        self.assertEqual((self.home / "CLAUDE.md.perma-bak").read_text(), OLD + "a late line\n")

    def test_a_reader_of_a_linked_block_file_keeps_the_whole_old_text(self):
        (self.root / "dot").mkdir()
        real = self.root / "dot/real.md"
        real.write_text(OLD)
        real.chmod(0o640)
        (self.root / "dot/chain.md").symlink_to("real.md")
        (self.home / "CLAUDE.md").symlink_to("../dot/chain.md")
        with open(real) as reader:
            self.merge()
            self.assertEqual(reader.read(), OLD)
        self.assertEqual(real.read_text(), BLOCK + "\nmy own text\n")
        self.assertEqual(os.readlink(self.home / "CLAUDE.md"), "../dot/chain.md")
        self.assertEqual(stat.S_IMODE(real.stat().st_mode), 0o640)
        self.assertEqual(sorted(os.listdir(self.root / "dot")), ["chain.md", "real.md"])

    def wire(self, binding):
        p = self.start("bash", self.perma / "runtime/bindings" / binding / "wire")
        return p.wait(60), self.said(p)

    def test_a_reader_of_a_settings_file_keeps_the_whole_old_text(self):
        for binding, name in SETTINGS.items():
            with self.subTest(binding):
                path, real = self.home / name, self.root / f"{binding}.json"
                path.parent.mkdir(parents=True, exist_ok=True)
                old = json.dumps({"mine": list(range(400))})
                real.write_text(old)
                real.chmod(0o640)
                path.symlink_to(real)
                with open(real) as reader:
                    rc, said = self.wire(binding)
                    self.assertEqual(reader.read(), old)
                self.assertEqual(rc, 0, said)
                self.assertEqual(json.loads(real.read_text())["mine"], list(range(400)))
                self.assertTrue(path.is_symlink())
                self.assertEqual(stat.S_IMODE(real.stat().st_mode), 0o640)
                self.assertEqual([f for f in os.listdir(self.root) if ".tmp." in f], [])

    def test_a_wire_without_the_shared_helper_fails_and_leaves_the_settings_file(self):
        (self.perma / "runtime/lib/safe_write.py").unlink(missing_ok=True)
        for binding, name in SETTINGS.items():
            with self.subTest(binding):
                rc, said = self.wire(binding)
                self.assertEqual(rc, 1, said)
                self.assertRegex(said, r"FAILED — .*/safe_write\.py is missing")
                self.assertFalse((self.home / name).exists())

    @unittest.skipIf(os.geteuid() == 0, "root can write everywhere")
    def test_where_no_rename_can_be_made_the_file_is_written_or_refused_as_before(self):
        code = "import sys; sys.path.insert(0, sys.argv[1]); from safe_write import put; put(sys.argv[2], 'new')"
        folder = self.root / "locked"
        folder.mkdir()
        f = folder / "f.json"
        for file_mode, folder_mode, rc, text in ((0o600, 0o555, 0, "new"), (0o444, 0o755, 1, "old")):
            with self.subTest(oct(folder_mode)):
                f.write_text("old")
                f.chmod(file_mode)
                folder.chmod(folder_mode)
                self.addCleanup(folder.chmod, 0o755)
                p = self.start(sys.executable, "-B", "-c", code, RUNTIME / "lib", f)
                self.assertEqual((p.wait(30), f.read_text()), (rc, text), self.said(p))
                folder.chmod(0o755)
                self.assertEqual(os.listdir(folder), ["f.json"])


if __name__ == "__main__":
    unittest.main()
