"""/perma-consolidate-review commits its LOG.md entry on main, and only that file. Phase 5 step 1 said
"Commit this on the working branch", but by then the audit branch is merged and deleted, and it gave no
paths: a commit with no paths takes anything another session staged after the merge. Now the step names
main and gives the stage and commit commands for LOG.md alone. This runs those commands exactly as the
command file writes them, in a scratch repo. Standard library only."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

CMD = Path(__file__).resolve().parents[2] / "runtime" / "commands" / "perma-consolidate-review.md"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


class ConsolidateReviewLogCommit(unittest.TestCase):
    def test_phase_5_step_1_commits_log_md_and_nothing_else(self):
        phase5 = CMD.read_text().split("## Phase 5", 1)[1]
        step1 = re.search(r"^1\. .*?(?=^2\. )", phase5, re.S | re.M).group(0)
        self.assertIn("`main`", step1)
        cmds = re.findall(r"`(git -C ~/permanence [^`]*)`", step1)
        self.assertEqual([c.split()[3] for c in cmds], ["branch", "add", "commit"], cmds)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "permanence"
            for f in ("LOG.md", "home/garden/PROJECT.md"):
                (repo / f).parent.mkdir(parents=True, exist_ok=True)
                (repo / f).write_text("x\n")
            git(repo.parent, "init", "-q", "-b", "main", str(repo))
            git(repo, "config", "user.name", "t")
            git(repo, "config", "user.email", "t@t")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "init")
            # Another session staged an edit after the merge.
            (repo / "home/garden/PROJECT.md").write_text("staged by another session\n")
            git(repo, "add", "home/garden/PROJECT.md")
            (repo / "LOG.md").write_text("x\nConsolidation (run r1): applied 2 edits.\n")
            run = [c.replace("~/permanence", str(repo)).replace("<run-id>", "r1") for c in cmds]
            # The check: the shared tree is on main (PR #66 review: on the "nothing accepted" path,
            # Phase 4 never ran, so nothing else has checked it).
            on = subprocess.run(run[0], shell=True, check=True, capture_output=True, text=True).stdout
            self.assertEqual(on.strip(), "main")
            for c in run[1:]:
                subprocess.run(c, shell=True, check=True, capture_output=True)
            self.assertEqual(git(repo, "show", "--name-only", "--format=", "HEAD").split(), ["LOG.md"])
            self.assertEqual(git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip(), "main")
            self.assertEqual(git(repo, "diff", "--cached", "--name-only").split(), ["home/garden/PROJECT.md"])

    def test_run_is_set_before_it_is_used(self):
        # Phase 4 step 1 wrote "$RUN" into the lock file, and RUN=<run-id> was first set in step 2:
        # followed as written, the lock's second line held no run id (review of 2026-12-24, S-26).
        text = CMD.read_text()
        used = re.search(r"\$\{?RUN\b", text)
        assigned = re.search(r"(?<![\w$])RUN=", text)
        self.assertIsNotNone(used, "the command no longer uses $RUN, so this test checks nothing")
        self.assertIsNotNone(assigned, "the command uses $RUN and never sets it")
        used_line, assigned_line = (text.count("\n", 0, m.start()) + 1 for m in (used, assigned))
        self.assertLess(assigned.start(), used.start(),
                        f"$RUN is used at line {used_line}, before RUN= at line {assigned_line}")


if __name__ == "__main__":
    unittest.main()
