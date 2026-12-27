"""/perma-register commits only what it wrote. Its step 6 said to commit
with no paths, and a commit with no paths takes everything already staged: another session's work in
~/permanence, went into the register commit. Found by the review of PR #63 (the same gap /perma-shutdown
and /perma-unregister had). Now step 6 names the same paths it stages. This runs step 6's commands
exactly as the command file writes them, in a scratch repo. (/perma-register-group was tested here too,
until it was removed in 1.17.18.) Standard library only."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

COMMANDS = Path(__file__).resolve().parents[2] / "runtime" / "commands"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def step6(name):
    text = re.search(r"^6\. .*?(?=^7\. |^## )", (COMMANDS / name).read_text(), re.S | re.M).group(0)
    return re.findall(r"`(git -C [^`]*)`", text)


def verbs(cmds):
    """The git verb of each command: the word after `git -C <repo>` (a placeholder may hold a space)."""
    return [re.match(r"git -C (?:<[^>]+>|\S+) (\w+)", c).group(1) for c in cmds]


def scratch_repo(path, files):
    for f in files:
        (path / f).parent.mkdir(parents=True, exist_ok=True)
        (path / f).write_text("x\n")
    git(path.parent, "init", "-q", str(path))
    git(path, "config", "user.name", "t")
    git(path, "config", "user.email", "t@t")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "init")


def committed(repo):
    return sorted(git(repo, "show", "--name-only", "--format=", "HEAD").split())


def staged(repo):
    return git(repo, "diff", "--cached", "--name-only").split()


class RegisterCommit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.perma = self.base / "permanence"
        scratch_repo(self.perma, ["home/garden/PROJECT.md", "_meta/REGISTRY.md"])
        # Another session's work, already staged.
        (self.perma / "home/garden/PROJECT.md").write_text("staged by another session\n")
        git(self.perma, "add", "home/garden/PROJECT.md")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmd(self, cmd, **values):
        for k, v in {"~/permanence": str(self.perma), **values}.items():
            cmd = cmd.replace(k, v)
        subprocess.run(cmd, shell=True, check=True, capture_output=True)

    def test_register_commits_the_new_stream_and_the_registry_and_nothing_else(self):
        cmds = step6("perma-register.md")
        self.assertEqual(verbs(cmds), ["add", "commit"], cmds)
        for f in ("PROJECT.md", "LOG.md"):                    # steps 4 and 5
            (self.perma / "home/kitchen").mkdir(parents=True, exist_ok=True)
            (self.perma / "home/kitchen" / f).write_text("new\n")
        (self.perma / "_meta/REGISTRY.md").write_text("x\n| /a/kitchen | home/kitchen | note |\n")
        for c in cmds:
            self.run_cmd(c, **{"<stream>": "home/kitchen", "<project>": "/a/kitchen"})
        self.assertEqual(committed(self.perma),
                         ["_meta/REGISTRY.md", "home/kitchen/LOG.md", "home/kitchen/PROJECT.md"])
        self.assertEqual(staged(self.perma), ["home/garden/PROJECT.md"])


if __name__ == "__main__":
    unittest.main()
