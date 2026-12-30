"""runtime/context-meter.sh, the UserPromptSubmit hook that says when the context is getting full: it reads
the last main-thread assistant message of a real-shaped transcript, sizes it against the model's window,
and prints one line at or above the threshold. Every failure prints nothing and exits 0.
Standard library only. Scratch folders; PERMA_DIR is a scratch folder holding only runtime/.context-warn."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
METER = ROOT / "runtime" / "context-meter.sh"


def assistant(model, used, sidechain=False, text="ok"):
    # The shape Claude Code writes: usage split across plain, cache-read and cache-creation input.
    third = used // 3
    return {"parentUuid": "p", "isSidechain": sidechain, "type": "assistant", "uuid": "u",
            "sessionId": "s", "message": {"model": model, "role": "assistant", "type": "message",
            "content": [{"type": "text", "text": text}],
            "usage": {"input_tokens": used - 2 * third, "cache_read_input_tokens": third,
                      "cache_creation_input_tokens": third, "output_tokens": 50}}}


def user(text="next", sidechain=False):
    return {"parentUuid": "p", "isSidechain": sidechain, "type": "user", "uuid": "u",
            "message": {"role": "user", "content": text}}


class Meter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.perma = self.dir / "perma"
        (self.perma / "runtime").mkdir(parents=True)
        self.transcript = self.dir / "session.jsonl"
        drop = ("CLAUDE_CODE_DISABLE_1M_CONTEXT", "CLAUDE_CODE_AUTO_COMPACT_WINDOW", "CLAUDE_PROJECT_DIR",
                "CLAUDE_CONFIG_DIR", "ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL",
                "ANTHROPIC_DEFAULT_SONNET_MODEL")
        self.env = {k: v for k, v in os.environ.items() if k not in drop}
        self.home = self.dir / "home"
        self.project = self.dir / "project"
        (self.project / ".git").mkdir(parents=True)
        self.cwd = self.project / "sub"
        self.cwd.mkdir()
        self.env.update(HOME=str(self.home), PERMA_DIR=str(self.perma), CLAUDE_PROJECT_DIR=str(self.project))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, *entries):
        with open(self.transcript, "w") as f:
            for e in entries:
                f.write((e if isinstance(e, str) else json.dumps(e)) + "\n")

    def run_meter(self, stdin=None, env=None):
        if stdin is None:
            stdin = json.dumps({"session_id": "s", "transcript_path": str(self.transcript),
                                "cwd": str(self.cwd), "hook_event_name": "UserPromptSubmit", "prompt": "hi"})
        p = subprocess.run(["bash", str(METER)], input=stdin, capture_output=True, text=True,
                           env=env or self.env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, "")
        return p.stdout

    def warn(self, value):
        (self.perma / "runtime" / ".context-warn").write_text(value)

    def test_the_line_it_prints(self):
        self.write(user(), assistant("claude-opus-5-5", 640000), user())
        self.assertEqual(self.run_meter(),
                         "[perma] context 64% used (640k of 1M): at the next natural break, write back "
                         "to the stream, if this workspace has one, then ask the owner to /compact.\n")

    def test_the_main_thread_counts_not_a_sidechain_after_it(self):
        self.write(assistant("claude-opus-5-5", 700000), assistant("claude-haiku-4-5", 20000, sidechain=True),
                   user(sidechain=True))
        self.assertIn("context 70% used (700k of 1M)", self.run_meter())
        self.write(assistant("claude-opus-5-5", 100000), assistant("claude-opus-5-5", 900000, sidechain=True))
        self.assertEqual(self.run_meter(), "")

    def test_a_synthetic_message_is_skipped(self):
        self.write(assistant("claude-sonnet-5-5", 650000), assistant("<synthetic>", 0))
        self.assertIn("65% used", self.run_meter())

    def test_each_model_is_sized_by_its_window(self):
        cases = [  # (model, tokens used, expected text or "" for silence)
            ("claude-fable-5-2", 610000, "61% used (610k of 1M)"),
            ("claude-opus-5-5", 610000, "61% used (610k of 1M)"),
            ("claude-sonnet-5-5", 610000, "61% used (610k of 1M)"),
            ("claude-haiku-5-5", 610000, "61% used (610k of 1M)"),
            ("claude-opus-4-8", 610000, "61% used (610k of 1M)"),
            ("us.anthropic.claude-opus-4-7", 610000, "61% used (610k of 1M)"),
            ("claude-haiku-5-5", 150000, ""),                                  # 15% of 1M
            ("claude-haiku-4-5-20251001", 150000, "75% used (150k of 200k)"),
            ("claude-sonnet-4-5@20250929", 150000, "75% used (150k of 200k)"),
            ("claude-opus-4-6", 150000, "75% used (150k of 200k, or 1M if you chose [1m])"),  # not known
            ("claude-opus-4-6", 240000, ""),                                   # past 200k: it is [1m]
            ("claude-sonnet-4-6", 700000, "70% used (700k of 1M)"),
            ("claude-opus-4-6[1m]", 150000, ""),
        ]
        for model, used, want in cases:
            with self.subTest(model=model, used=used):
                self.write(assistant(model, used))
                got = self.run_meter()
                if want:
                    self.assertIn(want, got)
                else:
                    self.assertEqual(got, "")

    def settings(self, where, data):
        path = {"user": self.home / ".claude" / "settings.json",
                "project": self.project / ".claude" / "settings.json",
                "local": self.project / ".claude" / "settings.local.json"}[where]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data))

    def test_an_infinite_or_nan_window_falls_back_to_the_model_window(self):
        self.write(assistant("claude-opus-5-5", 700000))
        for raw in ('{"autoCompactWindow": Infinity}', '{"autoCompactWindow": NaN}', '{"autoCompactWindow": 1e400}'):
            self.settings("user", raw)
            self.assertIn("70% used (700k of 1M)", self.run_meter(), raw)
        (self.home / ".claude" / "settings.json").unlink()
        for raw in ("inf", "1e400", "nan"):
            self.assertIn("70% used (700k of 1M)",
                          self.run_meter(env=dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW=raw)), raw)

    def test_a_fifo_at_a_settings_path_does_not_hang_the_meter(self):
        self.write(assistant("claude-opus-5-5", 700000))
        fifo = self.project / ".claude" / "settings.json"
        fifo.parent.mkdir(parents=True, exist_ok=True)
        os.mkfifo(fifo)
        stdin = json.dumps({"session_id": "s", "transcript_path": str(self.transcript), "cwd": str(self.cwd)})
        p = subprocess.run(["bash", str(METER)], input=stdin, capture_output=True, text=True,
                           env=self.env, timeout=5)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertIn("70% used (700k of 1M)", p.stdout)

    def test_a_count_above_the_window_prints_nothing(self):
        self.write(assistant("claude-haiku-4-5", 350000))
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-opus-5-5", 1200000))
        self.assertEqual(self.run_meter(), "")

    def test_the_auto_compact_window_is_used_when_smaller(self):
        self.write(assistant("claude-opus-5-5", 245000))
        self.assertEqual(self.run_meter(), "")
        want = "81% used (245k of 300k, the auto-compact window)"
        for value in ("300000", "300k", "0.3M"):
            with self.subTest(env=value):
                self.assertIn(want, self.run_meter(env=dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW=value)))
        # "200" is 200 tokens, read as the 100k minimum; 245k is above that window, so nothing.
        self.assertEqual(self.run_meter(env=dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="200")), "")
        self.write(assistant("claude-opus-5-5", 90000))
        self.assertIn("90% used (90k of 100k, the auto-compact window)",
                      self.run_meter(env=dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="200")))
        self.write(assistant("claude-opus-5-5", 245000))
        for unusable in ("lots", "", "-1"):          # ignored: the model window applies
            with self.subTest(env=unusable):
                self.assertEqual(self.run_meter(env=dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW=unusable)), "")
        self.settings("user", {"autoCompactWindow": 300000})
        self.assertIn(want, self.run_meter())
        self.assertIn("61% used (245k of 400k", self.run_meter(env=dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="400k")))
        self.settings("user", {"autoCompactWindow": 300000, "modelSettings": {"claude-opus-5-5": {"autoCompactWindow": 350000}}})
        self.assertIn("70% used (245k of 350k", self.run_meter())
        self.settings("project", {"autoCompactWindow": 400000})
        self.assertIn("61% used (245k of 400k", self.run_meter())
        self.settings("local", {"modelSettings": {"claude-opus-5-5": {"autoCompactWindow": "auto"}}})
        self.assertEqual(self.run_meter(), "")
        self.settings("local", "{not json")           # unreadable: the next file down applies
        self.assertIn("61% used (245k of 400k", self.run_meter())
        self.settings("local", {"autoCompactWindow": "big"})
        self.assertEqual(self.run_meter(), "")

    def test_a_session_started_below_the_git_root_reads_the_local_file_there(self):
        # Docs: the local file sits at the repository root; the shared file is read from the start folder.
        env = dict(self.env, CLAUDE_PROJECT_DIR=str(self.cwd))
        self.write(assistant("claude-opus-5-5", 245000))
        self.settings("project", {"autoCompactWindow": 300000})
        self.assertEqual(self.run_meter(env=env), "")
        self.settings("local", {"autoCompactWindow": 300000})
        self.assertIn("81% used (245k of 300k", self.run_meter(env=env))

    def test_the_auto_compact_window_never_raises_the_model_window(self):
        self.write(assistant("claude-haiku-4-5", 150000))
        self.assertIn("75% used (150k of 200k)", self.run_meter(env=dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="500000")))

    def test_a_chosen_1m_variant_is_read_from_the_configured_model(self):
        self.write(assistant("claude-opus-4-6", 150000))
        self.assertEqual(self.run_meter(env=dict(self.env, ANTHROPIC_MODEL="claude-opus-4-6[1m]")), "")
        self.assertIn("75% used (150k of 200k):",
                      self.run_meter(env=dict(self.env, ANTHROPIC_MODEL="claude-opus-4-6")))
        self.assertEqual(self.run_meter(env=dict(self.env, ANTHROPIC_DEFAULT_OPUS_MODEL="claude-opus-4-6[1m]")), "")
        self.assertIn("or 1M if you chose [1m]", self.run_meter(env=dict(self.env, ANTHROPIC_MODEL="claude-opus-5-5")))
        self.settings("user", {"model": "claude-opus-4-6[1m]"})
        self.assertEqual(self.run_meter(), "")
        self.settings("local", {"model": "claude-opus-4-6"})
        self.assertIn("75% used (150k of 200k):", self.run_meter())
        self.write(assistant("claude-sonnet-4-6", 150000))
        self.assertIn("or 1M if you chose [1m]", self.run_meter())

    def test_one_m_context_switched_off_means_200k(self):
        self.write(assistant("claude-opus-5-5", 150000))
        self.assertEqual(self.run_meter(), "")
        self.assertIn("75% used (150k of 200k)",
                      self.run_meter(env=dict(self.env, CLAUDE_CODE_DISABLE_1M_CONTEXT="1")))

    def test_the_threshold_edge(self):
        # The default: 60% of the window or 250k, whichever comes first.
        self.write(assistant("claude-opus-5-5", 249999))
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-opus-5-5", 250000))
        self.assertIn("25% used (250k of 1M)", self.run_meter())
        self.write(assistant("claude-haiku-4-5", 119999))
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-haiku-4-5", 120000))
        self.assertIn("60% used (120k of 200k)", self.run_meter())
        # The two meet at a window of 416,667. A larger window never speaks earlier.
        first = []
        for acw in ("200k", "400k", "416k", "417k", "500k", "501k", "600k", "800k", "1M"):
            env = dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW=acw)
            lo, hi = 1, 1000000 if acw == "1M" else int(acw[:-1]) * 1000   # silent above the window
            while lo < hi:
                mid = (lo + hi) // 2
                self.write(assistant("claude-opus-5-5", mid))
                if self.run_meter(env=env):
                    hi = mid
                else:
                    lo = mid + 1
            first.append(lo)
        self.assertEqual(first, [120000, 240000, 249600, 250000, 250000, 250000, 250000, 250000, 250000])
        five_hundred = dict(self.env, CLAUDE_CODE_AUTO_COMPACT_WINDOW="500k")
        self.write(assistant("claude-opus-5-5", 249999))
        self.assertEqual(self.run_meter(env=five_hundred), "")
        self.write(assistant("claude-opus-5-5", 250000))
        self.assertIn("50% used (250k of 500k, the auto-compact window)", self.run_meter(env=five_hundred))

    def test_the_override_file(self):
        self.write(assistant("claude-opus-5-5", 450000))
        self.assertIn("45% used", self.run_meter())          # the default for 1M is 250k
        self.warn("50\n")
        self.assertEqual(self.run_meter(), "")
        self.warn("45\n")
        self.assertIn("45% used", self.run_meter())
        self.warn("\n  46  \n")
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-haiku-4-5", 100000))   # the file overrides the 200k default too
        self.assertIn("50% used (100k of 200k)", self.run_meter())
        self.write(assistant("claude-opus-5-5", 990000))
        self.warn("off\n")
        self.assertEqual(self.run_meter(), "")
        for bad in ("abc", "0", "101", "-5", "6O", "050"):   # ignored: the default 250k applies
            with self.subTest(bad=bad):
                self.warn(bad)
                self.write(assistant("claude-opus-5-5", 240000))
                self.assertEqual(self.run_meter(), "")
                self.write(assistant("claude-opus-5-5", 260000))
                self.assertIn("26% used", self.run_meter())

    def test_a_number_can_bring_the_reminder_earlier_than_the_default(self):
        self.warn("10")
        self.write(assistant("claude-opus-5-5", 99999))
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-opus-5-5", 100000))
        self.assertIn("10% used (100k of 1M)", self.run_meter())

    DRIFT_LINE = ("[perma] drift count 5 since this session's start or last compaction: recommend stopping. "
                  "At the next natural break, write back to the stream, if this workspace has one, then ask the owner to /compact.\n")

    def test_drift_at_5_prints_its_own_line(self):
        self.write(assistant("claude-opus-5-5", 100000, text="Checked again.\n[drift 5]\na self-contradiction"),
                   user(), assistant("claude-opus-5-5", 110000, text="later turn, no marker"), user())
        self.assertEqual(self.run_meter(), self.DRIFT_LINE)

    def test_drift_below_5_prints_nothing(self):
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 4]\nswitching to tested paths"))
        self.assertEqual(self.run_meter(), "")

    def test_the_latest_marker_wins(self):
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 5]"), user(),
                   assistant("claude-opus-5-5", 100000, text="[drift 4]\nthen\n[drift 3]"))
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 4]\nthen\n[drift 6]"))
        self.assertIn("drift count 6 since", self.run_meter())

    def test_only_a_main_thread_reply_line_counts(self):
        thinking = assistant("claude-opus-5-5", 100000)
        thinking["message"]["content"] = [{"type": "thinking", "thinking": "[drift 9]"}]
        for entries in ([assistant("claude-opus-5-5", 100000, text="the marker looks like `[drift 5]`")],
                        [assistant("claude-opus-5-5", 100000, text="not at a line start: [drift 5]")],
                        [assistant("claude-opus-5-5", 100000, text="[drift 5]", sidechain=True)],
                        [user("[drift 5]")],
                        [thinking]):
            with self.subTest(entries=entries):
                self.write(*entries)
                self.assertEqual(self.run_meter(), "")

    def test_a_formatted_marker_counts(self):
        for text in ("`[drift 5]`", "**[drift 5]**", "- [drift 5]", "   [drift 5]", "* [drift 5]", "1. [drift 5]",
                     "## [drift 5]", "_[drift 5]_", "- `[drift 5]`  ", "[Drift 5]", "[drift: 5]", "[drift5]",
                     "[drift 5/5]", "Checked.\r\n[drift 5]\r\n"):
            with self.subTest(text=text):
                self.write(assistant("claude-opus-5-5", 100000, text=text))
                self.assertEqual(self.run_meter(), self.DRIFT_LINE)

    def test_a_marker_in_a_fenced_block_or_a_quote_does_not_count(self):
        for text in ("Example:\n```\n[drift 5]\n```", "~~~text\n[drift 5]\n~~~", "  ```md\n  [drift 5]\n  ```",
                     "> [drift 5]", "The marker is [drift 5], written at a line start.",
                     # From the re-check: nested fences, and a fence line with an info string inside a fence.
                     "````md\n```\n[drift 5]\n```\n````", "```\n```python\n[drift 5]\n```",
                     "~~~~\n~~~\n[drift 5]\n~~~\n~~~~", "    [drift 5]"):
            with self.subTest(text=text):
                self.write(assistant("claude-opus-5-5", 100000, text=text))
                self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-opus-5-5", 100000, text="```\n[drift 9]\n```\n[drift 5]"))
        self.assertEqual(self.run_meter(), self.DRIFT_LINE)   # after the fence closes, a marker counts

    def test_a_line_with_other_words_is_not_a_marker(self):
        # The re-check's P2-1: an example in a bullet, a sentence, a link or a table must not count.
        for text in ("Fixed:\n- `[drift 5]` in inline code now counts", "[drift 5] is the marker I would write",
                     "[drift 5](https://example.com)", "[drift 5] | a table cell", "**[drift 5]** a wrong number",
                     "[drift 5] a self-contradiction"):
            with self.subTest(text=text):
                self.write(assistant("claude-opus-5-5", 100000, text=text))
                self.assertEqual(self.run_meter(), "")
        # A bulleted list of the rule's thresholds after a real 6 does not hide it.
        self.write(assistant("claude-opus-5-5", 100000,
                             text="[drift 6]\nThe thresholds:\n- `[drift 3]`: switch method\n- `[drift 5]`: stop"))
        self.assertIn("drift count 6 since", self.run_meter())

    def test_one_trailing_punctuation_mark_is_allowed(self):
        for text in ("[drift 5].", "**[drift 5]**.", "[drift 5]!", "`[drift 5]`:", "- [drift 5];"):
            with self.subTest(text=text):
                self.write(assistant("claude-opus-5-5", 100000, text=text))
                self.assertEqual(self.run_meter(), self.DRIFT_LINE)
        for text in ("[drift 5]..", "[drift 5]. Re-derived a count.", "[drift 5] — re-derived a count"):
            with self.subTest(text=text):
                self.write(assistant("claude-opus-5-5", 100000, text=text))
                self.assertEqual(self.run_meter(), "")

    def test_a_bullet_holding_only_a_marker_counts(self):
        # As the rule says: only a bullet with other words on it is a safe place for an example.
        self.write(assistant("claude-opus-5-5", 100000, text="- [drift 3]\n- [drift 5]"))
        self.assertEqual(self.run_meter(), self.DRIFT_LINE)

    def test_inline_triple_backticks_do_not_open_a_fence(self):
        self.write(assistant("claude-opus-5-5", 100000, text="```x``` is inline code\n[drift 5]"))
        self.assertEqual(self.run_meter(), self.DRIFT_LINE)

    def test_a_marker_far_behind_the_last_turn_is_found_and_a_boundary_still_stops_it(self):
        filler = assistant("claude-opus-5-5", 100000, text="z" * 4000)
        boundary = {"type": "system", "subtype": "compact_boundary", "isSidechain": False}
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 5]"), *([filler, user()] * 500))
        self.assertEqual(self.run_meter(), self.DRIFT_LINE)
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 5]"), *([filler, user()] * 250), boundary,
                   *([filler, user()] * 250))
        self.assertEqual(self.run_meter(), "")

    def test_a_compaction_starts_the_count_again(self):
        boundary = {"type": "system", "subtype": "compact_boundary", "isSidechain": False,
                    "content": "Conversation compacted", "compactMetadata": {"trigger": "manual"}}
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 7]"), boundary, user(),
                   assistant("claude-opus-5-5", 50000, text="fresh"))
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 7]"), boundary,
                   assistant("claude-opus-5-5", 50000, text="[drift 5]"))
        self.assertEqual(self.run_meter(), self.DRIFT_LINE)

    def test_drift_needs_no_known_model_and_comes_after_the_context_line(self):
        self.write(assistant("my-gateway-model", 240000, text="[drift 5]"))   # below the unknown-model 250k
        self.assertEqual(self.run_meter(), self.DRIFT_LINE)
        self.write(assistant("claude-opus-5-5", 640000, text="[drift 5]"))
        out = self.run_meter().splitlines(keepends=True)
        self.assertEqual(len(out), 2)
        self.assertIn("context 64% used", out[0])
        self.assertEqual(out[1], self.DRIFT_LINE)

    def test_off_silences_the_drift_line_too(self):
        self.write(assistant("claude-opus-5-5", 100000, text="[drift 8]"))
        self.warn("off")
        self.assertEqual(self.run_meter(), "")

    def test_an_unknown_model_is_warned_at_250k(self):
        # Review 2026-12-04, S-32: a model not in the table used to print nothing, so a new model family
        # ended the warning with no sign. Its window is not known, so the 250k ceiling is used.
        for model in ("my-gateway-model", "claude-haiku-9-9", "gpt-x"):
            with self.subTest(model=model):
                self.write(assistant(model, 249999))
                self.assertEqual(self.run_meter(), "")
                self.write(assistant(model, 250000))
                self.assertIn("so it warns from 250k)", self.run_meter())
                self.write(assistant(model, 990000))
                out = self.run_meter()
                self.assertIn(f"[perma] context 990k tokens used ({model}: this meter does not know its window", out)
                self.assertIn("ask the owner to /compact", out)
        self.warn("off")
        self.assertEqual(self.run_meter(), "")

    def test_an_unknown_model_ignores_a_number_in_the_override_file(self):
        # A percent needs a window, and that of this model is not known.
        for number in ("10", "90"):
            with self.subTest(number=number):
                self.warn(number)
                self.write(assistant("my-gateway-model", 249999))
                self.assertEqual(self.run_meter(), "")
                self.write(assistant("my-gateway-model", 250000))
                self.assertIn("so it warns from 250k)", self.run_meter())

    def test_after_a_compaction_the_old_count_is_not_used(self):
        boundary = {"type": "system", "subtype": "compact_boundary", "isSidechain": False,
                    "content": "Conversation compacted", "compactMetadata": {"trigger": "manual"}}
        self.write(assistant("claude-opus-5-5", 900000), boundary, user())
        self.assertEqual(self.run_meter(), "")
        self.write(assistant("claude-opus-5-5", 900000), boundary, assistant("claude-opus-5-5", 650000))
        self.assertIn("65% used", self.run_meter())

    def test_every_failure_is_silent(self):
        self.write(assistant("claude-opus-5-5", 900000))
        for stdin in ("", "not json", "[]", json.dumps({"session_id": "s"}),
                      json.dumps({"transcript_path": str(self.dir / "missing.jsonl")}),
                      json.dumps({"transcript_path": 42}), json.dumps({"transcript_path": str(self.dir)})):
            with self.subTest(stdin=stdin):
                self.assertEqual(self.run_meter(stdin=stdin), "")
        for garbled in (["{not json", "\x00\x01", ""],
                        [json.dumps({"type": "assistant", "isSidechain": False, "message": "x"})],
                        [json.dumps({"type": "assistant", "message": {"model": "claude-opus-5-5",
                                                                      "usage": {"input_tokens": "lots"}}})],
                        [json.dumps({"type": "assistant", "message": {"model": "claude-opus-5-5"}})]):
            with self.subTest(garbled=garbled):
                self.write(*garbled)
                self.assertEqual(self.run_meter(), "")
        self.transcript.write_bytes(b"\xff\xfe" * 1000)
        self.assertEqual(self.run_meter(), "")

    def test_garbled_lines_after_the_last_turn_do_not_hide_it(self):
        self.write(assistant("claude-opus-5-5", 650000), "{cut off mid-wri")
        self.assertIn("65% used", self.run_meter())

    def test_without_python3_it_prints_nothing(self):
        bin_dir = self.dir / "bin"
        bin_dir.mkdir()
        for tool in ("bash", "cat", "grep", "head", "tr"):
            os.symlink(shutil.which(tool), bin_dir / tool)
        self.write(assistant("claude-opus-5-5", 900000))
        self.assertEqual(self.run_meter(env=dict(self.env, PATH=str(bin_dir))), "")

    def test_a_turn_longer_than_one_read_chunk_is_still_found(self):
        self.write(assistant("claude-opus-5-5", 700000, text="x" * (3 << 20)), user())
        self.assertIn("70% used", self.run_meter())

    def test_a_20_mb_transcript_is_read_from_its_end_quickly(self):
        filler = json.dumps(user("y" * 4000))
        with open(self.transcript, "w") as f:
            f.write(json.dumps(assistant("claude-opus-5-5", 950000)) + "\n")   # far back: not reached
            for _ in range((20 << 20) // len(filler)):
                f.write(filler + "\n")
            f.write(json.dumps(assistant("claude-opus-5-5", 620000)) + "\n")
            f.write(json.dumps(assistant("claude-opus-5-5", 999000, sidechain=True)) + "\n")
            f.write(filler + "\n")
        self.assertGreater(self.transcript.stat().st_size, 20 << 20)
        start = time.monotonic()
        out = self.run_meter()
        took = time.monotonic() - start
        self.assertIn("62% used", out)
        self.assertLess(took, 2.0, f"took {took:.3f}s")
        # The bound: a last turn further back than 8 MB from the end is not searched for.
        with open(self.transcript, "w") as f:
            f.write(json.dumps(assistant("claude-opus-5-5", 950000)) + "\n")
            for _ in range((20 << 20) // len(filler)):
                f.write(filler + "\n")
        start = time.monotonic()
        self.assertEqual(self.run_meter(), "")
        took = time.monotonic() - start
        self.assertLess(took, 2.0, f"took {took:.3f}s")
        if os.environ.get("PERMA_TEST_TIMING"):
            print(f"\n  context-meter on a {self.transcript.stat().st_size >> 20} MB transcript, "
                  f"nothing in the last 8 MB: {took * 1000:.0f} ms")


class StatedDefault(unittest.TestCase):
    def test_each_text_that_states_the_default_gives_the_meters_own_figure(self):
        ceiling = re.search(r"^CEILING = (\d+)", METER.read_text(encoding="utf-8"), re.M)
        self.assertTrue(ceiling, "the meter has no CEILING")
        figure = f"{int(ceiling.group(1)) // 1000}k"
        for name, places in (("runtime/perma-help.sh", 1), ("runtime/claude-md-block.md", 1), ("README.md", 1),
                             ("QUICKSTART.md", 1), ("SPEC.md", 2), ("docs/TOOLS.md", 1)):
            with self.subTest(name):
                stated = re.findall(r"60% of the window or (\S+) tokens,\s+whichever comes first",
                                    (ROOT / name).read_text(encoding="utf-8"))
                self.assertEqual(stated, [figure] * places, "the default it states, once for each place")


if __name__ == "__main__":
    unittest.main()
