"""Review S-1: /perma-unregister said "its history stays in git" and then deleted a stream git does not hold.
For a stream that is a link, or that is a git repository of its own, git holds only a pointer; step 2's check
printed nothing, and step 4 deleted the notes for good. Step 2 must stop on both, and step 4 must not follow a link.
The first review of that fix (F1): a list of bad shapes let others through, so step 2 now asks Permanence's git for
every file by name, and passes only when git holds each one. The re-check (F7, F8, F9): a file git ignores is not held.
These run the commands exactly as steps 2 and 4 of the command file write them, in a scratch repo.
Standard library only."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

CMD = Path(__file__).resolve().parents[2] / "runtime" / "commands" / "perma-unregister.md"
STREAM = "home/kitchen"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def step(n):
    """The commands in step n of the command file that name the stream in ~/permanence, in order."""
    text = re.search(rf"^{n}\. .*?(?=^{n + 1}\. )", CMD.read_text(), re.S | re.M).group(0)
    return [c for c in re.findall(r"`([^`]+)`", text) if "~/permanence" in c and "<stream>" in c and " " in c]


class UnregisterLinkedOrNested(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.top = Path(self.tmp.name).resolve()

    def scratch(self, name):
        """A scratch Permanence with a registry and one other stream, not committed yet."""
        repo = self.top / name / "permanence"
        for f in ("work/garden/PROJECT.md", "_meta/REGISTRY.md"):
            (repo / f).parent.mkdir(parents=True, exist_ok=True)
            (repo / f).write_text("x\n")
        git(self.top, "init", "-q", str(repo))
        return repo

    def outside(self, name, *folders):
        """A folder of notes outside Permanence."""
        notes = self.top.joinpath(name, "outside", *folders)
        notes.mkdir(parents=True)
        (notes / "LOG.md").write_text("notes git does not hold\n")
        return notes

    def commit(self, repo):
        git(repo, "add", "-A")
        git(repo, "-c", "user.name=CI", "-c", "user.email=ci@example.com", "commit", "-q", "-m", "init")

    def run_cmd(self, repo, cmd, stream=STREAM, shell="sh"):
        cmd = cmd.replace("~/permanence", str(repo)).replace("<stream>", stream)
        self.assertNotRegex(cmd, r"~|<stream>")  # never run a command that still names a real folder
        p = subprocess.run([shell, "-c", cmd], cwd=self.top, capture_output=True, text=True)
        return p.stdout + p.stderr

    def checks(self, repo):
        """What step 2 shows the assistant: everything its commands print."""
        return "".join(self.run_cmd(repo, c) for c in step(2))

    def test_step_2_stops_on_a_stream_that_is_a_link(self):
        with self.subTest("the stream folder is the link"):
            repo = self.scratch("link")
            (repo / STREAM).parent.mkdir()
            (repo / STREAM).symlink_to(self.outside("link"))
            self.commit(repo)
            self.assertIn("symbolic link", self.checks(repo))
        with self.subTest("a folder above the stream is the link"):
            repo = self.scratch("above")
            self.outside("above", "kitchen")
            (repo / "home").symlink_to(self.top / "above" / "outside")
            self.commit(repo)
            self.assertIn("symbolic link", self.checks(repo))

    def test_step_2_stops_on_a_stream_that_holds_a_git_repository(self):
        with self.subTest(".git is a folder"):
            repo = self.scratch("folder")
            git(self.top, "init", "-q", str(repo / STREAM))
            (repo / STREAM / "LOG.md").write_text("notes\n")
            self.commit(repo / STREAM)
            self.commit(repo)
            self.assertIn(f"{STREAM}/.git", self.checks(repo))
        with self.subTest(".git is a file"):
            repo = self.scratch("file")
            main = self.outside("file")
            git(self.top, "init", "-q", str(main))
            self.commit(main)
            git(main, "worktree", "add", "-q", str(repo / STREAM))
            self.assertTrue((repo / STREAM / ".git").is_file())
            self.commit(repo)
            self.assertIn(f"{STREAM}/.git", self.checks(repo))
        with self.subTest("a gitignored repository deeper in the stream"):
            repo = self.scratch("deeper")
            (repo / ".gitignore").write_text(f"{STREAM}/code/\n")
            git(self.top, "init", "-q", str(repo / STREAM / "code"))
            (repo / STREAM / "PROJECT.md").write_text("x\n")
            self.commit(repo)
            self.assertIn(f"{STREAM}/code/.git", self.checks(repo))

    def test_step_2_prints_nothing_for_an_ordinary_stream(self):
        # Three checks: uncommitted work, a link, a repository. A step 2 with fewer would be silent here too.
        self.assertEqual(len(step(2)), 3, step(2))
        repo = self.scratch("ordinary")
        (repo / STREAM).mkdir(parents=True)
        (repo / STREAM / "PROJECT.md").write_text("x\n")
        self.commit(repo)
        self.assertEqual(self.checks(repo), "")
        with self.subTest("Permanence itself is reached through a link"):
            link = self.top / "ordinary" / "linked-permanence"
            link.symlink_to(repo)
            self.assertEqual(self.checks(link), "")

    def test_step_4_leaves_the_folder_a_link_points_to(self):
        repo = self.scratch("delete")
        notes = self.outside("delete")
        (repo / STREAM).parent.mkdir()
        (repo / STREAM).symlink_to(notes)
        self.commit(repo)
        (delete,) = step(4)
        self.run_cmd(repo, delete)
        self.assertTrue((notes / "LOG.md").is_file(), f"{delete} deleted the folder the link points to")
        self.assertFalse((repo / STREAM).is_symlink(), f"{delete} left the link in place")

    # The first review's fix round: one positive check, and its way out.

    def ordinary(self, name, *files):
        """A committed Permanence whose stream is an ordinary folder holding these files."""
        repo = self.scratch(name)
        (repo / ".gitignore").write_text(".DS_Store\nCONTENTS.md\nprivate.md\ncode/\n")
        for f in ("PROJECT.md", *files):
            (repo / STREAM / f).parent.mkdir(parents=True, exist_ok=True)
            (repo / STREAM / f).write_text("x\n")
        self.commit(repo)
        return repo

    def nested(self, name, folder=STREAM):
        """A Permanence that holds this folder, a repository of its own, as a pointer."""
        repo = self.scratch(name)
        git(self.top, "init", "-q", str(repo / folder))
        (repo / folder / "LOG.md").write_text("notes\n")
        self.commit(repo / folder)
        self.commit(repo)
        return repo

    def test_step_2_stops_on_a_pointer_whose_repository_is_gone(self):
        with self.subTest("its .git was removed by hand"):
            repo = self.nested("removed")
            shutil.rmtree(repo / STREAM / ".git")
            self.assertIn(f"{STREAM}/LOG.md", self.checks(repo))
        with self.subTest("Permanence was cloned to a second machine"):
            repo = self.top / "cloned" / "second"
            git(self.top, "clone", "-q", str(self.nested("cloned")), str(repo))
            (repo / STREAM / "LOG.md").write_text("written on the second machine\n")
            self.assertIn(f"{STREAM}/LOG.md", self.checks(repo))
        with self.subTest("the pointer is deeper in the stream"):
            repo = self.nested("deeper-pointer", f"{STREAM}/sub")
            shutil.rmtree(repo / STREAM / "sub/.git")
            self.assertIn(f"{STREAM}/sub/LOG.md", self.checks(repo))

    def test_step_2_stops_on_a_stream_another_repository_holds(self):
        with self.subTest("the folder above the stream is a repository"):
            repo = self.nested("above-repo", "home")
            (repo / STREAM).mkdir()
            (repo / STREAM / "LOG.md").write_text("notes\n")
            self.assertIn(f"{STREAM}/LOG.md", self.checks(repo))
        with self.subTest("a gitignored repository four folders down"):
            repo = self.ordinary("far-down")
            git(self.top, "init", "-q", str(repo / STREAM / "a/b/c/code"))
            self.assertIn(f"{STREAM}/a/b/c/code/.git", self.checks(repo))
        for kind in ("folder", "file", "file that points nowhere"):
            with self.subTest("the folder above is gitignored, and a repository: its .git is a " + kind):
                name = "ignored-" + kind.replace(" ", "-")
                repo = self.scratch(name)
                (repo / ".gitignore").write_text("home/\n")
                if kind == "folder":
                    git(self.top, "init", "-q", str(repo / "home"))
                else:
                    main = self.outside(name)
                    git(self.top, "init", "-q", str(main))
                    self.commit(main)
                    git(main, "worktree", "add", "-q", str(repo / "home"))
                    if kind != "file":
                        main.rename(main.parent / "moved")
                (repo / STREAM).mkdir()
                (repo / STREAM / "LOG.md").write_text("notes\n")
                self.commit(repo)
                self.assertIn(f"{STREAM}/LOG.md", self.checks(repo))
        with self.subTest("a .git folder with nothing in it"):
            repo = self.ordinary("empty-git")
            (repo / STREAM / ".git").mkdir()
            self.assertIn(f"{STREAM}/.git", self.checks(repo))

    def test_step_2_names_each_file_git_does_not_hold(self):
        status, _, proof = (step(2) + ["", "", ""])[:3]
        with self.subTest("a new file: the status check sees it by itself"):
            repo = self.ordinary("new")
            (repo / STREAM / "new.md").write_text("never committed\n")
            self.assertIn(f"?? {STREAM}/new.md", self.run_cmd(repo, status))
        with self.subTest("a new file: the proof names it by itself"):
            self.assertIn(f"{STREAM}/new.md", self.run_cmd(repo, proof))
        with self.subTest("notes behind a link: the proof names them by itself"):
            repo = self.scratch("behind")
            (repo / STREAM).parent.mkdir()
            (repo / STREAM).symlink_to(self.outside("behind"))
            self.commit(repo)
            self.assertIn(f"{STREAM}/LOG.md", self.run_cmd(repo, proof))
        for flag, mark in (("--skip-worktree", "S"), ("--assume-unchanged", "h")):
            with self.subTest("a file git was told not to look at: " + flag):
                repo = self.ordinary("unwatched" + mark)
                git(repo, "update-index", flag, f"{STREAM}/PROJECT.md")
                self.assertIn(f"{mark} {STREAM}/PROJECT.md", self.checks(repo))
        # The assistant's shell may be any of these, and they read a redirection differently.
        for shell in filter(shutil.which, ("sh", "bash", "zsh")):
            with self.subTest("held files, and a .DS_Store beside them, in " + shell):
                repo = self.ordinary(f"held-{shell}", "a b.md", "st*r.md", "caf\u00e9.md", "cafe\u0301 2.md", ".DS_Store", "sub/.DS_Store")
                self.assertEqual("".join(self.run_cmd(repo, c, shell=shell) for c in step(2)), "")

    def test_step_2_gives_a_true_reason_for_an_odd_name(self):
        repo = self.ordinary("odd")
        (repo / "home/my kitchen").mkdir()
        (repo / "home/my kitchen/PROJECT.md").write_text("x\n")
        self.commit(repo)
        for name, cause in (("home/my kitchen", "has a space"), (f"{STREAM}/", "ends in /"), ("home/gone", "no folder has exactly this name"),
                            ("Home/Kitchen", "Home/Kitchen")):
            with self.subTest(name):
                said = "".join(self.run_cmd(repo, c, stream=name) for c in step(2))
                self.assertIn(cause, said)
                self.assertNotIn("is a symbolic link", said)

    def test_step_4_deletes_a_stream_and_nothing_through_a_linked_folder(self):
        (delete,) = step(4)
        with self.subTest("an ordinary stream goes, its gitignored files too"):
            repo = self.ordinary("goes", ".DS_Store", "sub/CONTENTS.md")
            self.assertEqual(self.run_cmd(repo, delete), "")
            self.assertFalse((repo / STREAM).exists())
            self.assertTrue((repo / "work/garden/PROJECT.md").is_file())
        with self.subTest("a stream at the top of Permanence goes"):
            self.assertEqual(self.run_cmd(repo, delete, stream="work"), "")
            self.assertFalse((repo / "work").exists())
        with self.subTest("a folder above the stream is a link: nothing goes"):
            repo = self.scratch("through")
            notes = self.outside("through", "kitchen")
            (repo / "home").symlink_to(notes.parent)
            self.assertIn("not deleted", self.run_cmd(repo, delete))
            self.assertTrue((notes / "LOG.md").is_file())
        with self.subTest("a name with a space: the stream named as its first word stays"):
            repo = self.ordinary("first-word")
            self.assertIn("not deleted", self.run_cmd(repo, delete, stream=f"{STREAM} two"))
            self.assertTrue((repo / STREAM / "PROJECT.md").is_file())

    def test_the_way_out_after_a_stop_unregisters_the_stream(self):
        text = re.search(r"^## When step 2 stops.*?(?=^## )", CMD.read_text(), re.S | re.M)
        self.assertIsNotNone(text, "the command file does not say what to do after a stop")
        held, both, registry = re.findall(r"`(git -C ~/permanence [^`]*)`", text.group(0))

        def way_out(repo):
            (repo / "_meta/REGISTRY.md").write_text("the row is gone\n")
            self.run_cmd(repo, both if self.run_cmd(repo, held) else registry)
            self.assertEqual(git(repo, "status", "--short"), "")
            self.assertIn("_meta/REGISTRY.md", git(repo, "show", "--name-only", "--format=%s", "HEAD"))
            self.assertIn(f"unregister {STREAM}", git(repo, "log", "-1", "--format=%s"))
            self.assertEqual(self.run_cmd(repo, held), "")

        with self.subTest("the owner removed the link"):
            repo = self.scratch("out-link")
            notes = self.outside("out-link")
            (repo / STREAM).parent.mkdir()
            (repo / STREAM).symlink_to(notes)
            self.commit(repo)
            (repo / STREAM).unlink()
            way_out(repo)
            self.assertTrue((notes / "LOG.md").is_file())
        with self.subTest("the owner moved the repository out"):
            repo = self.nested("out-nested")
            (repo / STREAM).rename(self.top / "out-nested" / "moved")
            way_out(repo)
        with self.subTest("the owner moved it out and committed that"):
            repo = self.nested("out-committed")
            (repo / STREAM).rename(self.top / "out-committed" / "moved")
            self.commit(repo)
            way_out(repo)
        with self.subTest("a folder above the stream is the link"):
            repo = self.scratch("out-above")
            notes = self.outside("out-above", "kitchen")
            (repo / "home").symlink_to(notes.parent)
            self.commit(repo)
            way_out(repo)
            self.assertTrue((notes / "LOG.md").is_file())

    # The re-check's fix round: a file git ignores is a file git does not hold.

    def test_step_2_stops_on_a_stream_under_a_pointer_whose_repository_is_gone(self):
        for how in ("removed", "cloned"):
            for rule in ("", "home/\n", "*.md\n"):
                with self.subTest(f"the .git above was lost: {how}; ignore rule: {rule.strip() or 'none'}"):
                    name = f"under-{how}-{len(rule)}"
                    repo = self.nested(name, "home")
                    if how == "removed":
                        shutil.rmtree(repo / "home/.git")
                    else:
                        git(self.top, "clone", "-q", str(repo), str(self.top / name / "second"))
                        repo = self.top / name / "second"
                    (repo / STREAM).mkdir(parents=True)
                    (repo / STREAM / "LOG.md").write_text("the only copy\n")
                    (repo / ".gitignore").write_text(rule)
                    self.commit(repo)
                    self.assertIn(f"{STREAM}/LOG.md", self.checks(repo))

        with self.subTest("the only file there is a CONTENTS.md"):
            repo = self.nested("under-contents", "home")
            shutil.rmtree(repo / "home/.git")
            (repo / STREAM).mkdir()
            (repo / STREAM / "CONTENTS.md").write_text("written by hand\n")
            self.assertIn(f"{STREAM}/CONTENTS.md", self.checks(repo))

    def test_step_2_stops_on_every_file_git_ignores(self):
        with self.subTest("a note, by a rule of Permanence"):
            self.assertIn(f"{STREAM}/private.md", self.checks(self.ordinary("rule", "private.md")))
        with self.subTest("a CONTENTS.md, whoever made it"):
            self.assertIn(f"{STREAM}/CONTENTS.md", self.checks(self.ordinary("contents", "CONTENTS.md")))
        with self.subTest("a note, by the owner's personal ignore file"):
            repo = self.ordinary("personal")
            (self.top / "personal" / "ignore").write_text("*.log\n")
            git(repo, "config", "core.excludesFile", str(self.top / "personal" / "ignore"))
            (repo / STREAM / "calls.log").write_text("notes\n")
            self.assertIn(f"{STREAM}/calls.log", self.checks(repo))
        with self.subTest("the whole stream"):
            repo = self.scratch("whole")
            (repo / ".gitignore").write_text("home/\n")
            (repo / STREAM).mkdir(parents=True)
            (repo / STREAM / "LOG.md").write_text("notes\n")
            self.commit(repo)
            self.assertIn(f"{STREAM}/LOG.md", self.checks(repo))
        with self.subTest("a note in a folder named .DS_Store"):
            self.assertIn(f"{STREAM}/.DS_Store/note.md", self.checks(self.ordinary("ds-folder", ".DS_Store/note.md")))
        with self.subTest("a note named s*r.md, beside a held star.md that its name would match as a pattern"):
            repo = self.ordinary("star", "star.md")
            (repo / ".git/info").mkdir(exist_ok=True)
            (repo / ".git/info/exclude").write_text("s\\*r.md\n")
            (repo / STREAM / "s*r.md").write_text("notes\n")
            self.assertIn(f"{STREAM}/s*r.md", self.checks(repo))
        with self.subTest("a link inside the stream"):
            repo = self.ordinary("inner-link")
            (repo / STREAM / "private.md").symlink_to(self.outside("inner-link"))
            self.assertIn(f"{STREAM}/private.md", self.checks(repo))
        for folder in ("code/notes.git", "code/.history"):
            with self.subTest("a repository whose folder is not called .git: " + folder):
                repo = self.ordinary("bare-" + folder[-4:])
                git(self.top, "init", "-q", "--bare", str(repo / STREAM / folder))
                self.assertIn(f"{STREAM}/{folder}/", self.checks(repo))

    def test_the_advice_after_a_stop_lets_the_command_go_on(self):
        text = re.search(r"^## When step 2 stops.*?(?=^## )", CMD.read_text(), re.S | re.M).group(0)

        def advice(repo, start, file):
            """Run the one command of the section that starts like this, on this file, in Permanence's folder."""
            (cmd,) = [c for c in re.findall(r"`([^`]+)`", text) if c.startswith(start)] or [""]
            self.assertIn("<file>", cmd, f"no advice that starts {start!r}")
            p = subprocess.run(["sh", "-c", cmd.replace("<file>", file)], cwd=repo, capture_output=True, text=True)
            return p.stdout

        with self.subTest("a gitignored cache file, deleted by name"):
            repo = self.ordinary("cache", "code/cache.bin")
            cache = f"{STREAM}/code/cache.bin"
            self.assertIn(cache, self.checks(repo))
            self.assertIn(".gitignore", advice(repo, "git check-ignore", cache))
            (repo / cache).unlink()
            self.assertEqual(self.checks(repo), "")
        for mark, flags in (("S", ["skip-worktree"]), ("h", ["assume-unchanged"]), ("s", ["skip-worktree", "assume-unchanged"])):
            with self.subTest("the mark " + mark):
                repo = self.ordinary("mark-" + "-".join(flags))
                for flag in flags:
                    git(repo, "update-index", "--" + flag, f"{STREAM}/PROJECT.md")
                self.assertIn(f"{mark} {STREAM}/PROJECT.md", self.checks(repo))
                for flag in flags:
                    advice(repo, f"git update-index --no-{flag}", f"{STREAM}/PROJECT.md")
                self.assertEqual(self.checks(repo), "")


if __name__ == "__main__":
    unittest.main()
