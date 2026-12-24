# Synthesis: merge the two passes of the whole-repo review of Permanence's machinery

You are a fresh-context reviewer. You did not write either pass. Apply the merge contract below.

```
TARGET:    <run>/04-pass1-output.md + <run>/05-pass2-output.md + the reviewed files
           (runtime/, .githooks/, .github/workflows/ in the clone at <repo>, commit 5e5ccdf)
TASK:      Merge the two reviews into one findings table.
DEDUPE:    Key = (artifact, symptom, root-cause-class). Two findings about the same artifact
           with the same root cause merge into one.
SEVERITY:  Start each merged finding at the higher of the two passes' severities.
           Move it down or up only after checking the evidence yourself. State the reason in one line.
CONFLICTS: If the passes contradict each other, prefer the stronger evidence.
           A reproduction beats a citation.
VERIFY:    Read the reviewed files. Spot-check every factual claim you build on.
           Label anything you did not check a lead (INFERENCE). If your check refutes
           a claim a pass actually ran, suspect your check first.
ORIGIN:    Cite which pass originated each finding (Pass 1, Pass 2, or both).
           Include a finding from only one pass as-is. Hold back any finding traceable
           to neither pass and list it separately for the human.
PATTERNS:  Name at most 3 systemic patterns (one cause behind several findings).
           List the findings each one explains.
STRUCTURE: BLUF, then findings by severity, then patterns, then held-back items
```

Severity is the Axis scale: P0 critical (data loss, security hole, outage, harmful guidance), P1 high
(wrong behaviour or misleading content), P2 medium, P3 low, info.

The owner will choose fixes one finding at a time, so make each merged finding stand alone: ID,
severity, title, where (`file:line`), what happens and when, the evidence (and whether you re-checked
it), origin, and the smallest fix. Number the merged findings S-1, S-2, ... in severity order. End with
a short "suggested order" list: which findings to fix first and which can wait or be dropped, with a
one-line reason each.

Compare with the last review. After the merge, and only then, read
`<repo>/.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/06-synthesis.md` (33 findings,
S-1 to S-33). For each merged finding of yours, say whether it is NEW, a RETURN of one of those (name
its old ID: the fix did not hold or was not complete), or one that the owner chose to leave (the old
synthesis and `CHANGELOG.md` say which). Add a section "Removal residue": one line for each of the five
removed features (the events system, programme groups, `/perma-orchestrate`, the Cursor binding,
`CONTENTS.md`), saying what the passes found left behind, or that both searched and found nothing.

Safety rules: never run `install.sh`, `update.sh`, `migrate-from-brain.sh`, `shutdown-nudge.sh`, a
binding's `wire` script or the functions in `schedule-task.sh`, not even on a scratch copy: where a
finding rests on such a run, judge it from the pass's recorded output and the code, and say so. The
one exception is the repo's own test suite, unchanged, from a copy of `<repo>` in your scratch folder
with the stub tools first on PATH (<stubs>). Otherwise read and test only; you may re-run any other
reproduction on a copy in your scratch folder (<scratch>) with the stub tools first on PATH. Never
edit a file in `<repo>`, commit or push. Never read the owner's real Permanence (~/permanence/),
~/.claude/, shell history or memory files. In your output, use repo-relative paths only, never an
absolute home path, and name no person, company or project other than Permanence.

Write your synthesis to: `<run>/06-synthesis.md`. Your final reply to the caller: the file's path,
the merged counts by severity, any Andon items, and the top 5 findings in one line each.
