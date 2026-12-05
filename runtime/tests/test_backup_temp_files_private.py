"""make-backup.sh keeps its plain-text temporary files private (review 2026-12-04, S-14).

`mktemp` makes a file 0600, but `git bundle create` replaces it through a lock file with the default
mode, 0644: a plain copy of every stream, readable by other accounts in /tmp until the script ended,
and left there if the run was killed. The test runs the script against a scratch Permanence and a
scratch HOME, with a stand-in `age` that records the mode of every file it encrypts and of the folder
that file is in. Standard library only; no real backup is read or written.
"""
import os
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


class BackupTempFilesPrivate(unittest.TestCase):
    def test_every_plain_temporary_file_is_private_and_removed(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(os.path.realpath(t))
            home, perma, bin_, tmpdir = t / "home", t / "home" / "permanence", t / "bin", t / "tmp"
            for d in (home / ".config" / "age", home / ".claude", bin_, tmpdir):
                d.mkdir(parents=True)
            (home / ".config" / "age" / "perma-backup.key").write_text("# public key: age1testrecipient\n")
            # Every path the state backup looks for exists: with one missing, the script stops early (a
            # separate defect, not this test's subject).
            for name in ("settings.json", "settings.local.json"):
                (home / ".claude" / name).write_text("{}\n")
            (home / ".claude" / "projects" / "p" / "memory").mkdir(parents=True)
            (home / ".claude" / "projects" / "p" / "memory" / "MEMORY.md").write_text("x\n")
            (home / ".claude" / "skills").mkdir()
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env.update(HOME=str(home), PERMA_DIR=str(perma), TMPDIR=str(tmpdir), AGE_LOG=str(t / "age.log"),
                       PATH=f"{bin_}{os.pathsep}{env['PATH']}",
                       GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="ci@example.com",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="ci@example.com")
            (bin_ / "age").write_text(f"#!{sys.executable}\n" + FAKE_AGE)
            (bin_ / "age").chmod(0o755)
            subprocess.run(["git", "init", "-q", str(perma)], check=True, env=env)
            (perma / "notes.md").write_text("a private note\n")
            subprocess.run(["git", "-C", str(perma), "add", "-A"], check=True, env=env)
            subprocess.run(["git", "-C", str(perma), "commit", "-qm", "notes"], check=True, env=env)

            p = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("round-trip verified", p.stdout)

            plain = [line.split(" ", 2) for line in (t / "age.log").read_text().splitlines()
                     if not line.split(" ", 2)[2].endswith(".age")]      # inputs to encrypt: plain text
            self.assertEqual(len(plain), 2, plain)                       # the bundle and the state tar
            for mode, folder_mode, path in plain:
                with self.subTest(path=path):
                    self.assertEqual(int(mode, 8) & 0o077, 0, f"{path} is {mode}")
                    self.assertEqual(int(folder_mode, 8) & 0o077, 0, f"its folder is {folder_mode}")
                    self.assertTrue(path.startswith(str(tmpdir)), path)
            self.assertEqual(list(tmpdir.iterdir()), [])                 # nothing left behind
            for blob in (home / "Backups").iterdir():
                self.assertEqual(stat.S_IMODE(blob.stat().st_mode) & 0o077, 0, blob.name)


if __name__ == "__main__":
    unittest.main()
