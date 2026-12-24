# Pass 2 (adversarial): whole-repo review of Permanence's machinery

You are a fresh-context adversarial reviewer. You have not seen any other review of this code. Apply
the Axis Contract below.

```
AXES:        Genba + Chaos Engineering + Poka-yoke
TARGET:      runtime/ and .githooks/ (all tracked files), .github/workflows/
STRUCTURE:   BLUF with severity-ordered risks
EVIDENCE:    Failure scenarios with triggering conditions; every finding cites file:line; reproduce it where it can be run, else label it INFERENCE
ASSUMPTIONS: Ledger with Verified/Unknown for each assumption; author comments, notes and earlier-session claims start as Unknown
STOP:        Andon: flag a critical or high finding of data loss or a security hole at the top and keep reviewing
```

Chaos Engineering: inject the faults real machines have, on copies, where the safety rules allow: a
path with a space or a non-ASCII character; a missing, empty or malformed file (`_meta/REGISTRY.md`,
`settings.json`, `runtime/.role`, `_meta/VERSION`); a dirty or detached git tree; a run stopped half
way and run again; two sessions at once; Linux instead of macOS; an old install that still holds a
removed feature's files and upgrades across several releases. Poka-yoke: for each failure, ask whether
the design makes the mistake impossible or only unlikely, and what the smallest guard would be.

## The system under review

Permanence is a local-first "external working memory" for AI coding assistants. A user's notes live in
a private git repo at `~/permanence/`, as "streams" (one folder per project, holding `PROJECT.md`,
`QUESTIONS.md`, `LOG.md`, `WIP.md`). The public template repo holds the machinery: shell and Python
scripts in `runtime/`, git hooks in `.githooks/`, and bindings that wire it into AI tools (Claude Code,
Antigravity, Devin). A user installs with `runtime/install.sh` and upgrades with `runtime/update.sh`.
Start with `SPEC.md` (the invariants) and `README.md`.

The repo to review is a clone at `<repo>`, at commit `5e5ccdf` (release `v1.17.19`), with no remote.

## What changed since the last whole-repo review

The last whole-repo review read commit `4a9cc80` on 2026-12-04. Since then 16 releases (`v1.17.4` to
`v1.17.19`) changed 67 files under `runtime/` and `.githooks/` (+2,507 / -1,243 lines). They did two
kinds of thing:

- fixed that review's findings, one small change at a time;
- removed five features: the events system (`/perma-emit` and its outbox), programme groups
  (`_meta/GROUPS.md`), `/perma-orchestrate`, the Cursor binding, and `CONTENTS.md` with
  `/perma-contents` and its post-commit hook.

`git log v1.17.3..5e5ccdf` and `CHANGELOG.md` give the detail. Two questions matter most this time:

1. **What did the removals leave behind?** A reference to a removed thing in code, a doc, a test, a
   command file, the installer's wiring or the help text. An install that still has a removed thing
   on disk (an old hook entry, an old command file, an old data file) and upgrades across the
   removal: is it cleaned up, left harmless, or left broken?
2. **Is the fix code itself sound?** Each fix was reviewed on its own diff. Nobody has read the fixes
   together, or the seams they touch.

## Target

- Every tracked file under `runtime/` and `.githooks/`, and both workflows in `.github/workflows/`.
  List them with `git -C <repo> ls-files runtime .githooks .github`.
- `runtime/tests/` is evidence, not target: read it to learn what is tested and what is not.
- Specification: `SPEC.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md` and `docs/`. A statement
  there that the code contradicts is a finding: cite both sides.
- Emphasis: the SEAMS between parts, where one script calls, sources or depends on another, or where
  a file one part writes is read by another. Examples: `update.sh` → `install.sh` → `schedule-task.sh`
  → the bindings' `wire` scripts → the hooks they install; session start → stream resolution
  (`resolve-stream.sh`, `_meta/REGISTRY.md`) → role loading; the git hooks; the data-protection tools
  (`perma-find.sh`, `perma-dp-check.sh`). Single-file polish matters less than a wrong interaction.
- Out of scope: `design/`, `.claude/` (do NOT read earlier reviews: fresh eyes are the point),
  `example/`, `templates/`.

## Safety rules (hard; breaking one is worse than missing a finding)

1. Read and test only. Do not edit, create or delete any file inside `<repo>`. Do not commit, push or
   open a pull request. The only file you write outside your scratch folder is your output file,
   named below.
2. NEVER run `runtime/install.sh`, `runtime/update.sh`, `runtime/migrate-from-brain.sh`,
   `runtime/shutdown-nudge.sh`, the functions in `runtime/schedule-task.sh`, a binding's `wire`
   script, or `launchctl`, `crontab` or `schtasks`. Not for real, and NOT on a scratch copy either,
   whatever `HOME` or `PERMA_DIR` is set to. Where a finding would need such a run, judge it from the
   code and from the existing tests, label it INFERENCE, and say what run would confirm it.
3. The one exception to rule 2: you may run the repo's own test suite, unchanged, from a copy of
   `<repo>` inside your scratch folder, with the stub tools first on `PATH`:
   `PATH="<stubs>:$PATH" python3 -m unittest discover -s runtime/tests` (about 210 s), or one test
   file the same way. The suite sets its own scratch `HOME`. Do not write a new test that runs the
   scripts in rule 2.
4. Any other script may be run on a copy in your scratch folder, with `HOME` and `PERMA_DIR` set to
   folders inside your scratch folder and `PATH="<stubs>:$PATH"`. The stubs refuse every call.
5. Do not read the owner's real Permanence (`~/permanence/`), Claude Code's data (`~/.claude/`), shell
   history, or any memory file. Do not run `perma-find` against any real folder.
6. Write probe files and scripts only inside your scratch folder: `<scratch>`.
7. In your output, name files by repo-relative path (`runtime/update.sh:120`). Never write an absolute
   path that starts with a home folder, no email address other than `ci@example.com`, and no name of
   a person, a company or a project other than Permanence.

## Evidence rules

- Every finding cites `file:line`.
- REPRODUCE a finding where the safety rules let it be run (a scratch copy, a stub, a fixture), and
  give the commands and the observed output. Where it cannot be run, label it INFERENCE and say what
  would confirm it.
- Every P0 and P1 finding needs a reproduction, or an explicit reason why none is possible, and a
  verbatim snippet (25 words or fewer) from the source.
- Code comments, CHANGELOG claims and test names are claims, not facts: they start as Unknown in your
  assumption ledger until you check them.
- A claim that something is absent ("nothing reads X") needs the search you ran and a control search
  that shows the same pattern can match.
- Do not pad. A small number of real findings beats a long list. Calibration: a system of this size
  (about 6,700 lines under `runtime/` and `.githooks/`, tests apart) that was reviewed and fixed three
  weeks ago gives roughly 10-25 real findings to a thorough pass.

## Severity (Axis scale)

P0 critical: data loss, a security hole, an outage, or guidance that would cause harm.
P1 high: wrong behaviour or misleading content; fix before it ships.
P2 medium: should be fixed; does not mislead. P3 low: polish. info: a note, not a defect.

ANDON: flag any P0, or a P1 of data loss or a security hole, at the very top of your output, and keep
reviewing.

## Output format

Write one Markdown file at the path named below. Sections:

1. **Bottom line** (5-10 lines): the verdict and the 3 most important findings.
2. **Andon** (only if any).
3. **Findings**, highest severity first. Each one:
   - `ID` (P1-1, P2-3, ...), severity, one-line title;
   - Where: `file:line` (and the other side of the seam, if it is a seam);
   - What happens: the failure, with its triggering conditions;
   - Evidence: the reproduction (commands and output, trimmed), or INFERENCE and how to confirm;
   - Fix: the smallest change that would close it, in one or two lines.
4. **Removal residue**: for each of the five removed features, what you searched for and what is left.
5. **Seams checked and found sound**: one line each, so the reader knows what was covered.
6. **Assumption ledger**: each assumption, Verified (with evidence) or Unknown (with how to check).
7. **Not covered**: what you did not get to.

Budget: about 250k tokens. When you near it, stop exploring and write what you have. Your final reply
to the caller: the output file's path, the count of findings by severity, and the Andon items if any.

## Your output file

Write your review to: `<run>/05-pass2-output.md`
