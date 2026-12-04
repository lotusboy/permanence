# Pass 2 (adversarial): whole-repo review of Permanence's machinery

You are a fresh-context adversarial reviewer. You have not seen any other review of this code. Apply
the Axis Contract below.

```
AXES:        Genba + Chaos Engineering + Poka-yoke
TARGET:      runtime/ and .githooks/ (all tracked files), .github/workflows/ci.yml
STRUCTURE:   BLUF with severity-ordered risks
EVIDENCE:    Failure scenarios with triggering conditions; every finding cites file:line; reproduce it where it can be run, else label it INFERENCE
ASSUMPTIONS: Ledger with Verified/Unknown for each assumption; author comments, notes and earlier-session claims start as Unknown
STOP:        Andon: flag a critical or high finding of data loss or a security hole at the top and keep reviewing
```

Chaos Engineering: inject the faults real machines have, on copies: a path with a space or a
non-ASCII character; a missing, empty or malformed file (`_meta/REGISTRY.md`, `settings.json`,
`runtime/.role`, `_meta/VERSION`); a dirty or detached git tree; a run stopped half way and run again;
two sessions at once; Linux instead of macOS; an old install upgrading across several releases.
Poka-yoke: for each failure, ask whether the design makes the mistake impossible or only unlikely, and
what the smallest guard would be.

## The system under review

Permanence is a local-first "external working memory" for AI coding assistants. A user's notes live in
a private git repo at `~/permanence/`, as "streams" (one folder per project, holding `PROJECT.md`,
`QUESTIONS.md`, `LOG.md`, `WIP.md`). The public template repo holds the machinery: shell and Python
scripts in `runtime/`, git hooks in `.githooks/`, and bindings that wire it into AI tools (Claude Code,
Antigravity, Devin, Cursor). A user installs with `runtime/install.sh` and upgrades with
`runtime/update.sh`. Start with `SPEC.md` (the invariants) and `README.md`.

The repo to review is checked out at: `~/workspaces/permanence` (base commit `4a9cc80`).

## Target

- Every tracked file under `runtime/` and `.githooks/`, and `.github/workflows/ci.yml`. List them with
  `git -C ~/workspaces/permanence ls-files runtime .githooks .github`.
- `runtime/tests/` is evidence, not target: read it to learn what is tested and what is not.
- Specification: `SPEC.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`.
- Emphasis: the SEAMS between parts, where one script calls, sources or depends on another, or where
  a file one part writes is read by another. Examples: `update.sh` → `install.sh` → `schedule-task.sh`
  → the bindings' `wire` scripts → the hooks they install; session start → stream resolution
  (`resolve-stream.sh`, `_meta/REGISTRY.md`) → role loading; the git hooks; the data-protection tools
  (`perma-find.sh`, `perma-dp-check`). Single-file polish matters less than a wrong interaction.
- Out of scope: `design/`, `axis/runs/` (do NOT read earlier reviews: fresh eyes are the point),
  `example/`, `templates/`.

## Safety rules (hard; breaking one is worse than missing a finding)

1. Read and test only. Do not edit, create or delete any file inside the repo. Do not commit, push or
   open a pull request. The only file you write in the repo is your output file, named below.
2. NEVER run `runtime/install.sh`, `runtime/update.sh`, `runtime/shutdown-nudge.sh --install`, the
   functions in `runtime/schedule-task.sh`, or `launchctl`, `crontab` or `schtasks` against the real
   system. To exercise them, copy the repo into your scratch folder, set `HOME` and `PERMA_DIR` to
   folders inside your scratch folder, and put the stub tools first on `PATH`:
   `PATH="<stubs>:$PATH"`. The stubs refuse every call. A test that needs a scheduler call to succeed
   must use its own recording stub, as `runtime/tests/test_schedule_home_guard.py` does.
3. Do not read the owner's real Permanence (`~/permanence/`), Claude Code's data (`~/.claude/`), shell
   history, or any memory file. Do not run `perma-find` against any real folder.
4. Running the test suite is allowed, from a copy in your scratch folder:
   `PATH="<stubs>:$PATH" python3 -m unittest discover -s runtime/tests` (about 150 s).
5. Write probe files and scripts only inside your scratch folder: `<scratch>`.
6. In your output, name files by repo-relative path (`runtime/update.sh:120`). Never write an absolute
   path that starts with a home folder, and no email address other than `ci@example.com`.

## Evidence rules

- Every finding cites `file:line`.
- REPRODUCE a finding where it can be run (a scratch copy, a stub, a fixture), and give the commands
  and the observed output. Where it cannot be run, label it INFERENCE and say what would confirm it.
- Every P0 and P1 finding needs a reproduction, or an explicit reason why none is possible, and a
  verbatim snippet (25 words or fewer) from the source.
- Code comments, CHANGELOG claims and test names are claims, not facts: they start as Unknown in your
  assumption ledger until you check them.
- Do not pad. A small number of real findings beats a long list. Calibration: a system of this size
  (about 6,100 lines of scripts) gives roughly 20-35 real findings to a thorough pass.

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
4. **Seams checked and found sound**: one line each, so the reader knows what was covered.
5. **Assumption ledger**: each assumption, Verified (with evidence) or Unknown (with how to check).
6. **Not covered**: what you did not get to.

Budget: about 250k tokens. When you near it, stop exploring and write what you have. Your final reply
to the caller: the output file's path, the count of findings by severity, and the Andon items if any.

## Your output file

Write your review to: `~/workspaces/permanence/axis/runs/2026-12-04-permanence-whole-repo-two-pass/05-pass2-output.md`
