#!/usr/bin/env python3
"""The measure step for Permanence's work orders: each test's result, as one flat JSON file.
Usage: .team/measure-tests.py <out.json> runtime/tests/test_x.py .team/tests/test_y.py ...
Each key is "<module>.<Class>.<test>"; each value is "pass", "fail", "error" or "skip". A test with subTests that has
no result line of its own (unittest prints none after a failing subTest) takes the worst of its subTests' results:
error, then fail, then skip; its failure text holds each of its blocks. A file that is missing or fails to import gives
one key, "loader._FailedTest.<module>", with the value "error" (unittest reports the failed import as a test); a run
that reports no test line at all gives "<module>.load", "error". Writes the file and prints the counts.
Each "fail" or "error" key's failure text (unittest's traceback, its last TEXT_CHARS characters) goes in
failures.<out name without .json>.txt beside the out file; a run with none writes none, and removes an old one. The name
does not start with "moves.measured": the predicted-moves gate's close refuses a top-level file so named that is not a
measured file.
Taken from the bakehouse plugin's own measure step (tools/measure-tests.py, GPL-3.0, the same owner); the tests run
through .team/run-tests.sh, so each file gets its own HOME and stub scheduler tools."""
import json
import re
import subprocess
import sys
from pathlib import Path

TOP = Path(__file__).resolve().parent.parent
LINE = re.compile(r"^(test\w*) \((?:[\w.]+\.)?(\w+)\.(\w+)\.(\w+)\)(?:\n.*?)? \.\.\. (ok|FAIL|ERROR|skipped.*|expected failure|unexpected success)$",
                  re.M)
# a subTest's result is an indented second line, `  test_x (m.C.test_x) (i=1) ... FAIL` (` [msg]` for a
# message); a key LINE does not set takes the worst of its subTests' results
SUB = re.compile(r"^  (test\w*) \((?:[\w.]+\.)?(\w+)\.(\w+)\.(\w+)\)(?: \(.*?\)| \[.*?\])?(?:\n.*?)? \.\.\. "
                 r"(ok|FAIL|ERROR|skipped.*|expected failure|unexpected success)$", re.M)
WORST = ("error", "fail", "skip", "pass")
HEAD = re.compile(r"^(FAIL|ERROR): (test\w*) \((?:[\w.]+\.)?(\w+)\.(\w+)\.(\w+)\)(?: \(.*\)| \[.*\])?$", re.M)
SEPARATOR = re.compile(r"^(?:={70}|-{70})$", re.M)
TEXT_CHARS = 4000  # the end of a traceback holds the assertion; a longer text is cut at its start
STATUS = {"ok": "pass", "FAIL": "fail", "ERROR": "error", "expected failure": "pass", "unexpected success": "fail"}


def trim(text):
    text = text.strip()
    return text if len(text) <= TEXT_CHARS else "..." + text[-TEXT_CHARS:]


def failure_texts(stderr, out):
    """{key: its failure text} for each fail or error key in out, from unittest's report in stderr."""
    texts = {}
    for m in HEAD.finditer(stderr):
        key = f"{m.group(3)}.{m.group(4)}.{m.group(5)}"
        if out.get(key) not in ("fail", "error"):
            continue
        # the separator under the block's heading, and the test's docstring line above it when it has one 
        rest = re.sub(r"\A\n(?:[^\n]*\n)?-{70}\n", "", stderr[m.end():])
        end = SEPARATOR.search(rest)
        block = (rest[:end.start()] if end else rest).strip()
        texts[key] = f"{texts[key]}\n\n{block}" if key in texts else block  # each subTest's block, not the last only
    texts = {k: trim(v) for k, v in texts.items()}
    for key, v in out.items():
        if v in ("fail", "error") and key not in texts:
            texts[key] = trim(stderr)  # no report block for it (a run with no test line): the run's own text
    return texts


def measure(path, texts=None):
    p = subprocess.run(["bash", str(TOP / ".team" / "run-tests.sh"), "-v", path], capture_output=True, text=True)
    out, module = {}, Path(path).stem
    for m in LINE.finditer(p.stderr):
        out[f"{m.group(2)}.{m.group(3)}.{m.group(4)}"] = STATUS.get(m.group(5), "skip")
    subs = {}
    for m in SUB.finditer(p.stderr):
        key = f"{m.group(2)}.{m.group(3)}.{m.group(4)}"
        subs[key] = min(subs.get(key, "pass"), STATUS.get(m.group(5), "skip"), key=WORST.index)
    for key, v in subs.items():
        out.setdefault(key, v)
    if not out:
        out[f"{module}.load"] = "error"
    if texts is not None:
        texts.update(failure_texts(p.stderr, out))
    return out


def main(argv):
    if len(argv) < 2:
        sys.exit("measure-tests: give <out.json> and one or more test files")
    result, texts = {}, {}
    for f in {Path(f).resolve(): f for f in argv[1:]}.values():  # a file named twice is measured once
        found = measure(f, texts)
        shared = sorted(found.keys() & result.keys())
        if shared:  # two files of one name, in the two test folders: one result would hide the other
            sys.exit(f"measure-tests: {f}: another file already gave a result for {shared[0]}")
        result.update(found)
    Path(argv[0]).write_text(json.dumps(dict(sorted(result.items())), indent=1) + "\n")
    side = Path(argv[0]).with_name(f"failures.{Path(argv[0]).stem}.txt")
    if texts:
        side.write_text("".join(f"== {k}: {result[k]}\n{t}\n\n" for k, t in sorted(texts.items())))
    elif side.exists():
        side.unlink()
    counts = {v: list(result.values()).count(v) for v in sorted(set(result.values()))}
    print(f"measure-tests: {len(result)} tests: " + ", ".join(f"{n} {v}" for v, n in counts.items()))


if __name__ == "__main__":
    main(sys.argv[1:])
