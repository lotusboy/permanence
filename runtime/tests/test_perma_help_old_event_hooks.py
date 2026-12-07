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


if __name__ == "__main__":
    unittest.main()
