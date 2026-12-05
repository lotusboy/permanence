"""Review S-6: every wire writes each hook command so that a shell reads it as one path, even when the
install folder's path holds a space (common on Windows, where the profile folder is often a full name).
A harness runs the command string through a shell, and a bare path splits at the space: the hook then
fails as "No such file or directory" while the install reports success.
Standard library only. Scratch HOME, and a scratch copy of runtime/ under a folder whose name holds a
space. No installer, no upgrade, no scheduler: only each binding's wire script runs."""
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BINDINGS = ("claude-code", "cursor", "devin", "antigravity")
# Where each wire writes its hooks, under HOME.
CONFIG = {
    "claude-code": ".claude/settings.json",
    "cursor": ".cursor/hooks.json",
    "devin": ".config/devin/config.json",
    "antigravity": ".gemini/config/hooks.json",
}
# How many hook commands each wire writes.
COUNT = {"claude-code": 4, "cursor": 2, "devin": 2, "antigravity": 2}


def commands(node):
    """Every "command" string in a hooks file, in file order."""
    if isinstance(node, dict):
        out = [node["command"]] if isinstance(node.get("command"), str) else []
        for v in node.values():
            out += commands(v)
        return out
    if isinstance(node, list):
        return [c for v in node for c in commands(v)]
    return []


class SpacedPath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def install_folder(self, name):
        perma = Path(self.tmp.name) / name / "permanence"
        shutil.copytree(ROOT / "runtime", perma / "runtime",
                        ignore=shutil.ignore_patterns("tests", "__pycache__"))
        return perma

    def wire(self, binding, perma):
        env = dict(os.environ, HOME=str(self.home), PERMA_DIR=str(perma))
        env.pop("PERMA_ATTENTION_FILE", None)
        p = subprocess.run(["bash", str(perma / "runtime" / "bindings" / binding / "wire")],
                           capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return env

    def ours(self, binding, perma):
        data = json.loads((self.home / CONFIG[binding]).read_text())
        return [c for c in commands(data) if str(perma) in c]

    def test_a_shell_reads_each_hook_command_as_one_path_inside_a_spaced_folder(self):
        perma = self.install_folder("Anna Smith")
        for binding in BINDINGS:
            with self.subTest(binding=binding):
                env = self.wire(binding, perma)
                cmds = self.ours(binding, perma)
                self.assertEqual(len(cmds), COUNT[binding], cmds)
                for c in cmds:
                    words = shlex.split(c)
                    self.assertEqual(len(words), 1, f"a shell splits this into {words}")
                    self.assertTrue(words[0].startswith(str(perma) + "/"), words)
                    self.assertTrue(os.access(words[0], os.X_OK), words[0])
                    # The real shell, as a harness runs it: 127 is "No such file or directory".
                    p = subprocess.run(["/bin/sh", "-c", c], input="{}", capture_output=True,
                                       text=True, env=env, timeout=30)
                    self.assertNotIn(p.returncode, (126, 127), c + "\n" + p.stderr)

    def test_a_rewire_quotes_a_bare_spaced_command_an_earlier_version_wrote_and_adds_no_second(self):
        perma = self.install_folder("Anna Smith")
        for binding in BINDINGS:
            with self.subTest(binding=binding):
                self.wire(binding, perma)
                path = self.home / CONFIG[binding]
                text = path.read_text()
                # Make the file what an earlier version wrote: each of our commands as a bare path.
                for c in self.ours(binding, perma):
                    text = text.replace(json.dumps(c), json.dumps(shlex.split(c)[0]))
                path.write_text(text)
                self.wire(binding, perma)
                cmds = self.ours(binding, perma)
                self.assertEqual(len(cmds), COUNT[binding], cmds)
                for c in cmds:
                    self.assertEqual(len(shlex.split(c)), 1, c)

    def test_a_path_with_no_special_character_is_written_unchanged(self):
        # Existing installs (no space in the path) see no change.
        perma = self.install_folder("plain")
        for binding in BINDINGS:
            with self.subTest(binding=binding):
                self.wire(binding, perma)
                for c in self.ours(binding, perma):
                    self.assertEqual(c, shlex.split(c)[0])
                    self.assertFalse(c.startswith("'"), c)


if __name__ == "__main__":
    unittest.main()
