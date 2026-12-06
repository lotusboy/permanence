"""Review S-19: /perma-unregister stages only the removed stream and the registry. It used a bare
`git add -A`, which also committed every other stream's uncommitted edits under "unregister <stream>",
so reverting that commit undid those edits too.
This runs the staging command exactly as step 6 of the command file writes it, in a scratch repo.
Standard library only."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

CMD = Path(__file__).resolve().parents[2] / "runtime" / "commands" / "perma-unregister.md"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


class UnregisterStaging(unittest.TestCase):
    def test_step_6_stages_the_stream_and_the_registry_and_nothing_else(self):
        step6 = re.search(r"^6\. .*?(?=^7\. )", CMD.read_text(), re.S | re.M).group(0)
        add = re.search(r"`(git -C ~/permanence add [^`]*)`", step6).group(1)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "permanence"
            for f in ("home/kitchen/PROJECT.md", "home/garden/PROJECT.md", "_meta/REGISTRY.md"):
                (repo / f).parent.mkdir(parents=True, exist_ok=True)
                (repo / f).write_text("x\n")
            git(repo.parent, "init", "-q", str(repo))
            git(repo, "add", "-A")
            git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "init")
            # Another stream holds uncommitted work; then steps 4 and 5 remove home/kitchen.
            (repo / "home/garden/PROJECT.md").write_text("an edit not yet committed\n")
            (repo / "home/kitchen/PROJECT.md").unlink()
            (repo / "home/kitchen").rmdir()
            (repo / "_meta/REGISTRY.md").write_text("")
            cmd = add.replace("~/permanence", str(repo)).replace("<stream>", "home/kitchen")
            subprocess.run(cmd, shell=True, check=True, capture_output=True)
            staged = git(repo, "diff", "--cached", "--name-only").split()
            self.assertEqual(sorted(staged), ["_meta/REGISTRY.md", "home/kitchen/PROJECT.md"])
            self.assertIn("home/garden/PROJECT.md", git(repo, "diff", "--name-only"))


if __name__ == "__main__":
    unittest.main()
