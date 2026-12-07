"""Review S-28: the Claude Code wire copied every installed command to <name>.perma-bak on every run.
Run one saved an owner's edit there; run two replaced it with run one's fresh copy, and the edit was
gone. Now a command is backed up only when the installed copy differs from what is about to be
installed, and an existing backup is never overwritten. Standard library only. Scratch HOME;
PERMA_DIR is this checkout, which wire only reads."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIRE = ROOT / "runtime" / "bindings" / "claude-code" / "wire"
NAME = "perma-brief.md"


class CommandBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.cmds = self.home / ".claude" / "commands"
        self.home.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), PERMA_DIR=str(ROOT))
        self.env.pop("PERMA_ATTENTION_FILE", None)

    def tearDown(self):
        self.tmp.cleanup()

    def wire(self):
        p = subprocess.run(["bash", str(WIRE)], capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    def backups(self):
        return sorted(f.name for f in self.cmds.glob("*.perma-bak*"))

    def test_an_owners_edit_survives_any_number_of_runs(self):
        self.wire()
        installed = self.cmds / NAME
        edited = installed.read_text().replace("# ", "# MY EDIT ", 1)
        installed.write_text(edited)
        out = self.wire()
        for _ in range(2):
            self.wire()
        self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_text(), edited, "the owner's edit was lost")
        self.assertEqual(self.backups(), [f"{NAME}.perma-bak"])
        self.assertIn(f"{NAME} — the installed copy differed from this version; it is kept in {NAME}.perma-bak", out)

    def test_runs_with_nothing_changed_make_no_backups(self):
        for _ in range(3):
            self.wire()
        self.assertEqual(self.backups(), [])

    def test_a_second_difference_is_kept_beside_the_first_backup(self):
        self.wire()
        installed = self.cmds / NAME
        first = installed.read_text() + "first edit\n"
        installed.write_text(first)
        self.wire()
        second = installed.read_text() + "second edit\n"
        installed.write_text(second)
        self.wire()
        self.assertEqual((self.cmds / f"{NAME}.perma-bak").read_text(), first)
        stamped = [b for b in self.backups() if b != f"{NAME}.perma-bak"]
        self.assertEqual(len(stamped), 1, self.backups())
        self.assertEqual((self.cmds / stamped[0]).read_text(), second)


if __name__ == "__main__":
    unittest.main()
