"""/perma-consolidate-review, followed as its command file writes it. Each test takes its commands from
the file. Four cases.
(1) Phase 4 step 1 writes the run id into the lock file. It used "$RUN" one step before RUN=<run-id> was
set, so the lock's second line held no run id (review of 2026-12-24, S-26). The test runs the step's own
command in a new shell with a scratch HOME and reads the lock.
(2) Phase 4 step 2 sets, in its own command, each shell variable it uses, so it works in a shell that kept
nothing from step 1. Here it is read; (4) runs it.
(3) Phase 5 step 1 commits its LOG.md entry on main, and only that file. It said
"Commit this on the working branch", but by then the audit branch is merged and deleted, and it gave no
paths: a commit with no paths takes anything another session staged after the merge. Now the step names
main and gives the stage and commit commands for LOG.md alone. This runs those commands exactly as the
command file writes them, in a scratch repo.
(4) Phase 4 steps 5 and 6 used $RUN, which a new shell does not have, and two commands that named no repository:
nothing was merged or cleaned up, and an abort missed the merge (W25). Steps 1, 2, 5 and 6 are run whole, each
command in a new shell and from another project's folder, for a merge that works and one with a conflict.
Standard library only."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

CMD = Path(__file__).resolve().parents[2] / "runtime" / "commands" / "perma-consolidate-review.md"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def phase_4_command(step, holding):
    """The one command (text between backticks) of a Phase 4 step that holds the given words."""
    phase4 = CMD.read_text().split("## Phase 4", 1)[1].split("## Phase 5", 1)[0]
    text = re.search(rf"^{step}\. .*?(?=^{step + 1}\. )", phase4, re.S | re.M).group(0)
    found = [c for c in re.findall(r"`([^`]+)`", text) if holding in c]
    assert len(found) == 1, f"step {step}: {len(found)} commands hold {holding!r}: {found}"
    return found[0]


def used_before_set(cmd):
    """The shell variables a command uses before it has set them (NAME=value, ended by ";" or "&&")."""
    return [m.group(0) for m in re.finditer(r"\$\{?([A-Za-z_]\w*)\}?", cmd)
            if not re.search(rf"(?<![\w$]){m.group(1)}=[^\s;&]+\s*(?:;|&&)", cmd[:m.start()])]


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

    def test_phase_4_step_1_writes_the_run_id_into_the_lock(self):
        cmd = phase_4_command(1, ".perma-lock").replace("<run-id>", "2026-01-02-0304")
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / "permanence").mkdir()
            # A new shell that holds HOME and PATH only, so a RUN set on this machine cannot help.
            p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                               env={"HOME": home, "PATH": os.environ["PATH"]})
            self.assertEqual(p.returncode, 0, p.stderr)
            lock = (Path(home) / "permanence" / ".perma-lock").read_text().splitlines()
        self.assertEqual(lock[1:], ["consolidate-review 2026-01-02-0304"], cmd)

    def test_phase_4_step_2_sets_each_variable_before_it_uses_it(self):
        cmd = phase_4_command(2, "worktree add")
        self.assertEqual(used_before_set(cmd), [], cmd)

    def review(self, conflict):
        """Phase 4 with one edit. Returns what the owner has afterwards."""
        with tempfile.TemporaryDirectory() as tmp:
            home, run = Path(os.path.realpath(tmp)), f"test-{uuid.uuid4().hex}"
            repo, other = home / "permanence", home / "project"
            for d in (repo, other):
                git(home, "init", "-q", "-b", "main", str(d))
                git(d, "config", "user.name", "t")
                git(d, "config", "user.email", "t@t")
                (d / "a.md").write_text("one\n")
                git(d, "add", "-A")
                git(d, "commit", "-q", "-m", "init")
            worktree = Path(f"/tmp/perma-consolidate-{run}")   # the command file names /tmp; the run id is this test's alone
            self.addCleanup(shutil.rmtree, worktree, ignore_errors=True)

            def step(number, holding, rc=0):
                cmd = phase_4_command(number, holding).replace("<run-id>", run).replace("<one-line tally>", "1 edit")
                p = subprocess.run(["bash", "-c", cmd], cwd=other, capture_output=True, text=True, timeout=30,
                                   env={"HOME": str(home), "PATH": os.environ["PATH"]})
                self.assertEqual(p.returncode, rc, f"{cmd}\n{p.stdout}{p.stderr}")

            step(1, ".perma-lock")
            step(2, "worktree add")
            (worktree / "a.md").write_text("reviewed\n")
            git(worktree, "commit", "-q", "-a", "-m", "edit")
            if conflict:
                (repo / "a.md").write_text("the owner's\n")
                git(repo, "commit", "-q", "-a", "-m", "meanwhile")
            (repo / "mine.md").write_text("not committed\n")
            step(5, "merge --no-ff", rc=1 if conflict else 0)
            if conflict:
                self.assertTrue((repo / ".git/MERGE_HEAD").exists(), "there was no conflict")
                step(5, "--abort")
            step(6, "worktree remove")
            if not conflict:
                step(6, "branch -d")
            step(6, ".perma-lock")
            self.assertFalse((repo / ".git/MERGE_HEAD").exists(), "a merge is still open")
            self.assertFalse(worktree.exists(), "the worktree is still there")
            self.assertEqual(git(repo, "worktree", "list").count("\n"), 1)
            self.assertFalse((repo / ".perma-lock").exists(), "the lock is still there")
            self.assertEqual(git(repo, "status", "--porcelain"), "?? mine.md\n")
            self.assertEqual((repo / "mine.md").read_text(), "not committed\n")
            return (repo / "a.md").read_text(), git(repo, "log", "-1", "--format=%s"), \
                git(repo, "branch", "--format=%(refname:short)").split(), run

    def test_phase_4_steps_5_and_6_merge_and_clean_up(self):
        text, last, branches, run = self.review(conflict=False)
        self.assertEqual((text, last, branches), ("reviewed\n", f"Consolidation {run}: 1 edit\n", ["main"]))

    def test_phase_4_steps_5_and_6_after_a_conflict_leave_the_owners_files_and_the_audit_branch(self):
        text, last, branches, run = self.review(conflict=True)
        self.assertEqual((text, last, branches),
                         ("the owner's\n", "meanwhile\n", [f"consolidate-applied/{run}", "main"]))

    def test_phase_4_step_4_waits_for_tracked_files_only(self):
        """A per-install settings file that is not committed made the review wait (review 2026-12-24, S-19).
        The step's own command is run. Git keeps an untracked file that a merge would write over."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "permanence"
            cmd = phase_4_command(4, "status").replace("~/permanence", str(repo))
            said = lambda: subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True).stdout
            git(repo.parent, "init", "-q", "-b", "main", str(repo))
            git(repo, "config", "user.name", "t")
            git(repo, "config", "user.email", "t@t")
            (repo / "LOG.md").write_text("x\n")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "init")
            git(repo, "checkout", "-q", "-b", "audit")
            (repo / "new.md").write_text("from the branch\n")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "new")
            git(repo, "checkout", "-q", "main")
            (repo / "LOG.md").write_text("edited\n")
            self.assertIn("LOG.md", said())                              # a changed file: wait
            git(repo, "add", "LOG.md")
            self.assertIn("LOG.md", said())                              # a staged one too
            git(repo, "reset", "-q", "--hard")
            (repo / "new.md").write_text("the owner's own\n")
            self.assertEqual(said(), "")                                 # an untracked file: go on
            merge = ["git", "-C", str(repo), "merge", "--no-ff", "audit", "-m", "m"]
            self.assertNotEqual(subprocess.run(merge, capture_output=True).returncode, 0)
            self.assertEqual((repo / "new.md").read_text(), "the owner's own\n")
            (repo / "new.md").rename(repo / "other.md")
            subprocess.run(merge, check=True, capture_output=True)       # beside an untracked file it merges
            self.assertEqual((repo / "other.md").read_text(), "the owner's own\n")


if __name__ == "__main__":
    unittest.main()
