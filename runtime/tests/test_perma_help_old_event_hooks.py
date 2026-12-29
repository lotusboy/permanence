"""The events system was removed in 1.17.16. A hook in ~/.claude/settings.json or settings.local.json that
still runs one of its scripts fails on every prompt, so perma-help.sh names the file. Standard library
only. Scratch HOME."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "perma-help.sh"
WARNING = "old event hooks still in"


def help_output(hooks, file="settings.json"):
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / ".claude").mkdir()
        (Path(t) / ".claude" / file).write_text(json.dumps({"hooks": hooks}))
        env = dict(os.environ, PERMA_DIR=t, HOME=t)
        return subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env).stdout


def hook(event, command):
    return {event: [{"hooks": [{"type": "command", "command": command}]}]}


class OldEventHooks(unittest.TestCase):
    def test_a_leftover_listener_hook_is_named(self):
        for event, script in (("UserPromptSubmit", "events-listen.sh"), ("Stop", "stop-listen.sh")):
            with self.subTest(script=script):
                for file in ("settings.json", "settings.local.json"):
                    out = help_output(hook(event, f"/x/permanence/runtime/{script}"), file)
                    self.assertIn(f"{WARNING} ~/.claude/{file} — remove", out)

    def test_no_warning_without_them(self):
        out = help_output(hook("SessionStart", "/x/permanence/runtime/session-start.sh"))
        self.assertNotIn(WARNING, out)
        self.assertNotIn("events", out.lower())


class CursorLeftovers(unittest.TestCase):
    """The Cursor binding was removed in 1.17.19; what it wrote in ~/.cursor stays (review 2026-12-24, S-8)."""
    HOOKS = '{"hooks": {"stop": [{"command": "/x/permanence/runtime/bindings/cursor/stop-hook.sh"}]}}'

    def lines(self, hooks=None, folders=(), files=()):
        """The lines that speak of Cursor, for a home with this ~/.cursor."""
        with tempfile.TemporaryDirectory() as t:
            skills = Path(t) / ".cursor" / "skills"
            skills.mkdir(parents=True)
            if hooks is not None:
                (Path(t) / ".cursor" / "hooks.json").write_text(hooks)
            for d in folders:                                      # "name", or "name=the name in its marker"
                name, _, marker = d.partition("=")
                (skills / name).mkdir()
                (skills / name / "SKILL.md").write_text(
                    "text\n" + (f"<!-- installed-from: ~/permanence/runtime/commands/{marker}.md -->\n" if marker else ""))
            for f in files:
                (skills / f).write_text("x\n")
            p = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True,
                               env=dict(os.environ, PERMA_DIR=t, HOME=t))
            self.assertEqual((p.returncode, p.stderr), (0, ""))
            return [line for line in p.stdout.splitlines() if "cursor" in line.lower()]

    def assert_one_line(self, lines, *left):
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("\u25cb", lines[0])                             # an "off" line
        for text in (*left, "1.17.19", "removed", "may"):
            self.assertIn(text, lines[0])

    def test_a_leftover_hook_is_named(self):
        for hooks in (self.HOOKS, self.HOOKS.replace("/", "\\/"), self.HOOKS.replace("/", "\\u002f"),
                      self.HOOKS + " not valid JSON"):
            with self.subTest(hooks=hooks):
                lines = self.lines(hooks)
                self.assert_one_line(lines, "~/.cursor/hooks.json")
                self.assertNotIn("skills", lines[0])

    def test_leftover_skill_folders_are_named(self):
        lines = self.lines(folders=("perma-brief=perma-brief", "perma-orchestrate=perma-orchestrate",
                                    "perma-own", "perma-copy=perma-brief", "my-own"))
        self.assert_one_line(lines, "~/.cursor/skills/", "perma-brief", "perma-orchestrate")
        self.assertNotIn("hooks.json", lines[0])
        for own in ("my-own", "perma-own", "perma-copy"):          # the owner's, a renamed copy among them
            self.assertNotIn(own, lines[0])

    def test_both_are_one_line(self):
        self.assert_one_line(self.lines(self.HOOKS, ("perma-brief=perma-brief",)), "~/.cursor/hooks.json", "perma-brief")

    def test_nothing_is_said_without_them(self):
        other = self.HOOKS.replace("runtime/bindings/cursor/", "my/own/")
        for hooks in (None, "", other, "{}"):
            with self.subTest(hooks=hooks):
                self.assertEqual(self.lines(hooks, ("my-own", "perma-own"), ("perma-notes.txt",)), [])


if __name__ == "__main__":
    unittest.main()
