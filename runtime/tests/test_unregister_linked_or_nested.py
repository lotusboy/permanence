"""Review S-1: /perma-unregister said "its history stays in git" and then deleted a stream git does not hold.
For a stream that is a link, or that is a git repository of its own, git holds only a pointer; step 2's check
printed nothing, and step 4 deleted the notes for good. Step 2 must stop on both, and step 4 must not follow a link.
These run the commands exactly as steps 2 and 4 of the command file write them, in a scratch repo.
Standard library only."""
import re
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

    def run_cmd(self, repo, cmd):
        cmd = cmd.replace("~/permanence", str(repo)).replace("<stream>", STREAM)
        self.assertNotRegex(cmd, r"~|<stream>")  # never run a command that still names a real folder
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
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


if __name__ == "__main__":
    unittest.main()
