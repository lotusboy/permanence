# Synthesis: second whole-repo Two-Pass review of Permanence's machinery

Base commit `5e5ccdf` (release `v1.17.19`). Written 2026-12-24 by a fresh agent that wrote neither pass.
Inputs: `04-pass1-output.md` (16 findings), `05-pass2-output.md` (20 findings), and the reviewed files
(`runtime/`, `.githooks/`, `.github/workflows/`) in a clone at that commit. Paths are repo-relative.

## 1. Bottom line

**Verdict.** The common path is in good order. Nothing is P0. Two findings are P1. One of them is an
Andon item (data loss). The defects sit in two places: where a fix reached one file and not its
sibling, and where a safety check looks at git while the action works on the disk.

**Merged counts.** 29 findings: **0 P0, 2 P1, 9 P2, 15 P3, 3 info.**

- 9 findings were found by both passes.
- 7 came from Pass 1 only.
- 13 came from Pass 2 only.
- 2 further items come from neither pass. They are held back in section 5. They are not in the counts.

Both counts were made twice. Count one: the list in section 2. Count two: 36 pass findings, plus 2
because two Pass 2 findings were each split in two, minus 9 merged pairs, gives 29.

**Andon (stop-and-look) item.**

- **S-1, data loss. Confirmed by my own re-run.** `/perma-unregister` checks `git status`, tells the
  owner "its history stays in git", and then runs `rm -rf <stream>/`. For a stream folder that is a
  symbolic link, or a stream that is its own git repository, git holds only a pointer. The check
  passes. The notes are deleted for good. I ran both cases on a scratch folder with `ln`, `git` and
  `rm` only, never the real command and never real data. Both lost the notes.

**Compared with the review of 2026-12-04 (33 findings).** Of the 29 findings here: **24 are NEW, 3 are
a RETURN, 2 were left by the owner's choice.** Section 6 lists each one.

**The first thing to fix is S-1.** It is a text change to one command file, about 30 minutes with a
test.

**The repo's own test suite passes.** I ran it unchanged from a `git clone` copy in my scratch folder,
with the refusing stub tools first on `PATH` and a scratch `HOME`: 322 tests, 1 skipped, `OK`, exit 0,
198 seconds. Both passes recorded the same result.

### How to read each finding

Every finding says how far it was checked. Three words are used:

- **Re-run** means I ran the reproduction myself, on a copy in my scratch folder.
- **Read** means I read the code and the pass's recorded output and they agree. I did not run it.
  My rules forbid running `install.sh`, `update.sh`, `shutdown-nudge.sh`, a binding's `wire` script
  and the functions in `schedule-task.sh`, even on a copy. Every finding that rests on such a run is
  judged from the code and the pass's record, and says so.
- **INFERENCE** means nobody ran it. It is a lead. Each one names the check that would settle it.

Time estimates are mine. Each includes writing a test. They are estimates, not measurements.

### Where the passes disagreed, and how it was settled

1. **Andon.** Pass 1 said "none". Pass 2 reported one (S-1). The passes do not contradict each other
   on evidence: Pass 1 read the command file and did not report this case. Pass 2 reproduced it. I
   re-ran it. It stands.
2. **The registry and session seam.** Pass 1 listed "session start → `resolve-stream.sh` → role
   loading" as sound. Pass 2 reproduced three faults in it (S-5, S-6, S-15). I re-ran all three. A
   reproduction beats a reading, so Pass 2's result is used.
3. **The pre-push address match.** Pass 1 read the normaliser and said it holds for the common
   forms, with one gap (an `ssh://` address with a port). Pass 2 ran pushes that passed unchecked.
   Both are true. They are merged in S-13.
4. **Severity.** The passes differed on one finding only. The skill folder left behind (S-12) was P3
   in Pass 1 and part of a P2 in Pass 2. It starts at P2 and I moved it down to P3. The reason is in
   the finding. No other rating was changed.

### Method and limits

- I read every file a finding cites. I re-ran every reproduction my rules allow. The scripts are in
  my scratch folder, not in the repo.
- I did not run `install.sh`, `update.sh`, `shutdown-nudge.sh`, a `wire` script or the scheduler
  functions. For the `update.sh` findings (S-2, S-3) I ran only git commands and a copy of the
  script's own comparison lines, on a scratch repo.
- Nothing was run on Linux or Windows. No harness was run. Every claim about how a harness behaves
  is INFERENCE.
- I did not read the owner's real Permanence, Claude Code's own data, shell history or memory files.
- I read the 2026-12-04 synthesis only after the merge list was fixed and saved.
- Three of my own probes were wrong on the first run and were corrected before use. One ran both
  S-1 cases through one `git add`, which hid which case failed; I re-ran each case alone. Two
  scripts did not start (a reserved variable name; a bad `printf` directive). No result from them
  is used.
- One figure in my first draft was wrong and was corrected against the pass output before this file
  was finished: I had written 13 pre-commit cases for Pass 2; its record shows 10 (PC4 to PC13).
- Every count in this file was made twice, the second time by `grep` over this file's own headings,
  origin lines and status lines. The two agree.

## 2. Findings by severity

### P1

#### S-1 — P1 — Andon — `/perma-unregister` deletes a linked or nested-repository stream for good, after saying git keeps it

- **Where:** `runtime/commands/perma-unregister.md:11-13` (the promise), `:22-26` (the check),
  `:34-35` (the question put to the owner), `:37-40` (the delete). Seam: `runtime/list-streams.sh:11-12`
  and `runtime/perma-dp-check.sh:26-32` both name a linked folder and a nested repository as states a
  Permanence can be in.
- **What happens:**
  1. Step 2 runs `git status --short -- <stream>/ _meta/REGISTRY.md`. It stops if anything shows.
  2. Step 3 asks: "Delete the `<stream>` folder? Its history stays in git; reverting the commit
     brings back its tracked files."
  3. Step 4 runs `rm -rf ~/permanence/<stream>/`.
  - **Case A: the stream folder is a symbolic link to a folder outside Permanence.** Git holds only
    the link. `git status` shows nothing. On macOS, `rm -rf link/` with the trailing slash deletes
    the folder the link points to. None of it was in git.
  - **Case B: the stream is its own git repository, committed in Permanence.** Git holds only a
    pointer (mode 160000). `git status` shows nothing. `rm -rf` deletes the notes and the nested
    repository's whole history. `git revert` brings back an empty folder.
  - In both cases the check passes and the promise is false.
- **When:** Only for those two stream shapes. The owner has asked for the delete and has said yes.
  What the owner loses is the way back that the command promised.
- **Evidence: Re-run (Darwin).** Scratch repo with `acme/linked` (a link to an outside folder holding
  `LOG.md`) and `acme/nested` (its own repository with one commit).
  - `git ls-tree`: `120000 acme/linked`, `160000 acme/nested`.
  - Step 2's status for each: empty.
  - Case A after step 4: `rm` exit 0. The outside folder no longer exists. The link itself is still
    there, now pointing at nothing. Step 6 then fails: `git add -A -- acme/linked/` prints "pathspec
    'acme/linked/' is beyond a symbolic link" and nothing is committed. So the notes are gone and
    the command also stops half way.
  - Case B after step 4: `rm` exit 0. Step 6 commits. After `git revert`, `acme/nested` holds nothing.
  - Not checked by anyone: `rm` on Linux. Case B does not depend on it.
- **Origin:** Pass 2 only (P1-1). **Severity:** P1; kept. It is data loss with a false assurance. It
  is not P0 because the trigger is two uncommon stream shapes and the owner has confirmed a delete.
- **Last review:** NEW. The sentence "its history stays in git" was added by the fix for old S-19.
- **Smallest fix:** In step 2, stop when `<stream>` is a link (`[ -L ]`), or when
  `find <stream> -name .git` prints anything, and say why. Write step 4 without the trailing slash
  (`rm -rf -- ~/permanence/<stream>`). I checked both parts on scratch: `-L` sees the link; without
  the slash `rm` removes the link and leaves the outside folder; `find` prints the nested `.git`.
  About 30 minutes with a test beside `runtime/tests/test_unregister_staging.py`.

#### S-2 — P1 — after one "Keep mine", the recorded version never advances, and later upgrades call untouched files "customized"

- **Where:** `runtime/update.sh:319-325` (the "you changed it" test), `:276` (the same test for
  deletions), `:497-500` (the version is written only when nothing was held back). Other side of the
  seam: `runtime/commands/perma-upgrade.md:41-44` and `:102-103`.
- **What happens:**
  1. The owner customised one machinery file, A. A release changes A and another file, B.
  2. `update.sh` holds A back as a conflict. It applies B. It leaves `_meta/VERSION` at the old
     release, because a conflict exists.
  3. `/perma-upgrade` offers "Keep mine" and "I'll merge by hand". Both leave A different from the
     release. So A is a conflict on every later run. The version can never advance.
  4. The next release changes B again. `update.sh` asks "did you change B since the recorded
     version?" by comparing the old release's copy with `HEAD`. They differ, because the upgrade
     itself delivered a newer B. So B is reported as "customized locally". The owner never touched it.
  5. The same test guards deletions. A file the next release removes is held back, not removed, when
     the partial upgrade had delivered a newer copy of it.
  6. The set of false conflicts grows with every release.
- **When:** After any upgrade in which the owner keeps a customised file that the template also
  changed. The installed-command marker tells owners to "edit the source in Permanence"
  (`runtime/bindings/claude-code/wire:39`), so a customised machinery file is an invited state.
- **Evidence: Read, with the comparison Re-run on git alone.** Neither pass ran `update.sh`. Nor did
  I. I built a scratch template with tags `v1`, `v2`, `v3` and an install at `v1` that customised
  `a.sh`. I built the partial upgrade by hand, as `:437` and `:540` would. I then ran a copy of the
  script's comparison lines with the recorded version `v1` and the target `v3`:

  ```
  runtime/a.sh: CONFLICT (customized locally)
  runtime/b.sh: CONFLICT (customized locally)
  runtime/gone.sh: CONFLICT (deletion held back)
  last change to b.sh: perma-upgrade: partial machinery update, 1 file(s) left for review
  ```

  The owner changed only `a.sh`. No test covers this: a search of `runtime/tests/` for
  `partial|keep mine|left for review` finds only `test_update_file_modes.py:145,162`, a different
  case. To confirm on the real script: run `update.sh --apply` across two releases with one file held.
- **Origin:** both (Pass 1 P1-1, Pass 2 P1-2). **Severity:** P1 in both; kept.
- **Last review:** NEW. It has the same symptom as old S-4 (files called "customized" that the owner
  never touched) with a different cause.
- **Smallest fix:** At `:276` and `:320`, treat a path as untouched when `HEAD`'s copy equals that
  path's copy at any release tag between the recorded version and the target. Then only the held
  file stays a conflict. About 90 minutes. Separately, "Keep mine" needs a way to end, so the version
  can advance. That part needs the owner's decision first (section 8, question 1).

### P2

#### S-3 — P2 — an untracked file at a parent path of a new release file is deleted with no warning

- **Where:** `runtime/update.sh:346-357` (the check added for old S-2), `:437` (the checkout).
- **What happens:** A release adds `runtime/newdir/tool.sh`. The owner has an untracked plain file
  named `runtime/newdir`. The check tests whether `runtime/newdir/tool.sh` exists. It does not, so
  nothing is flagged. `git checkout` then removes the owner's file to make the folder. The file was
  never committed, so it is gone. The dry run lists the path as a plain addition.
- **When:** Only when an owner's untracked file has the exact name of a folder a release adds. That
  is unlikely. When it happens the loss is permanent.
- **Evidence: Re-run with plain git.** Not through `update.sh`. Scratch repo; tag `vB` adds
  `runtime/newdir/tool.sh`; back on `vA` I wrote an untracked file `runtime/newdir`. The check's own
  test said "nothing of yours there". `git checkout -q vB -- runtime/newdir/tool.sh` returned 0 with
  no message. `runtime/newdir` was then a folder holding `tool.sh`. Pass 1's second case (a
  *committed* owner file at that path) I also ran: the checkout removes it from the working folder
  with no message; it stays in git history.
- **Origin:** Pass 1 only (P2-1). **Severity:** P2; kept. Narrow trigger, permanent loss.
- **Last review:** RETURN of S-2. The fix checks the exact path only.
- **Smallest fix:** In the loop at `:347`, also walk each parent of `$path`. Flag the first one that
  exists and is not a folder. About 30 minutes.

#### S-4 — P2 — the Devin and Antigravity wires still overwrite the backup of an edited skill on every install

- **Where:** `runtime/bindings/devin/wire:176-177`, `runtime/bindings/antigravity/wire:214-215`
  (`shutil.copy(skill_md, skill_md + ".perma-bak")`, with no test). The fixed sibling:
  `runtime/bindings/claude-code/wire:28-37`.
- **What happens:** Each run copies the installed `SKILL.md` to `SKILL.md.perma-bak`, always. The
  first run after an owner's edit saves the edit there. The second run replaces that backup with the
  first run's fresh copy. The edit is gone. Every upgrade runs `install.sh`, so the second upgrade
  does it.
- **Evidence: Read.** A `wire` script may not be run, by anyone in this review. The two lines are as
  quoted in both files. `runtime/tests/test_antigravity_wire.py` holds one `perma-bak` line, for
  `hooks.json`; no test covers a skill backup, and no test file runs the Devin skills step. To
  confirm: edit an installed skill, run `install.sh` twice against a scratch `HOME`, read the backup.
- **Origin:** both (Pass 1 P2-2, Pass 2 P2-3 first half). **Severity:** P2 in both; kept.
- **Last review:** RETURN of S-28. That fix (v1.17.16) was made for Claude Code's commands only. The
  old finding named the Claude Code file only; these two files had the same line.
- **Smallest fix:** Back up only when the installed copy differs from what is about to be written,
  and never over an existing backup (the rule at `claude-code/wire:28-37`). About 45 minutes for both
  files. S-12 is in the same two files; fix them together.

#### S-5 — P2 — the last row of `_meta/REGISTRY.md` is not read when the file has no final newline

- **Where:** `runtime/resolve-stream.sh:15-38`, `runtime/resolve-path.sh:14-24`,
  `runtime/list-streams.sh:41-53`. All three use `while IFS= read -r line; do … done < file`.
- **What happens:** `read` returns non-zero on a last line with no newline, so the loop never sees
  that row. The row most likely to be last is the one `/perma-register` just added. Its workspace
  then reports "NOT registered", and the session offers to register it again.
- **Evidence: Re-run.** A registry holding one row and no final newline: `resolve-stream.sh` printed
  nothing, `resolve-path.sh` printed nothing, `list-streams.sh --check` printed nothing. The same row
  with a final newline: all three gave the right answer. A search of `test_registry_rows.py` and
  `test_list_streams.py` for `newline|no final` finds nothing.
- **Origin:** Pass 2 only (P2-1). **Severity:** P2; kept.
- **Last review:** NEW. Same family as old S-24 (registry rows that fail with no sign).
- **Smallest fix:** `while IFS= read -r line || [ -n "$line" ]; do` in all three files. About 20
  minutes.

#### S-6 — P2 — `session-load.sh` lacks the two fallbacks `session-start.sh` has, so the two hooks disagree

- **Where:** `runtime/session-start.sh:50-68` (the project-folder fallback and the perma-meta rule);
  `runtime/session-load.sh:39-41` (neither). The stated aim, that the two hooks agree, is at
  `runtime/session-start.sh:11-16`.
- **What happens:** When the hook's working folder is not the project folder, `session-start.sh`
  resolves the stream from `CLAUDE_PROJECT_DIR`. `session-load.sh` uses the working folder only. So
  the passive line names the stream, and the forcing read prints nothing. Inside `~/permanence`
  `session-load.sh` also sets its once-per-session marker (`:41`), so it stays silent for the session.
- **Evidence: Re-run.** Working folder unregistered, `CLAUDE_PROJECT_DIR` registered as `acme/shop`:
  `session-start.sh` printed "resolved from the project folder" and "Registered stream … acme/shop";
  `session-load.sh` printed nothing. Control with the working folder set to the project:
  `session-load.sh` printed its auto-load line. `grep -c CLAUDE_PROJECT_DIR`: 4 and 0.
  INFERENCE: that the harness delivers such a working folder on a first prompt.
- **Origin:** Pass 2 only (P2-5). **Severity:** P2; kept.
- **Last review:** NEW.
- **Smallest fix:** Move the two fallbacks into one small sourced function (or into
  `resolve-stream.sh`) and call it from both hooks. About 45 minutes.

#### S-7 — P2 — the pre-push guard is not switched on in the clone that pushes to the public template

- **Where:** `.githooks/pre-push:15-17` and `:32-36`; `runtime/install.sh:31` (the only place that
  sets `core.hooksPath`, and only for `~/permanence`); `README.md:123` and `docs/TOOLS.md:61` (the
  promise).
- **What happens:** The guard acts on a push to the repository named in `runtime/.update-source`. In
  `~/permanence` the only remote to that repository is `_machinery`, and `runtime/update.sh:161`
  disables its push address. So a push to the public template is made from a working clone of the
  template. Nothing sets `core.hooksPath` there, and no document says to. In that clone the guard
  never runs and prints nothing.
- **Evidence: Re-run.** Scratch bare repository; a clone holding the hook, a words file, and a commit
  with a listed word. With `core.hooksPath` unset the push went through. With it set, the same push
  was stopped. `git grep -n hooksPath` outside `.claude/`, `design/`, the changelog and the tests
  gives 5 lines; none is about a working clone. Unknown: whether the maintainer's own clone has it
  set by hand. `git config core.hooksPath` in that clone would say.
- **Origin:** Pass 2 only (P2-4). **Severity:** P2; kept. It is the only guard against publishing a
  private word, and it is off where it is needed unless set by hand.
- **Last review:** NEW.
- **Smallest fix:** One line in `README.md` and `docs/TOOLS.md`: "in a working clone of the template,
  run `git config core.hooksPath .githooks` once". About 10 minutes.

#### S-8 — P2 — an install that used the Cursor binding keeps dead hooks and stale skills, and nothing on the machine says so

- **Where:** `CHANGELOG.md:46-48` (the migration note); `runtime/perma-help.sh:133-144` (warns about
  the old event hooks and `_meta/GROUPS.md`, not about Cursor).
- **What happens:** The upgrade deletes `runtime/bindings/cursor/`. The old `wire` had written
  `sessionStart` and `stop` hooks into `~/.cursor/hooks.json`, pointing at scripts in that folder,
  and skills under `~/.cursor/skills/`. The hook entries stay and now point at nothing. The skill
  copies stay, are never refreshed, and include the removed commands. The only notice is the
  changelog note, which the owner sees only through `/perma-upgrade`.
- **Evidence: Read.** `git show v1.17.18:runtime/bindings/cursor/wire` shows what was written (lines
  17, 47-48, 100). `git grep -n -i cursor -- runtime .githooks .github` gives one unrelated comment;
  the same pattern matches `SPEC.md`, `docs/TOOL-SUPPORT.md` and `CHANGELOG.md`, so the search can
  find it. INFERENCE: how Cursor treats a hook whose script is missing.
- **Origin:** both (Pass 1 P2-3, Pass 2 P2-6). **Severity:** P2 in both; kept.
- **Last review:** NEW. It comes from the v1.17.19 removal.
- **Smallest fix:** One more `off` line in `perma-help.sh`, beside the event-hook check: say so when
  `~/.cursor/hooks.json` contains `runtime/bindings/cursor/` or `~/.cursor/skills/perma-*` exists. No
  automatic edit is needed. About 20 minutes.

#### S-9 — P2 — the block merge makes a private standing-instruction file readable by other accounts

- **Where:** `runtime/lib/block-merge.sh:29` (`mv "$dst.tmp" "$dst"`); the temporary file is made at
  `:69`, `:84` and `:90`.
- **What happens:** For a plain file, the new content is written to `<file>.tmp` with the default
  mode and renamed over the file. A `CLAUDE.md`, `AGENTS.md` or `GEMINI.md` that was mode 600 becomes
  644 on every install run.
- **Evidence: Re-run.** I sourced the library and called `_perma_block_merge` on a mode-600 file.
  After the first merge: mode 644, backup mode 600. I set it back to 600 and merged again: 644.
- **Origin:** Pass 2 only (P2-2). **Severity:** P2; kept as given.
- **Last review:** LEFT BY THE OWNER. Old S-13 named the mode. The v1.17.11 changelog entry says:
  "Not changed: a plain file renamed into place still takes the default mode."
- **Smallest fix, if the owner now wants it:** copy the file's mode onto the temporary file before
  the `mv`. About 15 minutes. Otherwise leave it; it is a recorded choice.

#### S-10 — P2 — the unattended nightly run is given the owner's role and told to "offer the owner" a board

- **Where:** `runtime/session-start.sh:97-117`; `runtime/nightly-consolidate.sh:121` (`cd "$PERMA"`)
  and `:180` (the headless run); `runtime/lib/role-file.sh:27`.
- **What happens:** The nightly job runs the headless CLI from inside Permanence. Session hooks are
  wired globally, so the session-start hook would run for it too. When a registry row maps the home
  folder to `perma-meta` (the template's second example row does) and `runtime/.role` is `pm`, the
  hook tells the run to read the 168-line role file "and follow it for the whole session", and to
  offer the owner a `WIP.md`. Nobody is there. The run spends tokens on the role each night. The
  role's rules can also steer a run that is meant to work alone.
- **Evidence: hook side Re-run; headless side INFERENCE.** Scratch `HOME`, a row mapping the
  Permanence folder to `perma-meta`, `.role` = `pm`. `session-start.sh` printed the perma-meta line,
  the `ROLE: read … roles/pm.md now and follow it for the whole session` line, and the `WIP.md`
  offer. With `PERMA_ROLE=none` it printed the perma-meta line only. Nobody checked that the CLI
  fires session hooks in `-p` mode. To confirm: read one night's log for a role line.
- **Origin:** Pass 1 only (P2-4). **Severity:** P2; kept as given. The harm is not confirmed.
- **Last review:** NEW.
- **Smallest fix:** `export PERMA_ROLE=none` in `nightly-consolidate.sh` before the run. About 10
  minutes.

#### S-11 — P2 — SPEC says the nightly run's grant cannot write a file; by the script's own reasoning two grants still can (INFERENCE)

- **Where:** `runtime/nightly-consolidate.sh:137-138` (why `date` and `ls` were removed), `:184-185`
  (the two Bash grants kept); `SPEC.md:26` ("no other granted command can write a file");
  `CHANGELOG.md:101-103` ("was not tested").
- **What happens:** `date` and `ls` were removed because, with a shell redirect, a granted prefix
  could write a file. The same reasoning holds for the two grants kept: `list-streams.sh > <file>`
  and `timeline.sh 30 > <file>`. The text written is not the caller's to choose. So the harm would be
  an overwritten file (an uncommitted stream file, for one), not a planted one. A second gap: a
  headless run also loads the owner's own allow rules, so any rule there widens the boundary.
- **Evidence: INFERENCE.** Nobody tested whether the harness lets a redirect through a prefix grant.
  I read the lines; they are as quoted. To settle it: one headless run with only the
  `list-streams.sh` grant, asked to run `list-streams.sh > <scratch file>`.
- **Origin:** both (Pass 1 P2-5, Pass 2 P2-7). **Severity:** P2 in both; kept.
- **Last review:** RETURN of S-15, in part. The `git log` hole that S-15 named is closed. The check
  S-15 asked for (one headless call) was never run, and the SPEC sentence still rests on it.
- **Smallest fix:** Run the one test and record the result in the script and in SPEC (about 20
  minutes). If a redirect passes: have `nightly-consolidate.sh` run both scripts itself, save their
  output under `.consolidation/` before the run, and grant no Bash at all (about 45 minutes).

### P3

#### S-12 — P3 — a removed command's skill folder stays behind in Devin and Antigravity, with a wrong message

- **Where:** `runtime/bindings/devin/wire:207-212`, `runtime/bindings/antigravity/wire:245-250`;
  the claim at `CHANGELOG.md:51-53`.
- **What happens:** The clean-up deletes the whole folder only when it holds `SKILL.md` alone. After
  two installs each folder also holds the machinery's own `SKILL.md.perma-bak` (S-4). So for the four
  removed commands only `SKILL.md` is removed. The folder stays, and the message says "your other
  files in <name>/ kept". Nothing loads from it, because it has no `SKILL.md`.
- **Evidence: Read, with the condition Re-run alone.** `os.listdir(d) == ["SKILL.md"]` is `True` for
  a folder with that one file and `False` once `SKILL.md.perma-bak` is beside it. The one clean-up
  test (`runtime/tests/test_antigravity_wire.py:63-81`) builds a folder with `SKILL.md` only. The
  wires were not run by anyone.
- **Origin:** both (Pass 1 P3-1, Pass 2 P2-3 second half). **Severity:** moved down from P2 to P3.
  Reason: Pass 2's P2 covered the lost edit as well (now S-4). This half alone leaves four dead
  folders and one wrong message. Nothing is lost and nothing loads.
- **Last review:** NEW.
- **Smallest fix:** Ignore `SKILL.md.perma-bak*` when deciding whether the folder is empty. About 15
  minutes. Needed even after S-4 is fixed, because existing installs already hold the backup files.

#### S-13 — P3 — the pre-push guard goes quiet when the address is spelled another way

- **Where:** `.githooks/pre-push:39-44`.
- **What happens:** A push is checked only when the normalised push address equals the normalised
  content of `runtime/.update-source`. Any other spelling of the same repository passes unchecked,
  with no message. So does a `.update-source` holding a second line, because all lines are joined.
- **Evidence: Re-run.** Against a scratch bare repository, with the hook switched on: a path with
  `/./` in it was pushed; a two-line `.update-source` (a comment line first) was pushed; the plain
  address was stopped. I ran the normaliser alone: the https, scp-style and `ssh://` forms of one
  address give the same result; `ssh://…:2222/…` and a `www.` host do not.
- **Origin:** both (Pass 2 P3-4; Pass 1 Info-2 for the port case). **Severity:** P3; kept.
- **Last review:** NEW. Same family as old S-1, S-10 and S-12 (the guard going quiet).
- **Smallest fix:** When a words file exists and the address does not match, print one line saying
  the push was not checked. Read only the first non-blank, non-`#` line of `.update-source`. About 20
  minutes. See held-back item 2 before changing how that file is read.

#### S-14 — P3 — the people-rule guard does not read a Markdown file named `.MD`

- **Where:** `.githooks/pre-commit:76-77` (pathspec `'*.md'`, which is case-sensitive).
- **Evidence: Re-run.** A flagged phrase staged in `s1/notes.md`: blocked. The same phrase staged in
  `s2/NOTES.MD`: committed, guard silent.
- **Origin:** Pass 2 only (P3-3). **Severity:** P3; kept.
- **Last review:** NEW. Same family as old S-11.
- **Smallest fix:** `':(icase)*.md'`. About 10 minutes.

#### S-15 — P3 — a registry row with an empty stream cell hides a shorter, valid row

- **Where:** `runtime/resolve-stream.sh:33-36`. The longest path wins before the stream is checked.
- **Evidence: Re-run.** Rows `| <home>/work | acme/shop |` and `| <home>/work/proj |  |`. Resolving
  `<home>/work/proj/x` printed nothing. Control: `<home>/work/other` resolved to `acme/shop`.
- **Origin:** Pass 2 only (P3-9). **Severity:** P3; kept.
- **Last review:** NEW. Same family as old S-24.
- **Smallest fix:** `[ -n "$stream" ] || continue` before the comparison. About 10 minutes. Same
  file as S-5; fix them together.

#### S-16 — P3 — a file with a stray `perma:end` marker is merged once, then refused for ever

- **Where:** `runtime/lib/block-merge.sh:40` (the branch is chosen on `perma:begin` alone), `:51`.
- **What happens:** A file holding an end marker and no begin marker takes the "no block yet"
  branch, which prepends the block. The file then has one begin and two ends. Every later run
  refuses it.
- **Evidence: Re-run.** First call: exit 0; the file then held 1 begin and 2 end markers. Second
  call: the "expected exactly one matched pair … Left COMPLETELY UNTOUCHED" warning, exit 1.
- **Origin:** Pass 1 only (P3-6). **Severity:** P3; kept.
- **Last review:** NEW.
- **Smallest fix:** Choose the branch on either marker being present, so the first run already
  refuses and warns. About 15 minutes.

#### S-17 — P3 — every release that changes a command leaves a backup of the unedited installed copy

- **Where:** `runtime/bindings/claude-code/wire:32-37`. The skills block in the same file avoids it
  with a fingerprint (`:117-121`).
- **What happens:** The installed copy is compared with the *new* source. After any release that
  changes a command, an unedited copy differs. It is saved as `<name>.md.perma-bak`, then as
  `.perma-bak.<timestamp>` on later releases, with the line "the installed copy differed". The files
  pile up, and the backup of a real edit is hard to tell from them.
- **Evidence: Read.** The comparison at `:32` is against `$f`, the new source. The wire was not run.
  `runtime/tests/test_command_backup.py` has three tests: an owner's edit, runs with nothing
  changed, and a second difference. None covers "the source changed".
- **Origin:** Pass 2 only (P3-5). **Severity:** P3; kept.
- **Last review:** NEW. It is a side effect of the fix for old S-28.
- **Smallest fix:** Keep a fingerprint of each command as installed, as the skills block does, and
  back up only a copy that no longer matches its own fingerprint. About 45 minutes.

#### S-18 — P3 — the dry run of `update.sh` writes to the owner's repository

- **Where:** `runtime/update.sh:10` ("no writes") against `:147-169`, which run before the mode is
  tested at `:387`.
- **What happens:** A dry run adds or repoints the `_machinery` remote, sets its push address, and
  fetches with `--force --tags`, which replaces any local tag of the same name.
- **Evidence: Read.** The order of the lines is as described. Not run. To confirm: `git tag` and
  `git remote -v` before and after a dry run.
- **Origin:** Pass 2 only (P3-6). **Severity:** P3; kept.
- **Last review:** NEW.
- **Smallest fix:** Change the header line to say what a dry run does write (the remote and the
  fetched tags). About 5 minutes.

#### S-19 — P3 — an untracked per-install settings file keeps the tree "dirty", so backups never prune and the review's merge gate stops (INFERENCE)

- **Where:** `runtime/make-backup.sh:53` and `:108-109` (`git status --porcelain`; a dirty run skips
  the prune); `runtime/commands/perma-consolidate-review.md:106` ("must be empty").
  `QUICKSTART.md:168` tells the owner to write `pm` into `runtime/.role` and does not say to commit
  it. `.gitignore` does not ignore it. `runtime/update.sh:513-516` leaves such files untracked on
  purpose.
- **What happens:** With `runtime/.role` (or another per-install file) untracked, every backup prints
  the uncommitted-changes warning and keeps every old bundle. The review waits at its clean-tree
  check until the owner commits the file.
- **Evidence: Read.** The lines are as quoted. `git check-ignore` on the five per-install file names
  matches none. `make-backup.sh` was not run by anyone.
- **Origin:** Pass 1 only (P3-8). **Severity:** P3; kept.
- **Last review:** NEW. The fix for old S-7 is what leaves these files untracked.
- **Smallest fix:** Say "commit it" where the docs introduce each per-install file. Or test tracked
  changes only in both places. About 15 minutes. Needs the owner's choice between the two.

#### S-20 — P3 — text in code, commands and tests that still names removed features

- **Where and what** (each line read by me):
  - `runtime/resolve-stream.sh:4`: "so the events listener can resolve a session's stream".
  - `runtime/bindings/claude-code/wire:242`: "(unlike events, which is opt-in)".
  - `runtime/commands/perma-shutdown.md:32`: "or emitted to another stream". This one ships to every
    install as a command.
  - `runtime/perma-help.sh:94`: the heading "Finding and talking" now holds `/perma-list` only.
  - `runtime/tests/test_register_commit.py:5`: "/perma-register-group, tested here too".
  - `runtime/install.sh:97-101`: the comment says Devin's and Antigravity's paths "weren't
    confirmed"; both have bindings.
  - `runtime/bindings/devin/wire:142-165` and `runtime/bindings/antigravity/wire:180-203`: the
    `harness:` filter. No command carries `harness:` any more (`grep -n -i 'harness:'
    runtime/commands/*.md` finds nothing; the same pattern matches each wire twice), so the "skipped"
    branch cannot run.
- **Origin:** both (Pass 1 P3-2, Pass 2 P3-2). The lists differ; this is their union.
  **Severity:** P3 in both; kept.
- **Last review:** NEW. It comes from the removals.
- **Smallest fix:** Reword each line. Delete the dead filter, or keep it with a comment that no
  command uses it. About 15 minutes.

#### S-21 — P3 — QUICKSTART still describes the removed contents hook

- **Where:** `QUICKSTART.md:100`: "(the people-rule guard + contents refresh)".
- **What happens:** The hook that refreshed `CONTENTS.md` was removed in v1.17.19. The line also
  leaves out the pre-push guard, which `runtime/install.sh:42` names.
- **Evidence: Read.** The line is as quoted. `.githooks/` holds `pre-commit` and `pre-push` only.
- **Origin:** Pass 2 only (P3-1). **Severity:** P3; kept.
- **Last review:** NEW.
- **Smallest fix:** "(the people-rule guard and the pre-push guard)". About 2 minutes.

#### S-22 — P3 — SPEC's table of per-install settings files says five; there are six

- **Where:** `SPEC.md:51-60` ("Five small files") against `SPEC.md:12` and
  `runtime/stale-loops.sh:88-99` (`runtime/.stale-loops`).
- **Evidence: Read.** The table lists five files. `.stale-loops` is not among them.
- **Origin:** both (Pass 1 P3-4, Pass 2 P3-7 first half). **Severity:** P3 in both; kept.
- **Last review:** NEW.
- **Smallest fix:** Add the row; say "Six". About 5 minutes.

#### S-23 — P3 — `update.sh`'s header names fewer paths than it touches

- **Where:** `runtime/update.sh:13-15` (says it touches `runtime/`, `.githooks/`, `templates/` and
  four top-level files, and "never touches … design notes") against `:37`, where `PATHS` also holds
  `docs` and `design`. `docs/UPGRADE.md:82` has it right.
- **What happens:** An owner who keeps a stream folder named `design`, `docs` or `templates` has it
  treated as machinery. An open edit there stops `--apply` (`:47`).
- **Evidence: Read.**
- **Origin:** Pass 2 only (P3-7 second half). **Severity:** P3; kept.
- **Last review:** NEW. Old S-7 cited the same header line as evidence; its fix did not change it.
- **Smallest fix:** Correct the header. About 5 minutes.

#### S-24 — P3 — `/perma-consolidate` says the brief reads the timeline script; it does not, and the tools doc omits the script

- **Where:** `runtime/commands/perma-consolidate.md:36` ("the same one `perma-brief` reads") against
  `runtime/commands/perma-brief.md:11`, which runs `git log … -20` itself. `docs/TOOLS.md` has no row
  for `runtime/timeline.sh`.
- **Evidence: Read.** I checked every `runtime/*.sh` name against `docs/TOOLS.md`; `timeline.sh` is
  the only one missing.
- **Origin:** Pass 1 only (P3-3). **Severity:** P3; kept.
- **Last review:** NEW. `timeline.sh` was added by the fix for old S-15.
- **Smallest fix:** Make the brief call `timeline.sh 20`, and add the row. About 15 minutes.

#### S-25 — P3 — a comment in the nightly script describes a message the script no longer prints

- **Where:** `runtime/nightly-consolidate.sh:164-167` says the generic handler "says 'most likely the
  subscription token expired'". The handler at `:197` prints `ERROR: run failed (exit $RC)`.
- **Evidence: Read.** `grep -n -i 'token expired'` over `runtime`, `.githooks` and `.github` finds
  the comment only.
- **Origin:** Pass 1 only (P3-5). **Severity:** P3; kept.
- **Last review:** NEW.
- **Smallest fix:** Shorten the comment to what is true now. About 2 minutes.

#### S-26 — P3 — `/perma-consolidate-review` uses `$RUN` one step before it sets it

- **Where:** `runtime/commands/perma-consolidate-review.md:96` (the lock line writes `"$RUN"`), `:97`
  (`RUN=<run-id>` is set).
- **What happens:** Run as written, the lock's second line holds no run id. The lock still works;
  line 1 is the time.
- **Evidence: Read.**
- **Origin:** both (Pass 1 P3-7, Pass 2 P3-8). **Severity:** P3 in both; kept.
- **Last review:** NEW.
- **Smallest fix:** Set `RUN=<run-id>` in step 1's command. About 2 minutes.

### Info

- **S-27 — info — the old event hooks are left in place and fail until removed by hand.**
  `runtime/perma-help.sh:133-139` names the settings file that still holds them, and a test covers
  that warning. The Claude Code wire removes the older team hooks itself
  (`runtime/bindings/claude-code/wire:261-298`) but not these. Read by me. Origin: Pass 1 (Info-1).
  Last review: LEFT BY THE OWNER, as a recorded choice: the v1.17.16 changelog entry says `perma-help`
  warns and a migration note covers it. S-8 is the same situation for Cursor without the warning.
- **S-28 — info — the release job can tag a later commit than the release commit.**
  `.github/workflows/ci.yml:14-53` tags whichever commit's run first finds the version untagged. Two
  pushes to `main` close together can put the tag on the second. No workflow has a `concurrency:`
  group (`grep` finds none). Not reproduced by anyone. Origin: Pass 2 (Info-1). Last review: NEW.
- **S-29 — info — `update.sh` takes the highest tag of any name.** `runtime/update.sh:171` sorts
  every tag merged into the fetched branch. QUICKSTART filters `v*`. All 59 tags in the clone start
  with `v` (`git tag | grep -v '^v'` prints nothing; I re-ran it), so nothing is wrong today. Origin:
  Pass 2 (Info-2). Last review: NEW.

## 3. Where each pass finding went

| Pass 1 | Merged | Pass 2 | Merged |
|---|---|---|---|
| P1-1 | S-2 | P1-1 | S-1 |
| P2-1 | S-3 | P1-2 | S-2 |
| P2-2 | S-4 | P2-1 | S-5 |
| P2-3 | S-8 | P2-2 | S-9 |
| P2-4 | S-10 | P2-3 | S-4 and S-12 |
| P2-5 | S-11 | P2-4 | S-7 |
| P3-1 | S-12 | P2-5 | S-6 |
| P3-2 | S-20 | P2-6 | S-8 |
| P3-3 | S-24 | P2-7 | S-11 |
| P3-4 | S-22 | P3-1 | S-21 |
| P3-5 | S-25 | P3-2 | S-20 |
| P3-6 | S-16 | P3-3 | S-14 |
| P3-7 | S-26 | P3-4 | S-13 |
| P3-8 | S-19 | P3-5 | S-17 |
| Info-1 | S-27 | P3-6 | S-18 |
| Info-2 | S-13 | P3-7 | S-22 and S-23 |
| | | P3-8 | S-26 |
| | | P3-9 | S-15 |
| | | Info-1 | S-28 |
| | | Info-2 | S-29 |

No pass finding was dropped.

## 4. Patterns

At most three. Each is one cause behind several findings.

### Pattern A — a fix lands in one file or one case, and its sibling keeps the defect

A defect is fixed where it was reported. The same line in a sibling file, or the next case along,
is not looked at.

Explains: **S-3** (the exact path is checked, not its parents), **S-4** (the backup rule fixed in the
Claude Code wire, not in the other two), **S-6** (two fallbacks added to one session hook, not the
other), **S-9** (the mode kept for a linked file, not a plain one; by choice), **S-11** (`date` and
`ls` removed for a reason that also fits the two grants kept), **S-12** (the clean-up is tested
against the first-install folder only).

One habit would cover them: when a fix is made, search for the same line or the same reasoning in the
sibling files, and add the sibling's case to the test.

### Pattern B — the safety check and the action look at different things

The check asks git, or one exact path, or the recorded version. The action then works on the disk,
on a parent path, or on what an earlier run delivered.

Explains: **S-1** (`git status` is clean, but `rm -rf` follows a link and removes a nested
repository), **S-2** (the recorded version is compared, but the upgrade itself delivered the newer
copy), **S-3** (the full path is tested, but the checkout replaces a parent), **S-19** (the tree is
"dirty" from a file the upgrade leaves untracked on purpose).

This is the old review's Pattern B again ("`update.sh` reasons from what is recorded, not from what
is on disk"), now also seen in `/perma-unregister`.

### Pattern C — a guard or a reader that skips says nothing, so silence reads as "nothing to do"

When a guard is not armed, or does not recognise its input, it exits 0 with no line. When a reader
drops a row, it prints nothing, and "nothing" also means "not registered".

Explains: **S-5** (a last row with no newline), **S-15** (an empty cell hides a valid row), **S-6**
(the forcing read prints nothing), **S-7** (the guard is not armed in the clone that needs it),
**S-13** (another spelling of the address), **S-14** (`.MD`), **S-8** (no line about the Cursor
leftovers).

One rule would cover the guards: when a guard has what it needs to act (a words file, a pattern
list) and decides not to check, it prints one line saying so.

## 5. Held back: items traceable to neither pass

These came from my own checks. Neither pass reported them. They are for the owner to accept or drop.
They are not in the counts.

1. **The block merge overwrites its own backup on every run.** `runtime/lib/block-merge.sh:61` and
   `:80` copy the file to `<file>.perma-bak` with no test. Re-run by me: after the first merge the
   backup held the owner's original text; after the second merge the backup's first line was
   `<!-- perma:begin`, so it was a copy of the already-merged file. This is the old S-28 defect in a
   third place. The stake is smaller here: text outside the block stays in the live file. Only an
   owner's edit *inside* the block is lost on the second run (that last step is by reading, not
   run). Fix as in S-4: never write over an existing backup. About 15 minutes.
2. **A `.update-source` with a second line also breaks the upgrade (INFERENCE).** `runtime/update.sh:28`
   reads the file with `tr -d '[:space:]'`, which joins every line into one address, as the pre-push
   hook does (S-13). By reading, the fetch would then fail with "Fetch failed". Not run. It matters
   for S-13's fix: if the hook starts reading the first line only, `update.sh:28` and
   `runtime/perma-help.sh:140` should read the file the same way.

## 6. Compared with the last review (2026-12-04, S-1 to S-33)

Read after the merge was fixed. "Old" IDs below are that review's.

| This review | Status | Note |
|---|---|---|
| S-1 | NEW | The "history stays in git" wording came from the fix for old S-19. |
| S-2 | NEW | Same symptom as old S-4, different cause. |
| S-3 | RETURN of old S-2 | The fix checks the exact path only, not a parent path. |
| S-4 | RETURN of old S-28 | The fix was made in the Claude Code wire only. |
| S-5 | NEW | Family of old S-24. |
| S-6 | NEW | |
| S-7 | NEW | |
| S-8 | NEW | From the v1.17.19 removal. |
| S-9 | LEFT BY THE OWNER | Old S-13; the v1.17.11 changelog entry says "Not changed". |
| S-10 | NEW | |
| S-11 | RETURN of old S-15, in part | The `git log` hole is closed; the headless test was never run. |
| S-12 | NEW | |
| S-13 | NEW | Family of old S-1, S-10, S-12. |
| S-14 | NEW | Family of old S-11. |
| S-15 | NEW | Family of old S-24. |
| S-16 | NEW | |
| S-17 | NEW | A side effect of the fix for old S-28. |
| S-18 | NEW | |
| S-19 | NEW | Made visible by the fix for old S-7. |
| S-20 | NEW | From the removals. |
| S-21 | NEW | From the v1.17.19 removal. |
| S-22 | NEW | |
| S-23 | NEW | Old S-7 cited the same header line; its fix did not change the line. |
| S-24 | NEW | `timeline.sh` came from the fix for old S-15. |
| S-25 | NEW | |
| S-26 | NEW | |
| S-27 | LEFT BY THE OWNER | A recorded choice in the v1.17.16 changelog entry (a warning, no auto-removal). |
| S-28 | NEW | |
| S-29 | NEW | Family of old S-23. |

Totals: **24 NEW, 3 RETURN (S-3, S-4, S-11), 2 left by the owner (S-9, S-27).** Counted twice: by
the table's Status column, and by listing the NEW IDs one by one (24), which with 3 and 2 gives 29.

Four of the NEW findings are tied to a fix from the last review: S-1 (the fix for old S-19 added the
wording), S-17 (a side effect of the fix for old S-28), S-19 (made visible by the fix for old S-7),
S-24 (the documents for the script that the fix for old S-15 added). Three come from the removals
(S-8, S-20, S-21). S-12 shows up because of the removals; its cause is older.

Old findings that neither pass saw again, where a pass checked:

- Old S-1, S-10, S-11, S-12 (the two git guards). Pass 1 read both hooks and listed them as sound.
  Pass 2 ran 10 pre-commit cases (PC4 to PC13) and 5 pre-push cases; all were stopped.
- Old S-6 (a path with a space). The suite's `test_wire_spaced_path.py` passes. Pass 2 also ran five
  scripts on a Permanence whose path holds a space.
- Old S-16 (the install's exit status). Both passes read the return codes and listed them as sound.
- Old S-24 (backticks). Pass 2 re-ran it.

Old S-20 and S-30 (Windows) stay recorded as known gaps in the changelog. Nothing was run on Windows
in this review.

## 7. Removal residue

One line per removed feature. Both passes searched each with a pattern and showed a control (the same
patterns match about 50 lines in `CHANGELOG.md`). I re-ran the searches over every tracked file
except `.claude/`, `design/` and `CHANGELOG.md`, and got the same lines.

- **The events system.** Left on purpose: the warning at `runtime/perma-help.sh:133-139`, the two
  ignore lines in `.gitignore`, test fixtures that use the old file names. Left by oversight: two
  comments, one sentence in `perma-shutdown.md`, one help heading (all in S-20). On an old install:
  hand-wired hooks stay and fail until removed; `perma-help` says so (S-27).
- **Programme groups.** Left on purpose: `SPEC.md:29` (the kept number), `runtime/perma-help.sh:143-144`,
  and the test for that warning. Left by oversight: one test docstring (S-20). On an old install:
  `_meta/GROUPS.md` stays, because `_meta/` is outside the upgrade's paths; `perma-help` says so.
- **`/perma-orchestrate`.** Both passes searched (`orchestrat|emergent`) and found nothing in the
  shipped files. Pass 2 names the dead `harness:` filter in two wires as its only trace (S-20). On an
  old install: Claude Code's copy is moved aside as `*.perma-removed`; the owner's own
  `_meta/emergent.md` stays, as the changelog says.
- **The Cursor binding.** Left on purpose: `SPEC.md:120` and `docs/TOOL-SUPPORT.md:65-73`. Nothing
  left in `runtime/`, `.githooks/` or `.github/` (one unrelated comment uses the word). On an old
  install: dead hooks in `~/.cursor/hooks.json` and stale skills, with no warning on the machine (S-8).
- **`CONTENTS.md`.** Left on purpose: `.gitignore:2-3` and one correct example at
  `runtime/commands/perma-unregister.md:39`. Left by oversight: `QUICKSTART.md:100` (S-21). On an old
  install: the hook file is a plain template deletion, so `update.sh` removes it, unless the install
  is in the S-2 state or the owner edited the hook, in which case it is held back.

For all four removed commands in Devin and Antigravity: `SKILL.md` is removed and the folder can
stay (S-12). Pass 2 also tested every `runtime/…`, `.githooks/…`, `docs/…`, `templates/…` and
`_meta/…` path named in the docs, scripts and workflows for existence, and found no reference to a
removed file apart from the deliberate ones. I did not repeat that sweep.

## 8. Suggested order

Each line gives the reason. "Needs" states a dependency in words.

### Fix first

1. **S-1.** The Andon item: the only finding where the owner's notes are deleted for good on an
   ordinary command. Re-run. About 30 minutes.
2. **S-2 and S-3 together.** Same file (`update.sh`), same cause (Pattern B). S-2 needs question 1
   answered first for the "Keep mine" part; the false-conflict part does not. About 120 minutes.
3. **S-4 and S-12 together.** The same two wire files. S-4 is a returned defect that loses an
   owner's edit. About 60 minutes.
4. **S-5 and S-15 together.** The registry readers. Both re-run. About 30 minutes.
5. **S-7.** One documentation line arms the only guard against publishing a private word. About 10
   minutes.

### Fix next

1. **S-6.** Re-run. The two session hooks should not disagree. About 45 minutes.
2. **S-10.** One `export` line. Confirm first by reading one night's log for a role line. About 10
   minutes.
3. **S-8.** One warning line; it makes the Cursor removal match the events removal. About 20 minutes.
4. **S-11.** Needs the one headless test first. The test decides between a one-line note and a
   45-minute change.
5. **S-13 and S-14 together.** Both make a git guard say when it did not check. About 30 minutes.

### Can wait

- **S-20, S-21, S-22, S-23, S-24, S-25, S-26, S-18.** All are text. One commit, about 50 minutes in
  all.
- **S-16.** Low harm; the second run already warns. About 15 minutes.
- **S-17.** Clutter, not loss. About 45 minutes.
- **S-19.** Needs the owner's choice between "say commit it" and "test tracked changes only".

### Could be left or dropped

- **S-9.** The owner already chose to leave it (v1.17.11). Change it only if that choice has changed.
- **S-27.** A recorded choice with a warning in place.
- **S-28, S-29.** Nothing is wrong today. Recorded so the limit is known.

### Questions, all for the owner

1. **How should "Keep mine" end?** Today it holds the recorded version back for good (S-2). Two
   options from the passes: record the kept file so the version can advance, or keep the version
   back and only stop the false conflicts. Decides the second half of S-2.
2. **Does the maintainer's working clone of the template have `core.hooksPath` set?** Decides how
   urgent S-7 is. `git config core.hooksPath` in that clone answers it.
3. **Can one headless run be made with a single grant and a redirect?** Decides S-11, and closes the
   check left open from old S-15.
4. **Has the choice in v1.17.11 about a plain file's mode changed?** Decides S-9.
5. **Per-install settings files: commit them, or have the two checks ignore untracked files?**
   Decides S-19.
