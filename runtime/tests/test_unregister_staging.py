"""Review S-19: /perma-unregister commits only the removed stream and the registry. It used a bare
`git add -A`, which also committed every other stream's uncommitted edits under "unregister <stream>",
so reverting that commit undid those edits too. The PR #61 review added: a commit with no paths takes
everything already staged, and step 2 must also stop on an uncommitted registry edit.
These run the commands exactly as steps 2 and 6 of the command file write them, in a scratch repo.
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
    """The `git -C ~/permanence ...` commands in step n of the command file, in order."""
    text = re.search(rf"^{n}\. .*?(?=^{n + 1}\. )", CMD.read_text(), re.S | re.M).group(0)
    return re.findall(r"`(git -C ~/permanence [^`]*)`", text)


class UnregisterCommit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "permanence"
        for f in (f"{STREAM}/PROJECT.md", "home/garden/PROJECT.md", "home/garden/LOG.md", "_meta/REGISTRY.md"):
            (self.repo / f).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / f).write_text("x\n")
        git(self.repo.parent, "init", "-q", str(self.repo))
        git(self.repo, "config", "user.name", "t")
        git(self.repo, "config", "user.email", "t@t")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "init")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmd(self, cmd):
        cmd = cmd.replace("~/permanence", str(self.repo)).replace("<stream>", STREAM)
        return subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True).stdout

    def test_step_6_commits_the_stream_and_the_registry_and_nothing_else(self):
        # Another stream holds one edit already staged and one not staged.
        (self.repo / "home/garden/PROJECT.md").write_text("staged before this command ran\n")
        git(self.repo, "add", "home/garden/PROJECT.md")
        (self.repo / "home/garden/LOG.md").write_text("an edit not yet staged\n")
        # Steps 4 and 5 remove the stream and its registry row.
        (self.repo / STREAM / "PROJECT.md").unlink()
        (self.repo / STREAM).rmdir()
        (self.repo / "_meta/REGISTRY.md").write_text("")
        cmds = step(6)
        self.assertEqual([c.split()[3] for c in cmds], ["add", "commit"], cmds)
        for c in cmds:
            self.run_cmd(c)
        committed = git(self.repo, "show", "--name-only", "--format=", "HEAD").split()
        self.assertEqual(sorted(committed), ["_meta/REGISTRY.md", f"{STREAM}/PROJECT.md"])
        self.assertEqual(git(self.repo, "diff", "--cached", "--name-only").split(), ["home/garden/PROJECT.md"])
        self.assertEqual(git(self.repo, "diff", "--name-only").split(), ["home/garden/LOG.md"])

    def test_step_2_stops_on_an_uncommitted_registry_edit(self):
        (self.repo / "_meta/REGISTRY.md").write_text("a registration not yet committed\n")
        (check,) = step(2)
        self.assertIn("_meta/REGISTRY.md", self.run_cmd(check))


if __name__ == "__main__":
    unittest.main()
