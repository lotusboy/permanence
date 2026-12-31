"""The command table of docs/TOOLS.md has one row for each file in runtime/commands/, and no other row (W23)."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class CommandTable(unittest.TestCase):
    maxDiff = None  # the message names every command that differs

    def test_one_row_for_each_shipped_command(self):
        text = (ROOT / "docs" / "TOOLS.md").read_text(encoding="utf-8")
        self.assertTrue("\n## Commands\n" in text, "docs/TOOLS.md has no section '## Commands'")
        section = text.split("\n## Commands\n")[1].split("\n## ")[0]
        table = [line.split("|")[1].strip() for line in section.splitlines() if line.startswith("|")]
        shipped = sorted(f"`/{p.stem}`" for p in (ROOT / "runtime" / "commands").glob("*.md"))
        self.assertEqual(sorted(table[2:]), shipped)  # the first two lines are the head of the table


if __name__ == "__main__":
    unittest.main()
