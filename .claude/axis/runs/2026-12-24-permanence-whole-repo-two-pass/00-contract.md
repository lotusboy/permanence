# Run contract: second whole-repo Two-Pass review of Permanence's machinery

Date: 2026-12-24. Base commit: `5e5ccdf` (main, release `v1.17.19`). Method: Axis Engineering
Two-Pass (v2 handle set), skill v2.3.0. Asked for by the owner.

## Why this review

The last whole-repo review read commit `4a9cc80` on 2026-12-04
(`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`). Since then 16 releases (`v1.17.4`
to `v1.17.19`) changed 67 files under `runtime/` and `.githooks/` (+2,507 / -1,243 lines). They
fixed that review's findings and removed five features: the events system, programme groups,
`/perma-orchestrate`, the Cursor binding, and `CONTENTS.md` with its command and hook. Each change
was reviewed on its own diff. Nobody has read the result as a whole.

Two questions matter most:

1. What did the five removals leave behind, in the code, the docs, the tests and on an install
   that upgrades across them?
2. Is the fix code sound, read together and at its seams?

## Scope

- **Target:** every tracked file under `runtime/` and `.githooks/`, and both workflows in
  `.github/workflows/` (94 files with `.github/`). `runtime/tests/` (38 files) is evidence, not
  target: read it to learn what is tested.
- **Specification:** `SPEC.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md` and `docs/`. A
  statement there that the code contradicts is a finding.
- **Emphasis:** the seams between parts, as on 2026-12-04, and the two questions above.
- **Out of scope:** `design/`, `.claude/` (the passes do not read earlier reviews, for fresh eyes),
  `example/`, `templates/`, and every owner's real data.

## Passes

| Step | Prompt | Output | Model |
|---|---|---|---|
| Pass 1, analytical | `01-pass1-prompt.md` | `04-pass1-output.md` | Fable 5.2 |
| Pass 2, adversarial | `02-pass2-prompt.md` | `05-pass2-output.md` | Fable 5.2 |
| Synthesis | `03-synthesis-prompt.md` | `06-synthesis.md` | Fable 5.2 |

The two passes run in separate agents at the same time. Neither sees the other's output. The
synthesis runs after both, in a fresh agent. It merges the passes first. Only then does it read the
2026-12-04 synthesis, to mark each finding as new, a return of an old one, or one the owner chose
to leave.

The agents read a clone of the repo at `5e5ccdf` in a scratch folder, with no remote, so work on
other branches does not change what they read.

## Safety rules (every agent)

- Read and test only. No agent edits a tracked file, commits, pushes or opens a pull request.
- No agent runs `install.sh`, `update.sh`, `migrate-from-brain.sh`, `shutdown-nudge.sh`, a
  binding's `wire` script, `schedule-task.sh`'s functions, or `launchctl`, `crontab` or `schtasks`:
  not for real and not on a scratch copy. This is stricter than the 2026-12-04 passes, whose
  prompts allowed a scratch copy (see that run's "Deviation during the run").
- One exception: an agent may run the repo's own test suite, unchanged, from a scratch copy, with
  stub scheduler tools first on `PATH`. The suite runs the installer and the upgrade script under
  its own scratch `HOME`. A finding that would need any other run of those scripts is labelled
  INFERENCE.
- No agent reads the owner's real Permanence, Claude Code's own data, shell history or memory files.
- Outputs name files by repo-relative path, never write an absolute home path, and name no person,
  company or project other than Permanence.

Paths are written as `<repo>` (the clone), `<scratch>` (the agent's scratch folder), `<stubs>` (the
stub tools) and `<run>` (this folder) in the saved prompts; the agents are given the real paths.

The prompts are committed before the agents run, as `.claude/axis/runs/README.md` asks.

## Severity

The Axis scale: P0 critical (data loss, security hole, outage, harmful guidance), P1 high (wrong
behaviour or misleading content), P2 medium, P3 low, info.

## After the review

The synthesis is a ranked list. Nothing is fixed until the owner chooses, one finding at a time.
