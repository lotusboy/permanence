# Run contract: whole-repo Two-Pass review of Permanence's machinery

Date: 2026-12-04. Base commit: `4a9cc80` (main). Method: Axis Engineering Two-Pass (v2 handle set),
skill v2.3.0. Asked for by the owner.

## Why this review

The last whole-repo review was on 2026-08-30 and 2026-08-31 (`axis/runs/2026-08-30-*`,
`axis/runs/2026-08-31-*`). Since then `runtime/` and `.githooks/` changed in 80 files (+9,398 / -750
lines). Each release was reviewed, but each review read its own diff. The interactions between parts
were not reviewed as a whole. A defect at one such seam (upgrade runs install, install runs the
scheduler, the scheduler's guard looked under `HOME`) was found on 2026-12-01 and fixed only in v1.17.3.

## Scope

- **Target:** every tracked file under `runtime/` and `.githooks/`, and `.github/workflows/ci.yml`
  (68 files). `runtime/tests/` (19 files) is evidence, not target: read it to learn what is tested.
- **Specification:** `SPEC.md` (the invariants), `README.md`, `QUICKSTART.md`, `CHANGELOG.md`.
- **Emphasis:** the seams between parts, for example: upgrade → install → scheduling → hooks;
  session start → stream resolution → role loading; the git hooks; the data-protection tools.
- **Out of scope:** `design/`, `axis/runs/` (earlier reviews are not read, for fresh eyes),
  `example/`, `templates/`, and every owner's real data.

## Passes

| Step | Prompt | Output | Model |
|---|---|---|---|
| Pass 1, analytical | `01-pass1-prompt.md` | `04-pass1-output.md` | Fable 5.2, high effort |
| Pass 2, adversarial | `02-pass2-prompt.md` | `05-pass2-output.md` | Fable 5.2, high effort |
| Synthesis | `03-synthesis-prompt.md` | `06-synthesis.md` | Fable 5.2, high effort |

The two passes run in separate agents at the same time. Neither sees the other's output. The
synthesis runs after both, in a fresh agent.

## Safety rules (every agent)

- Read and test only. No agent edits a tracked file, commits, pushes or opens a pull request.
- No agent runs `install.sh`, `update.sh`, `schedule-task.sh`'s functions, or `launchctl`, `crontab`
  or `schtasks` for real. Any run that could reach a scheduler has stub tools first on `PATH`.
- No agent reads the owner's real Permanence, Claude Code's own data, shell history or memory files.
  Tests and probes run on copies in the agent's own scratch folder, with a scratch `HOME`.
- Outputs name files by repo-relative path and never write an absolute home path.

Paths to the scratch folder and the stub tools are written as `<scratch>` in the saved prompts; the
agents were given the real paths.

## Deviation during the run

The pass prompts were inconsistent. The short brief said never to run the installer or the upgrade
script; safety rule 2 in the prompt files allowed both on a scratch copy with a scratch `HOME`,
`PERMA_DIR` and stub scheduler tools. Both passes followed rule 2 and ran scratch copies of
`update.sh --apply` (which runs `install.sh`); Pass 2 also ran `migrate-from-brain.sh` once on a copy.
A later direct run of `install.sh` was refused by the permission system in each pass. Afterwards,
every real file the installer writes was checked by modification time: none changed after the run
started, and the nightly job's file still runs from the owner's own Permanence. The synthesis prompt
forbids these scripts even on a copy.

Two more departures from `axis/runs/README.md` as it stood when the run started:

- The synthesis read the reviewed files, as Axis v2.3.0's merge contract says ("Read the reviewed
  files. Spot-check every factual claim"), to re-check evidence and settle conflicts. The README
  then said it reads only the two pass outputs. The README was updated in the same pull request.
- The prompts were committed together with the outputs, after the run, not before the agents ran.
  They are the prompts the agents were given, apart from the placeholder paths.

## Severity

The Axis scale: P0 critical (data loss, security hole, outage, harmful guidance), P1 high (wrong
behaviour or misleading content), P2 medium, P3 low, info.

## After the review

The synthesis is a ranked list. Nothing is fixed until the owner chooses, one finding at a time.
