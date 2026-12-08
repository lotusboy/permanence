"""/perma-shutdown commits only the stream it winds down. Step 5 said to `git add` only this stream's
files, then commit with no paths, and a commit with no paths takes everything already staged: an edit
another session had staged elsewhere in Permanence went into "shutdown(<stream>)". The same gap as
/perma-unregister had (review S-19, found by its PR #61 review). Now step 5 commits with the same paths
it stages. This runs step 5's commands exactly as the command file writes them, in a scratch repo.
Standard library only."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

CMD = Path(__file__).resolve().parents[2] / "runtime" / "commands" / "perma-shutdown.md"
STREAM = "home/kitchen"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


class ShutdownCommit(unittest.TestCase):
    def test_step_5_commits_this_streams_files_and_nothing_else(self):
        # Step 4 since 1.17.18 (the programme-group step before it was removed).
        step5 = re.search(r"^4\. \*\*Commit.*?(?=^5\. )", CMD.read_text(), re.S | re.M).group(0)
        cmds = re.findall(r"`(git -C ~/permanence [^`]*)`", step5)
        self.assertEqual([c.split()[3] for c in cmds], ["add", "commit"], cmds)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "permanence"
            files = [f"{STREAM}/PROJECT.md", f"{STREAM}/QUESTIONS.md", "home/garden/PROJECT.md", "home/garden/LOG.md"]
            for f in files:
                (repo / f).parent.mkdir(parents=True, exist_ok=True)
                (repo / f).write_text("x\n")
            git(repo.parent, "init", "-q", str(repo))
            git(repo, "config", "user.name", "t")
            git(repo, "config", "user.email", "t@t")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "init")
            # Another session's writes: one already staged, one not.
            (repo / "home/garden/PROJECT.md").write_text("staged by another session\n")
            git(repo, "add", "home/garden/PROJECT.md")
            (repo / "home/garden/LOG.md").write_text("not staged\n")
            # Step 3's writes to this stream.
            (repo / STREAM / "PROJECT.md").write_text("where things stand\n")
            (repo / STREAM / "QUESTIONS.md").write_text("a new open thread\n")
            for c in cmds:
                c = (c.replace("~/permanence", str(repo)).replace("<stream>", STREAM)
                      .replace("<one line on what moved>", "the day put away"))
                subprocess.run(c, shell=True, check=True, capture_output=True)
            committed = git(repo, "show", "--name-only", "--format=", "HEAD").split()
            self.assertEqual(sorted(committed), [f"{STREAM}/PROJECT.md", f"{STREAM}/QUESTIONS.md"])
            self.assertEqual(git(repo, "log", "-1", "--format=%s"), f"shutdown({STREAM}): the day put away\n")
            self.assertEqual(git(repo, "diff", "--cached", "--name-only").split(), ["home/garden/PROJECT.md"])
            self.assertEqual(git(repo, "diff", "--name-only").split(), ["home/garden/LOG.md"])


if __name__ == "__main__":
    unittest.main()
