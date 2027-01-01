"""W24: two installs at the same moment. The second waits for the first, a killed install blocks nobody, and a
file that an install changes is never seen, or left, half-written.

No test hopes for a race: one install is stopped at a known point, or a stub tool does the second program's work
at a known point. Every process has a 1 MB limit on file size and a time limit, and is killed at the end: without
them the old fault fills the disk. Standard library only; scratch folders."""
import json
import os
import re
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
        self.stub("sleep", "exit 0\n")   # 90 tries, with no second between them
        b = self.install(stubs=True)
        self.assertEqual(b.wait(60), 1, self.said(b))
        last = self.said(b).splitlines()[-1]
        self.assertIn("FAILED", last)
        self.assertIn("re-run install.sh", last)
        self.assertIn("for 90 seconds at most", self.said(b))
        self.assertFalse((self.home / ".claude").exists(), "it wrote something")

    def test_the_wait_goes_by_the_clock_also_when_sleep_is_slow_or_missing(self):
        script = self.perma / "runtime/install.sh"
        text = script.read_text()
        self.assertEqual(text.count("WAIT=90\n"), 1)
        self.stopped_install()
        script.write_text(text.replace("WAIT=90\n", "WAIT=3\n"))
        for name, sleep in (("slow", f'echo >> "{self.root}/slow"; exec {shutil.which("sleep")} 2\n'),
                            ("missing", "exit 127\n")):
            with self.subTest(name):
                self.stub("sleep", sleep)
                begin = time.monotonic()
                b = self.install(stubs=True)
                self.assertEqual(b.wait(60), 1, self.said(b))
                self.assertGreater(time.monotonic() - begin, 1.9)
                self.assertLessEqual((self.root / "slow").read_text().count("\n"), 2)

    def test_an_install_does_not_pass_the_lock_when_the_one_that_started_it_has_ended(self):
        ended = subprocess.Popen(["true"])
        ended.wait()
        a = self.stopped_install()
        b = self.install(PERMA_INSTALL_PARENT=str(ended.pid))
        self.until(lambda: WAITS in self.said(b) or b.poll() is not None, "it neither waited nor ended")
        self.assertIn(WAITS, self.said(b))
        self.go()
        self.assertEqual((a.wait(60), b.wait(60)), (0, 0), self.said(b))

    def test_a_lock_file_that_can_only_be_read_still_keeps_a_second_install_waiting(self):
        (self.home / ".perma-install.lock").touch(0o444)
        a = self.stopped_install()
        b = self.install()
        self.until(lambda: WAITS in self.said(b) or b.poll() is not None, "it neither waited nor ended")
        self.assertIn(WAITS, self.said(b))
        self.go()
        self.assertEqual((a.wait(60), b.wait(60)), (0, 0), self.said(b))

    def test_with_no_lock_to_be_had_one_line_says_so_and_the_install_goes_on(self):
        broken = "exit 69\n"
        lock = self.home / ".perma-install.lock"
        self.stub("sleep", "exit 0\n")
        for name, make in (("a folder at its name", lock.mkdir), ("a named pipe at its name", lambda: os.mkfifo(lock)),
                           ("no perl, and a flock that ends with 1 for an error", lambda: (
                               self.stub("perl", "exit 127\n"), self.stub("flock", "echo no locks here >&2\nexit 1\n"))),
                           ("tools that do not work", lambda: (self.stub("flock", broken), self.stub("perl", broken)))):
            with self.subTest(name):
                make()
                p = self.install(stubs=True)
                self.assertEqual(p.wait(60), 0, self.said(p))
                self.assertEqual(self.said(p).count("install lock: none can be had here"), 1)
                self.assertNotIn(WAITS, self.said(p))
                lock.rmdir() if lock.is_dir() else lock.unlink()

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
    def merge(self, rc=0):
        src = self.root / "block.md"
        src.write_text(BLOCK)
        p = self.start("bash", "-c", '. "$0" && _perma_block_merge "$1" "$2"', RUNTIME / "lib/block-merge.sh",
                       self.home / "CLAUDE.md", src, stubs=True)
        self.assertEqual(p.wait(30), rc, self.said(p))
        self.assertEqual([f for d in (self.home, self.root / "dot") if d.is_dir() for f in os.listdir(d) if ".tmp" in f],
                         [], "a private copy was left")
        return self.said(p)

    def test_a_missing_small_tool_does_not_keep_the_block_out(self):
        dst, real = self.home / "CLAUDE.md", self.root / "dot/real.md"
        real.parent.mkdir()
        for tool in ("cmp", "cksum", "readlink"):
            for link in (False, True):
                with self.subTest(tool, link=link):
                    dst.unlink(missing_ok=True)
                    if link:
                        dst.symlink_to(real)
                    dst.write_text("my own text\n")
                    self.stub(tool, "echo not here >&2\nexit 127\n")
                    self.assertEqual(self.merge(), "")
                    self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\n")
                    self.assertEqual(dst.is_symlink(), link)
            if tool == "readlink":   # and through a link whose file is not there yet
                real.unlink()
                self.merge()
                self.assertEqual((real.read_text(), dst.is_symlink()), (BLOCK + "\n", True))
            (self.bin / tool).unlink()

    @unittest.skipUnless(sys.platform == "darwin", "the lock flag and this form of ACL are macOS's")
    def test_a_locked_file_or_one_with_an_acl_leaves_no_private_copy(self):
        dst, real = self.home / "CLAUDE.md", self.root / "dot/real.md"
        real.parent.mkdir()
        for link in (False, True):
            for how, back, rc in ((["chflags", "uchg"], ["chflags", "nouchg"], 1),
                                  (["chmod", "+a", "everyone deny delete"], ["chmod", "-N"], 0 if link else 1)):
                with self.subTest(how[-1], link=link):
                    f = real if link else dst
                    f.write_text(OLD)
                    if link:
                        dst.symlink_to(real)
                    subprocess.run(how + [str(f)], check=True)
                    self.addCleanup(subprocess.run, back + [str(f)], stderr=subprocess.DEVNULL)
                    said = self.merge(rc)
                    self.assertEqual("WARN" in said, rc == 1, said)
                    self.assertEqual(f.read_text(), OLD if rc else BLOCK + "\nmy own text\n")
                    subprocess.run(back + [str(f)], check=True)
                    dst.unlink()

    def test_a_good_backup_is_not_replaced_by_a_part(self):
        # The 1 MB limit on file size stands in for a full disk.
        dst, bak = self.home / "CLAUDE.md", self.home / "CLAUDE.md.perma-bak"
        dst.write_text(OLD + "x" * (1 << 20))
        bak.write_text("a good backup\n")
        said = self.merge(1)
        self.assertIn("could not be backed up", said)
        self.assertEqual(bak.read_text(), "a good backup\n")
        self.assertEqual(dst.stat().st_size, len(OLD) + (1 << 20))
        bak.chmod(0o640)
        dst.write_text(OLD)
        self.merge()
        self.assertEqual((bak.read_text(), stat.S_IMODE(bak.stat().st_mode)), (OLD, 0o640))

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

    NOT_ROOT = unittest.skipIf(os.geteuid() == 0, "root can write everywhere")

    def paths(self, link=False, text=OLD, mode=0o600):
        """The block file, the file that holds its text and the backup's name; for a link, all three are new."""
        dst, real = self.home / "CLAUDE.md", self.root / "dot/real.md"
        real.parent.mkdir(exist_ok=True)
        if link:
            dst.symlink_to(real)
        dst.write_text(text)
        dst.chmod(mode)
        return dst, real if link else dst, self.home / "CLAUDE.md.perma-bak"

    def tool(self, name, before="", after=""):
        """A stub that runs the real tool, with another program's work before or after it. $last: its last argument."""
        self.stub(name, f'last="${{!#}}"\n{before}\n{shutil.which(name)} "$@"; rc=$?\n{after}\nexit $rc\n')

    def test_a_text_cut_short_for_a_moment_never_reaches_the_good_backup(self):
        for full in (OLD, "my own text\n"):
            with self.subTest(full[:5]):
                dst, _, bak = self.paths(text=full[:-6])
                bak.write_text("a good backup\n")
                once, log, whole = self.root / f"once{len(full)}", self.root / f"log{len(full)}", self.root / "whole"
                whole.write_text(full)
                self.tool("cp", after=f'[ -e "{once}" ] || {{ : > "{once}"; {shutil.which("cat")} "{whole}" > "{dst}"; }}')
                self.tool("mv", after=f'[ "$last" != "{bak}" ] || {shutil.which("cat")} "{bak}" >> "{log}"')
                self.merge()
                self.assertEqual(log.read_text(), full, "a backup was made of a part")
                self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\n")

    def test_a_file_that_appears_during_the_merge_is_kept(self):
        dst = self.home / "CLAUDE.md"
        self.tool("cat", after=f'[ -e "{dst}" ] || echo "my own text" > "{dst}"')
        self.merge()
        self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\n")

    def test_no_private_copy_can_be_read_by_others(self):
        _, _, bak = self.paths(link=True)
        bak.write_text("a good backup\n")
        bak.chmod(0o600)
        log = self.root / "log"
        self.tool("cp", before=f'case "$last" in *.tmp.*) ls -ld "$last" | cut -c1-10 >> "{log}" ;; esac')
        self.merge()
        self.assertEqual(log.read_text().split(), ["-rw-------"] * 4)   # the old text, the backup twice, the new text

    @NOT_ROOT
    def test_a_write_protected_file_behind_a_link_stays(self):
        dst, real, _ = self.paths(link=True, mode=0o444)
        self.assertIn("is a link, and the file it points to could not be written", self.merge(1))
        self.assertEqual((real.read_text(), stat.S_IMODE(real.stat().st_mode), dst.is_symlink()), (OLD, 0o444, True))

    @NOT_ROOT
    def test_a_write_protected_backup_stays_and_the_block_is_refreshed(self):
        dst, _, bak = self.paths()
        bak.write_text("a good backup\n")
        bak.chmod(0o444)
        self.merge()
        self.assertEqual((dst.read_text(), bak.read_text()), (BLOCK + "\nmy own text\n", "a good backup\n"))

    def test_a_first_backup_that_was_cut_short_does_not_stay(self):
        dst, _, bak = self.paths(text=OLD + "x" * (1 << 20))   # over the file limit, which stands in for a full disk
        self.assertIn("could not be backed up", self.merge(1))
        self.assertFalse(bak.exists(), "a part of the text stands under the backup's name")
        self.assertEqual(dst.stat().st_size, len(OLD) + (1 << 20))

    def test_where_a_backup_cannot_be_renamed_it_is_written_in_place(self):
        dst, _, bak = self.paths()
        bak.write_text("a good backup\n")
        self.tool("mv", before=f'[ "$last" != "{bak}" ] || exit 1')
        self.merge()
        self.assertEqual((dst.read_text(), bak.read_text()), (BLOCK + "\nmy own text\n", OLD))

    def test_a_folder_at_the_backups_name_holds_one_copy(self):
        dst, _, bak = self.paths()
        bak.mkdir()
        for _ in range(3):
            self.merge()
        self.assertEqual(os.listdir(bak), ["CLAUDE.md"])
        self.assertEqual((bak / "CLAUDE.md").read_text(), dst.read_text())

    def test_a_folder_in_the_folder_at_the_backups_name_gets_no_copy(self):
        for text in (OLD, "my own text\n"):
            with self.subTest(text[:5]):
                dst, _, bak = self.paths(text=text)
                (bak / "CLAUDE.md").mkdir(parents=True, exist_ok=True)
                for _ in range(2):
                    self.assertIn("could not be backed up", self.merge(1))
                self.assertEqual([p.name for p in bak.rglob("*")], ["CLAUDE.md"])
                self.assertEqual(dst.read_text(), text)

    def test_a_link_to_a_folder_in_the_folder_at_the_backups_name_gets_no_copy(self):
        for text in (OLD, "my own text\n"):
            with self.subTest(text[:5]):
                dst, _, bak = self.paths(text=text)
                other = self.root / "dot/other"
                if not bak.exists():
                    other.mkdir()
                    bak.mkdir()
                    (bak / "CLAUDE.md").symlink_to(other)
                for _ in range(2):
                    said = self.merge(1)
                    self.assertIn("could not be backed up", said)
                    self.assertIn(f"{bak} (a folder there can be in the way)", said)
                self.assertEqual((os.listdir(other), dst.read_text()), ([], text))

    def test_where_cp_cannot_keep_a_mode_the_new_backup_is_private_before_the_text_is_in_it(self):
        _, _, bak = self.paths()
        bak.write_text("a good backup\n")
        bak.chmod(0o600)
        log = self.root / "log"
        self.tool("cp", before=f'case "$1 $last" in "-p {bak}.tmp."*) chmod 644 "$last"; exit 1 ;; '
                               f'*" {bak}.tmp."*) ls -ld "$last" | cut -c1-10 > "{log}" ;; esac')
        self.merge()
        self.assertEqual((log.read_text(), bak.read_text()), ("-rw-------\n", OLD))

    def test_where_cp_cannot_keep_a_mode_each_merge_still_makes_a_whole_and_private_backup(self):
        dst, _, bak = self.paths()
        for name, fails in (("always, at once", '[ "$1" != -p ] || exit 1'),
                            ("late, with a copy of the backup that others can read",
                             f'[ "$1 $2" != "-p {bak}" ] || {{ {shutil.which("cp")} "$2" "$3"; chmod 644 "$3"; exit 1; }}')):
            with self.subTest(name):
                bak.unlink(missing_ok=True)
                self.paths()   # the merge gives a plain file a new file's mode; back to 0600
                self.tool("cp", before=fails)
                for n in range(3):
                    before = OLD + f"line {n}\n"
                    dst.write_text(before)
                    self.merge()
                    self.assertEqual(dst.read_text(), BLOCK + f"\nmy own text\nline {n}\n")
                    self.assertEqual((bak.read_text(), stat.S_IMODE(bak.stat().st_mode)), (before, 0o600))
                dst.write_text(OLD + "x" * (1 << 20))   # over the file limit, which stands in for a full disk
                self.assertIn("could not be backed up", self.merge(1))
                self.assertEqual(bak.read_text(), before)

    def test_a_backup_that_cannot_be_made_stops_a_first_merge(self):
        dst, _, bak = self.paths(text="my own text\n")
        bak.symlink_to(self.root / "gone/backup")
        self.assertIn("could not be backed up", self.merge(1))
        self.assertEqual((dst.read_text(), bak.is_symlink()), ("my own text\n", True))

    def test_a_new_text_that_was_cut_short_is_not_put_in_place(self):
        for tool, full in (("awk", OLD), ("cat", "my own text\n")):
            with self.subTest(tool):
                dst, _, _ = self.paths(text=full)
                self.stub(tool, "echo a part\nexit 2\n")
                self.assertIn("WARN", self.merge(1))
                self.assertEqual(dst.read_text(), full)

    def test_a_folder_or_a_loop_of_links_at_the_name_is_left_alone(self):
        dst = self.home / "CLAUDE.md"
        dst.mkdir()
        self.assertIn("WARN", self.merge(1))
        self.assertEqual(os.listdir(dst), [])
        dst.rmdir()
        dst.symlink_to("CLAUDE.md")
        self.assertIn("WARN", self.merge(1))
        self.assertEqual(os.readlink(dst), "CLAUDE.md")

    def test_where_the_mode_cannot_be_copied_the_file_behind_a_link_keeps_it(self):
        _, real, _ = self.paths(link=True, mode=0o640)
        self.tool("cp", before='case "$1 $2" in "-p "*.tmp.*) exit 1 ;; esac')
        self.merge()
        self.assertEqual((real.read_text(), stat.S_IMODE(real.stat().st_mode)), (BLOCK + "\nmy own text\n", 0o640))

    # W25: checks that no test saw. Each of these looks at what the owner has afterwards.

    def test_a_link_to_a_name_with_a_line_break_at_its_end_does_not_touch_the_file_without_it(self):
        dst, _, _ = self.paths()
        dst.unlink()
        other, linked = self.root / "dot/real.md", self.root / "dot/real.md\n"   # $(...) takes the line break off
        other.write_text("another file\n")
        linked.write_text(OLD)
        dst.symlink_to(linked)
        self.merge()
        self.assertEqual((other.read_text(), linked.read_text()), ("another file\n", BLOCK + "\nmy own text\n"))

    def test_a_file_that_another_program_never_leaves_alone_is_left_to_it_after_ten_tries(self):
        dst, _, _ = self.paths()
        self.tool("cp", after=f'case "$last" in *.tmp.*) echo "a late line" >> "{dst}" ;; esac')
        self.assertIn("was changed by another program each time", self.merge(1))
        self.assertEqual(dst.read_text(), OLD + "a late line\n" * 10)

    def test_a_backup_that_is_a_link_stays_one(self):
        _, _, bak = self.paths()
        kept = self.root / "dot/backup.md"
        kept.write_text("a good backup\n")
        bak.symlink_to(kept)
        self.merge()
        self.assertEqual((bak.is_symlink(), kept.read_text()), (True, OLD))

    @NOT_ROOT
    def test_behind_a_link_into_a_folder_that_cannot_be_written_the_block_and_a_late_line_arrive(self):
        dst, real, _ = self.paths(link=True)
        self.tool("awk", after=f'[ -e "{self.root}/late" ] || {{ : > "{self.root}/late"; echo "a late line" >> "{dst}"; }}')
        real.parent.chmod(0o555)
        self.addCleanup(real.parent.chmod, 0o755)
        self.merge()
        self.assertEqual((real.read_text(), dst.is_symlink()), (BLOCK + "\nmy own text\na late line\n", True))

    def test_where_cp_cannot_keep_the_files_mode_what_another_program_writes_is_still_kept(self):
        dst, _, _ = self.paths()
        self.tool("cp", before=f'[ "$1 $2" != "-p {dst}" ] || exit 1')
        self.tool("awk", after=f'[ -e "{self.root}/late" ] || {{ : > "{self.root}/late"; echo "a late line" >> "{dst}"; }}')
        self.merge()
        self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\na late line\n")

    def test_a_link_to_a_folder_stays_and_the_folder_gets_nothing(self):
        dst, folder = self.home / "CLAUDE.md", self.root / "dot/folder"
        folder.mkdir(parents=True)
        dst.symlink_to(folder)
        self.assertIn("is a link, and the file it points to could not be written", self.merge(1))
        self.assertEqual((dst.is_symlink(), os.listdir(folder)), (True, []))

    def test_a_private_name_that_is_taken_is_passed_over_and_its_file_kept(self):
        dst, _, _ = self.paths()
        block = self.root / "block.md"
        block.write_text(BLOCK)
        p = self.start("bash", "-c", 'for n in "" .1; do echo taken > "$1.tmp.$$$n"; done; . "$0" && _perma_block_merge "$1" "$2"',
                       RUNTIME / "lib/block-merge.sh", dst, block)
        self.assertEqual(p.wait(30), 0, self.said(p))
        self.assertEqual(dst.read_text(), BLOCK + "\nmy own text\n")
        taken = [f"CLAUDE.md.tmp.{p.pid}", f"CLAUDE.md.tmp.{p.pid}.1"]
        self.assertEqual(sorted(os.listdir(self.home)), sorted(["CLAUDE.md", "CLAUDE.md.perma-bak"] + taken))
        self.assertEqual([(self.home / name).read_text() for name in taken], ["taken\n"] * 2)

    def test_the_settings_helper_passes_over_a_private_name_that_is_taken(self):
        f = self.root / "set/f.json"
        f.parent.mkdir()
        f.write_text("old")
        taken = "for n in (0, 1): open(f'{sys.argv[2]}.tmp.{os.getpid()}.{n}', 'w').write('taken')"
        with open(f) as reader:   # a reader has the whole old text only when the new one came by a rename
            self.assertEqual(self.put(f, "'new'", taken), (0, ""))
            self.assertEqual((reader.read(), f.read_text()), ("old", "new"))
        self.assertEqual(sorted(p.read_text() for p in f.parent.iterdir()), ["new", "taken", "taken"])

    def test_a_settings_file_whose_owner_cannot_be_kept_is_written_in_place(self):
        f = self.root / "set/f.json"
        f.parent.mkdir()
        f.write_text("old")
        file = f.stat().st_ino   # the same file afterwards, so its owner is the same
        no = "def no(*a): raise PermissionError('refused')\nos.chown = no"
        self.assertEqual(self.put(f, "'new'", no), (0, ""))
        self.assertEqual((f.read_text(), f.stat().st_ino, os.listdir(f.parent)), ("new", file, ["f.json"]))

    def put(self, path, text, setup=""):
        code = f"import os, sys\nsys.path.insert(0, sys.argv[1])\nimport safe_write\nos.umask(0o022)\n{setup}\n" \
               f"safe_write.put(sys.argv[2], {text})\n"
        p = self.start(sys.executable, "-B", "-c", code, RUNTIME / "lib", path)
        return p.wait(30), self.said(p)

    def test_the_settings_helper_keeps_the_text_private_and_the_file_whole(self):
        folder = self.root / "set"
        folder.mkdir()
        f = folder / "f.json"
        f.write_text("old")
        f.chmod(0o600)
        look = ("def look(tmp, *ids): print('mode', oct(os.stat(tmp).st_mode & 0o777))\nos.chown = look")
        self.assertEqual(self.put(f, "'new'", look), (0, "mode 0o600\n"))
        self.assertEqual(f.read_text(), "new")
        rc, said = self.put(f, "'x' * (1 << 21)")   # over the file limit: a full disk
        self.assertEqual((rc, f.read_text()), (1, "new"), said)
        no = "def no(*names): raise OSError('refused')\nos.replace = no"
        self.assertEqual(self.put(f, "'newer'", no), (0, ""))
        self.assertEqual((f.read_text(), os.listdir(folder)), ("newer", ["f.json"]))
        loop = self.root / "loop.json"
        loop.symlink_to("loop.json")
        self.assertEqual(self.put(loop, "'new'")[0], 1)
        self.assertTrue(loop.is_symlink())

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

    def test_an_install_without_the_merge_library_says_so_once_and_still_does_every_other_step(self):
        """W27: it was skipped with the shell's own message, and the install ended with exit 0."""
        name = "runtime/lib/block-merge.sh"
        self.perma = self.perma.rename(self.root / "my permanence")
        lib, mine = self.perma / name, self.home / ".claude/CLAUDE.md"
        for tool in (".local/bin/devin", ".gemini/antigravity-cli"):      # so that each of the three wires runs
            (self.home / tool).parent.mkdir(parents=True)
            (self.home / tool).touch(0o755)
        mine.parent.mkdir()
        mine.write_text("my own text\n")
        whole = lib.read_text()
        git = ["git", "-C", str(self.perma), "-c", "user.email=ci@example.com", "-c", "user.name=CI"]

        def install_without_it():
            for made in (*SETTINGS.values(), ".config/devin/skills", ".gemini/config/skills"):
                shutil.rmtree(self.home / made) if (self.home / made).is_dir() else (self.home / made).unlink(missing_ok=True)
            p = self.install()
            rc, said = p.wait(60), self.said(p)
            failed = [line for line in said.splitlines() if "FAILED" in line]
            self.assertEqual((rc, len(failed)), (1, 2), said)             # this line, and the summary at the end
            self.assertIn(f"FAILED — {lib} is missing", failed[0])
            for block in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
                self.assertIn(block, failed[0])
            self.assertTrue(said.splitlines()[-1].startswith("done, WITH FAILURES"), said)
            self.assertNotRegex(said, r"/install\.sh: line \d+:")          # no message of the shell's from here
            self.assertNotIn("block refreshed", said)
            self.assertEqual(mine.read_text(), "my own text\n")
            self.assertFalse((self.home / ".config/agents/AGENTS.md").exists())
            for made in (*SETTINGS.values(), ".config/devin/skills", ".gemini/config/skills"):
                self.assertTrue((self.home / made).exists(), f"a later step did not run: {made}\n{said}")
            return failed[0]

        lib.unlink()
        self.assertIn("copy it from a new clone", install_without_it())   # no history here, so no command to name
        lib.write_text(whole)
        subprocess.run(["git", "init", "-q", str(self.perma)], check=True)
        # Signed commits, and an owner whose git shows signatures in a log: those lines are no commit's name.
        self.stub("gpg-stub", 'echo "[GNUPG:] SIG_CREATED D 1 8 00 0 0" >&2\ncase "$*" in *--verify*) echo "gpg: shown" >&2; '
                              'echo "[GNUPG:] GOODSIG 0 CI" ;; *) cat > /dev/null; echo "-----BEGIN PGP SIGNATURE-----"; '
                              'echo; echo "-----END PGP SIGNATURE-----" ;; esac\n')
        lib.write_text("# the library as it was added\n")
        subprocess.run(git + ["add", "-f", "runtime"], check=True)
        for key, value in (("gpg.program", str(self.bin / "gpg-stub")), ("commit.gpgsign", "true"), ("log.showSignature", "true")):
            subprocess.run(git + ["config", key, value], check=True)
        subprocess.run(git + ["commit", "-qm", "first"], check=True)
        lib.write_text(whole)
        subprocess.run(git + ["commit", "-qam", "changed"], check=True)
        for committed in (False, True):
            with self.subTest(committed=committed):
                lib.unlink()
                if committed:
                    subprocess.run(git + ["commit", "-qam", "gone"], check=True)
                command = re.search(r"Get the file back \((git .*)\), then", install_without_it())[1]
                self.assertEqual(" HEAD " in command, not committed, command)
                subprocess.run(["bash", "-c", command], check=True)
                self.assertEqual(lib.read_text(), whole)
        p = self.install()
        self.assertEqual(p.wait(60), 0, self.said(p))
        self.assertTrue(mine.read_text().startswith("<!-- perma:begin"))

    def test_the_summary_names_a_target_that_is_neither_a_file_nor_a_folder(self):
        target = self.home / ".claude/CLAUDE.md"
        other = self.home / ".config/agents/AGENTS.md"
        for path in (other, target):                           # one met by install.sh, one by a wire
            path.parent.mkdir(parents=True)
            os.mkfifo(path)
        p = self.install()
        self.assertEqual(p.wait(60), 0, self.said(p))
        summary = next((line for line in self.said(p).splitlines() if "NEEDS ATTENTION" in line), "")
        self.assertIn("NEEDS ATTENTION: 2 standing-instruction file(s)", summary)
        self.assertIn("neither a file nor a folder", summary)
        self.assertTrue(target.is_fifo())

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
