# Axis runs

One folder per protocol run, named `<YYYY-MM-DD>-<subject>-<protocol>`.

Each run keeps its prompts *and* its raw outputs, so a reader can judge the findings against
the exact instructions that produced them. The prompts are committed before the agents run;
the outputs are whatever came back, unedited.

## File convention

| File | What it is |
|---|---|
| `00-contract.md` | The Axis Contract for the run — axes, target, structure, evidence rule, stop condition |
| `01-pass1-prompt.md` | Pass 1 (analytical) instructions |
| `02-pass2-prompt.md` | Pass 2 (adversarial) instructions |
| `03-synthesis-prompt.md` | Merge instructions |
| `04-pass1-output.md` | Pass 1 result, verbatim |
| `05-pass2-output.md` | Pass 2 result, verbatim |
| `06-synthesis.md` | Merged, deduplicated, severity-ordered findings |

## Isolation rule

Each of the three agents runs in a **fresh context**. Pass 2 never sees Pass 1. That isolation is
what makes the convergence rate meaningful: when both passes independently reach the same finding,
it is genuine agreement rather than an echo.

The synthesis agent reads the two pass outputs and never a prior synthesis. From Axis v2.3.0's
merge contract (runs from 2026-12-04 on), it also reads the reviewed artefacts, to spot-check every
factual claim it builds on and to settle conflicts between the passes; it labels anything it did
not check. This does not weaken the convergence rate: each merged finding still records which pass
found it, and the synthesis lists anything found by neither pass separately. Runs before
2026-12-04 used the older rule: the synthesis read only the two pass outputs.

## Where runs live

Since 2026-12-04 this folder is `.claude/axis/runs/`; before that it was `axis/runs/`. The prompts
and outputs of earlier runs are kept as they were given, so they still name the old path.
