"""make-backup.sh: its plain-text temporary files are private (review 2026-12-04, S-14), and a
missing ~/.claude path does not stop it part-way (found while testing S-14).

`mktemp` makes a file 0600, but `git bundle create` replaces it through a lock file with the default
mode, 0644: a plain copy of every stream, readable by other accounts in /tmp until the script ended,
and left there if the run was killed. The test runs the script against a scratch Permanence and a
scratch HOME, with a stand-in `age` that records the mode of every file it encrypts and of the folder
that file is in. The state backup used to look for three paths inside a piped block under `set -e`:
with any one missing, the script stopped there with exit 1 and no message, after the Permanence backup
but before the state backup and the pruning. Standard library only; no real backup is read or written.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "runtime" / "make-backup.sh"

# Stand-in for age: "-r R -o OUT IN" encrypts, "-d -i KEY [-o OUT] IN" decrypts. Here both copy.
# Each call writes "<file mode> <folder mode> <path>" for its input to $AGE_LOG.
FAKE_AGE = r'''import os, shutil, stat, sys
args = sys.argv[1:]
out = None
if "-o" in args:
    out = args[args.index("-o") + 1]
src = args[-1]
with open(os.environ["AGE_LOG"], "a") as log:
    m = lambda p: oct(stat.S_IMODE(os.stat(p).st_mode))
    log.write(f"{m(src)} {m(os.path.dirname(os.path.abspath(src)))} {src}\n")
if out:
    shutil.copyfile(src, out)
else:
    with open(src, "rb") as f:
        sys.stdout.buffer.write(f.read())
'''


class MakeBackup(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        t = self.t = Path(os.path.realpath(self._tmp.name))
        self.home, self.perma, bin_, self.tmpdir = t / "home", t / "home" / "permanence", t / "bin", t / "tmp"
        for d in (self.home / ".config" / "age", self.home / ".claude", bin_, self.tmpdir):
            d.mkdir(parents=True)
        (self.home / ".config" / "age" / "perma-backup.key").write_text("# public key: age1testrecipient\n")
        # Every path the state backup looks for, present; a test removes one.
        for name in ("settings.json", "settings.local.json"):
            (self.home / ".claude" / name).write_text("{}\n")
        (self.home / ".claude" / "projects" / "p" / "memory").mkdir(parents=True)
        (self.home / ".claude" / "projects" / "p" / "memory" / "MEMORY.md").write_text("x\n")
        (self.home / ".claude" / "skills").mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(HOME=str(self.home), PERMA_DIR=str(self.perma), TMPDIR=str(self.tmpdir),
                   AGE_LOG=str(t / "age.log"), PATH=f"{bin_}{os.pathsep}{env['PATH']}",
                   GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="ci@example.com",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="ci@example.com")
        self.env = env
        (bin_ / "age").write_text(f"#!{sys.executable}\n" + FAKE_AGE)
        (bin_ / "age").chmod(0o755)
        subprocess.run(["git", "init", "-q", str(self.perma)], check=True, env=env)
        (self.perma / "notes.md").write_text("a private note\n")
        subprocess.run(["git", "-C", str(self.perma), "add", "-A"], check=True, env=env)
        subprocess.run(["git", "-C", str(self.perma), "commit", "-qm", "notes"], check=True, env=env)

    def tearDown(self):
        self._tmp.cleanup()

    def run_backup(self):
        p = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("round-trip verified", p.stdout)
        return p.stdout

    def test_every_plain_temporary_file_is_private_and_removed(self):
        self.run_backup()
        plain = [line.split(" ", 2) for line in (self.t / "age.log").read_text().splitlines()
                 if not line.split(" ", 2)[2].endswith(".age")]          # inputs to encrypt: plain text
        self.assertEqual(len(plain), 2, plain)                           # the bundle and the state tar
        for mode, folder_mode, path in plain:
            with self.subTest(path=path):
                self.assertEqual(int(mode, 8) & 0o077, 0, f"{path} is {mode}")
                self.assertEqual(int(folder_mode, 8) & 0o077, 0, f"its folder is {folder_mode}")
                self.assertTrue(path.startswith(str(self.tmpdir)), path)
        self.assertEqual(list(self.tmpdir.iterdir()), [])                # nothing left behind
        for blob in (self.home / "Backups").iterdir():
            self.assertEqual(stat.S_IMODE(blob.stat().st_mode) & 0o077, 0, blob.name)

    def test_a_missing_claude_path_is_skipped_and_the_run_finishes(self):
        """Found while testing S-14."""
        for missing in ("projects", "skills", "settings.local.json"):
            with self.subTest(missing=missing):
                self.tearDown()
                self.setUp()
                target = self.home / ".claude" / missing
                shutil.rmtree(target) if target.is_dir() else target.unlink()
                out = self.run_backup()
                self.assertEqual(len(list((self.home / "Backups").glob("claude-state-*.tar.age"))), 1, out)
                self.assertIn("paths · round-trip verified", out)
                self.assertIn("local retention", out)                    # the script reached its end

    # -- old bundles are pruned whatever the state of the tree (review 2026-12-24, S-19) --
    def old_bundles(self):
        """Five older bundles, oldest first."""
        backups = self.home / "Backups"
        backups.mkdir(exist_ok=True)
        names = [f"perma-2026-01-0{day}-0900.bundle.age" for day in range(1, 6)]
        for day, name in enumerate(names):
            (backups / name).write_text("old\n")
            os.utime(backups / name, (1_700_000_000 + day * 86400,) * 2)
        return names

    def bundles(self):
        return sorted(p.name for p in (self.home / "Backups").glob("perma-*.bundle.age"))

    def assert_newest_three_kept(self):
        old = self.old_bundles()
        out = self.run_backup()
        kept = self.bundles()
        self.assertEqual(len(kept), 3, out)
        self.assertEqual(kept[:2], old[-2:])                             # and the third is this run's own
        self.assertIn(kept[2], out)
        for name in old[:3]:
            self.assertIn(f"pruned older local backup: {name}", out)
        return out

    def test_a_clean_tree_keeps_the_newest_three_bundles(self):
        out = self.assert_newest_three_kept()
        self.assertNotIn("WARN", out)
        self.assertNotIn("COMMITTED HISTORY ONLY", out)

    def test_an_untracked_file_does_not_stop_the_pruning(self):
        (self.perma / "runtime").mkdir()
        (self.perma / "runtime" / ".role").write_text("pm\n")
        out = self.assert_newest_three_kept()
        self.assertRegex(out, r"WARN .*uncommitted changes[^\n]*\n +\?\? runtime/")
        self.assertIn("COMMITTED HISTORY ONLY", out)
        self.assertNotIn("skipping prune", out)

    def test_a_changed_file_does_not_stop_the_pruning(self):
        (self.perma / "notes.md").write_text("a private note, edited\n")
        out = self.assert_newest_three_kept()
        self.assertRegex(out, r"WARN .*uncommitted changes[^\n]*\n +M notes\.md")
        self.assertIn("COMMITTED HISTORY ONLY", out)
        self.assertNotIn("skipping prune", out)

    def test_newest_is_by_date_not_by_name(self):
        old = self.old_bundles()
        os.utime(self.home / "Backups" / old[0], (1_750_000_000,) * 2)
        self.run_backup()
        self.assertEqual(self.bundles()[:2], [old[0], old[4]])

    def test_a_run_never_prunes_what_it_has_just_written(self):
        """W17 review, F6: with three files dated in the future, the run deleted its own."""
        backups = self.home / "Backups"
        backups.mkdir()
        for day in range(1, 5):
            for name in (f"perma-2026-01-0{day}-0900.bundle.age", f"claude-state-2026-01-0{day}-0900.tar.age"):
                (backups / name).write_text("x\n")
                os.utime(backups / name, (4_000_000_000 + day * 86400,) * 2)
        out = self.run_backup()
        for kind in ("perma", "claude-state"):
            with self.subTest(kind=kind):
                kept = sorted(p.name for p in backups.glob(f"{kind}-*"))
                self.assertEqual(len(kept), 3, out)
                self.assertEqual([n[len(kind) + 1:][:10] for n in kept[:2]], ["2026-01-03", "2026-01-04"])
                self.assertIn(f"{kept[2]} (", out)                       # this run's own, named as written

    def test_nothing_is_pruned_when_the_new_bundle_does_not_decrypt(self):
        self.assert_nothing_pruned("if '-d' in args: sys.exit(1)")

    def test_nothing_is_pruned_when_the_decrypted_bundle_does_not_verify(self):
        self.assert_nothing_pruned("if '-d' in args and '-o' in args:\n"
                                   "    open(args[args.index('-o') + 1], 'w').write('no bundle'); sys.exit(0)")

    def assert_nothing_pruned(self, fault):
        age = self.t / "bin" / "age"
        age.write_text(age.read_text().replace("args = sys.argv[1:]\n", f"args = sys.argv[1:]\n{fault}\n"))
        old = self.old_bundles()
        for state in ("clean", "changed"):
            with self.subTest(state=state):
                if state == "changed":
                    (self.perma / "notes.md").write_text("edited\n")
                p = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=self.env)
                self.assertNotEqual(p.returncode, 0, p.stdout)
                self.assertEqual([n for n in old if n not in self.bundles()], [])


if __name__ == "__main__":
    unittest.main()
