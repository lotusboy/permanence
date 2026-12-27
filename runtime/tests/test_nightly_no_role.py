"""The nightly run is given no role (review 2026-12-24, S-10).

nightly-consolidate.sh starts a headless Claude run from inside Permanence. Session hooks are wired for
every session, so session-start.sh would run for that one too. With a role chosen (runtime/.role, or
PERMA_ROLE in the caller's environment) and a registry row that covers the Permanence folder (a
perma-meta row for it or for a folder above it, or the row of a stream that has a folder), the hook
told the run to read the role file and follow it, and offered a WIP.md. Nobody is there. Now the
script gives the run PERMA_ROLE=none, which role-file.sh reads before runtime/.role as "no role".

Standard library only. Each test runs nightly-consolidate.sh itself against a scratch HOME and a scratch
Permanence, and checks what the `claude` stub was given. A `uname` stub prints Linux, so the awake gate
is passed over (on macOS it reads this machine's real idle time and can wait 180 minutes), and the
script runs with a timeout. The stubs are first on the script's own PATH ($HOME/.local/bin), the token
is made up, and every test checks that the stub ran: no real Claude session is reached.

The stub writes down its environment. Then it runs the real session-start.sh twice from its own working
folder and environment, as the hook of that run would start: once as it is, and once with PERMA_ROLE
unset. The second is the control: it shows that these tests can see a role line. A third run, with
PERMA_ROLE=pm put back, is the control for the case where the caller's value is the only role chosen."""
import os
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"
REAL_UNAME = subprocess.run(["sh", "-c", "command -v uname"], capture_output=True, text=True).stdout.strip()

# {out} and {hook} are filled in by setUp, each already quoted for the shell.
CLAUDE = r'''#!/bin/sh
# Stub claude. It writes down what it was given, runs the session-start hook, and writes the report
# that nightly-consolidate.sh looks for.
env > {out}/env
bash {hook} < /dev/null > {out}/hook 2>&1
(unset PERMA_ROLE; bash {hook} < /dev/null > {out}/hook-control 2>&1)
(PERMA_ROLE=pm; export PERMA_ROLE; bash {hook} < /dev/null > {out}/hook-caller-pm 2>&1)
echo report > "$PERMA_DIR/.consolidation/REPORT-test.md"
'''


class NightlyNoRole(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # The real path: session-start.sh takes its working folder from `pwd -P` when the hook sends no
        # JSON, and on macOS a temporary folder's path passes through a link. The registry row below
        # must name the folder as the hook resolves it.
        self.base = Path(os.path.realpath(self.tmp.name))
        self.home, self.perma, self.out = self.base / "home", self.base / "permanence", self.base / "out"
        self.out.mkdir()
        (self.base / "tmp").mkdir()
        # The script sets its own PATH, starting with $HOME/.local/bin. HOME is the scratch folder, so
        # the stubs go there: they come before any real claude further along that PATH.
        local_bin = self.home / ".local" / "bin"
        local_bin.mkdir(parents=True)
        stubs = {
            "uname": f'#!/bin/sh\n[ "$1" = -s ] && echo Linux && exit 0\nexec {REAL_UNAME} "$@"\n',
            "claude": CLAUDE.format(out=shlex.quote(str(self.out)),
                                    hook=shlex.quote(str(RUNTIME / "session-start.sh"))),
        }
        for name, text in stubs.items():
            (local_bin / name).write_text(text)
            (local_bin / name).chmod(0o755)
        # A scratch Permanence: a git folder (the script checks for one), the parts of runtime/ that
        # session-start.sh reads, a registry row that maps this folder to perma-meta, and the role pm.
        (self.perma / ".git").mkdir(parents=True)
        (self.perma / "_meta").mkdir()
        (self.perma / "runtime").mkdir()
        for part in ("resolve-stream.sh", "lib", "roles"):
            os.symlink(RUNTIME / part, self.perma / "runtime" / part)
        (self.perma / "_meta" / "REGISTRY.md").write_text(
            f"| workspace | stream | note |\n|---|---|---|\n| {self.perma} | perma-meta | notes |\n")
        (self.perma / "runtime" / ".role").write_text("pm\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_nightly(self, **caller):
        """Run the script. Check the stub ran, the exit code and the log line; return what the stub wrote."""
        env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "TMPDIR": str(self.base / "tmp"),
               "PERMA_DIR": str(self.perma), "CLAUDE_CODE_OAUTH_TOKEN": "not-a-real-token", **caller}
        p = subprocess.run(["bash", str(RUNTIME / "nightly-consolidate.sh")], capture_output=True, text=True,
                           env=env, stdin=subprocess.DEVNULL, timeout=60)
        log_file = self.perma / "runtime" / "logs" / "nightly-consolidate.log"
        log = log_file.read_text() if log_file.exists() else ""
        self.assertTrue((self.out / "env").exists(), "the claude stub did not run\n" + log + p.stderr)
        self.assertEqual(p.returncode, 0, log + p.stderr)
        self.assertIn("run complete (exit 0) — wrote REPORT-test.md\n", log)
        return {name: (self.out / name).read_text() for name in ("env", "hook", "hook-control", "hook-caller-pm")}

    def role_given(self, got):
        return [line for line in got["env"].splitlines() if line.startswith("PERMA_ROLE=")]

    # --- (a) the role chosen in runtime/.role ---------------------------------------------------------
    def test_the_run_gets_no_role_when_the_role_file_setting_is_pm(self):
        self.assertEqual(self.role_given(self.run_nightly()), ["PERMA_ROLE=none"])

    # --- (b) the role chosen in the caller's environment ----------------------------------------------
    def test_the_run_gets_no_role_when_the_caller_sets_the_role_pm(self):
        self.assertEqual(self.role_given(self.run_nightly(PERMA_ROLE="pm")), ["PERMA_ROLE=none"])

    def test_the_run_gets_no_role_when_the_caller_names_a_role_file_that_exists(self):
        role = self.base / "my roles" / "role.md"
        role.parent.mkdir()
        role.write_text("# my role\n")
        self.assertEqual(self.role_given(self.run_nightly(PERMA_ROLE=str(role))), ["PERMA_ROLE=none"])

    def test_the_run_gets_no_role_when_the_caller_sets_an_empty_role(self):
        # An empty PERMA_ROLE is not "no role": role-file.sh then reads runtime/.role, which holds pm.
        self.assertEqual(self.role_given(self.run_nightly(PERMA_ROLE="")), ["PERMA_ROLE=none"])

    # --- (c) what the session-start hook prints for that run ------------------------------------------
    def test_the_session_start_hook_of_the_run_prints_no_role_line_and_no_board_line(self):
        hook = self.run_nightly()["hook"]
        self.assertIn("[perma] Perma-meta context", hook)
        self.assertNotIn("ROLE:", hook)
        self.assertNotIn("WIP.md", hook)

    # --- (d) the control for (c) ----------------------------------------------------------------------
    def test_the_same_hook_prints_the_role_line_when_the_role_variable_is_unset(self):
        control = self.run_nightly()["hook-control"]
        self.assertIn("[perma] Perma-meta context", control)
        self.assertIn(f"[perma] ROLE: read {self.perma}/runtime/roles/pm.md now", control)
        self.assertIn("WIP.md", control)

    # --- the caller's value on its own: no runtime/.role file, PERMA_ROLE=pm where the job starts -----
    def run_nightly_with_the_callers_role_only(self):
        (self.perma / "runtime" / ".role").unlink()
        return self.run_nightly(PERMA_ROLE="pm")

    def test_the_run_gets_no_role_when_the_caller_sets_the_role_pm_and_there_is_no_role_file(self):
        self.assertEqual(self.role_given(self.run_nightly_with_the_callers_role_only()), ["PERMA_ROLE=none"])

    def test_the_hook_prints_no_role_line_when_the_caller_sets_the_role_pm_and_there_is_no_role_file(self):
        hook = self.run_nightly_with_the_callers_role_only()["hook"]
        self.assertIn("[perma] Perma-meta context", hook)
        self.assertNotIn("ROLE:", hook)
        self.assertNotIn("WIP.md", hook)

    def test_the_same_hook_prints_the_role_line_when_the_callers_role_pm_is_put_back(self):
        got = self.run_nightly_with_the_callers_role_only()
        # With no role file, the run with PERMA_ROLE unset has no role to print: only the caller's value did it.
        self.assertNotIn("ROLE:", got["hook-control"])
        self.assertIn(f"[perma] ROLE: read {self.perma}/runtime/roles/pm.md now", got["hook-caller-pm"])
        self.assertIn("WIP.md", got["hook-caller-pm"])


if __name__ == "__main__":
    unittest.main()
