# Pass 1 (analytical) output: whole-repo review of Permanence's machinery

Reviewed: the clone at commit `5e5ccdf` (release `v1.17.19`). Target: `runtime/`, `.githooks/`, `.github/workflows/`.
Paths below are repo-relative. `<scratch>` is this pass's scratch folder; `<stubs>` is the stub-tool folder.

## 1. Bottom line

Verdict: the machinery is in good order after the 16 releases. No P0. No Andon item.
The five removals left little behind in the code. The fixes read together are mostly sound.
The weak place is `runtime/update.sh`: two of its guards have a gap.

Counts: P1 = 1, P2 = 5, P3 = 8, info = 2.

The three most important findings:

1. **P1-1.** One conflict the owner resolves with "Keep mine" or "merge by hand" pins `_meta/VERSION` for good. Every later upgrade then reports files the owner never touched as "customized locally", and holds back the release's deletions for those files.
2. **P2-1.** The fix for review item S-2 (an uncommitted file at a path the release adds) checks the exact path only. An untracked file at a *parent* path of a new file is deleted by `git checkout`, with no warning. Reproduced with plain git.
3. **P2-2.** The fix for S-28 (a backup that the second install overwrites) was made in the Claude Code binding only. The Antigravity and Devin bindings still overwrite `SKILL.md.perma-bak` on every run.

The repo's own test suite passes unchanged from a git clone copy with the stubs first on `PATH` (`OK (skipped=1)`, exit 0).

## 2. Andon

None. No P0, and no P1 of data loss or a security hole. P2-1 is a data-loss path with a narrow trigger; it is listed first among the P2s.

## 3. Findings

### P1-1 (P1) A conflict resolved "Keep mine" pins the recorded version; later upgrades call untouched files "customized"

- **Where:** `runtime/update.sh:276`, `runtime/update.sh:320-325`, `runtime/update.sh:497-500`. Other side of the seam: `runtime/commands/perma-upgrade.md:41-44` and `:102`.
- **What happens:**
  1. The owner customised one machinery file. The template also changed it. `update.sh` flags it as a conflict.
  2. `/perma-upgrade` offers "Keep mine" and "I'll merge by hand". Both leave the file different from the release.
  3. `update.sh` advances `_meta/VERSION` only when there are no conflicts. So the version stays at the old release, for good.
  4. The partial apply still delivers every other file at the new release's content.
  5. On the next release, `update.sh` asks "did you change this file since the recorded version?" by comparing the old release's blob with `HEAD`. Every file the partial apply delivered differs. So each one that the template changes again is flagged as a conflict, "customized locally".
  6. The same test guards deletions (`:276`). A file the release removes is held back as a conflict, not removed, when the partial apply had delivered a newer copy of it. So an install in this state does not get a removal release cleanly.
  - The installed-command marker tells owners to "edit the source in Permanence" (`runtime/bindings/claude-code/wire:39`), so a customised machinery file is an encouraged state, not a rare one.
- **Verbatim:** `if [ "${#CONFLICTS[@]}" -eq 0 ]; then` (`:497`) and `if content_differs "$CURRENT" HEAD "$path"; then` (`:320`).
- **Evidence:** INFERENCE for the full run, because the safety rules forbid running `update.sh`. The classification itself was reproduced with git plumbing in a scratch repo: template tags vA, vB, vC; install at vA; owner edits `f1`; vB changes `f1` and `f2`; the partial apply was emulated by hand (`git checkout vB -- runtime/f2.sh`, version left at vA); vC changes `f2` again. Then the loop from `update.sh:319-325` was run as written, with `CURRENT=vA TARGET=vC`:

  ```
  runtime/f1.sh: CONFLICT (customized locally)
  runtime/f2.sh: CONFLICT (customized locally)
  ```

  `f2` was never edited by the owner. Search for a test of this path: `git grep -n -i -E 'keep mine|partial' -- runtime/tests .github` gives only `--partial` hits in `test_data_protection.py` (the pattern can match: 3 hits). A real run that would confirm it: a scratch install, one "Keep mine" conflict, then two more template releases.
- **Fix:** on a partial apply, record the new version, and record each held-back path with its base version in a small file the next run reads. Or: treat a file as unchanged when `HEAD`'s blob equals that path's blob at any release tag, not only at `$CURRENT`.

### P2-1 (P2) An untracked file at a parent path of a new release file is deleted with no warning

- **Where:** `runtime/update.sh:347-357` (the clash check), `runtime/update.sh:437` (the checkout).
- **What happens:** the release adds `runtime/newdir/tool.sh`. The owner has an untracked (or ignored) plain file named `runtime/newdir`. The clash check tests `[ -e "$PERMA/$path" ]` for the full path only, and that is false. `git checkout` then removes the owner's file to make the folder. The file was never committed, so it is gone for good. The dry run lists the path as a plain addition. This is the same loss that the S-2 fix was written to stop.
- **Evidence:** reproduced with plain git (not `update.sh`):

  ```
  # repo with tag vA; tag vB adds runtime/newdir/tool.sh; back on vA:
  echo "owner's untracked notes file" > runtime/newdir
  [ -e runtime/newdir/tool.sh ] || [ -L runtime/newdir/tool.sh ]   -> false ("nothing of yours there")
  git checkout -q vB -- runtime/newdir/tool.sh                     -> rc=0, no message
  cat runtime/newdir                                               -> "Is a directory"
  ```

  INFERENCE: a *committed* owner file at such a path is listed under "KEPT, not deleted" and is then removed from the working folder by the same checkout (it stays in git history). Not run.
- **Fix:** in the clash loop, also walk each parent of `$path` and flag the first one that exists and is not a folder.

### P2-2 (P2) Antigravity and Devin still overwrite the backup of an edited skill on every install

- **Where:** `runtime/bindings/antigravity/wire:214-215`, `runtime/bindings/devin/wire:176-177`. The fixed sibling: `runtime/bindings/claude-code/wire:28-37`.
- **What happens:** each run copies the installed `SKILL.md` to `SKILL.md.perma-bak`, always. Run 1 after an owner's edit saves the edit. Run 2 replaces that backup with run 1's fresh copy. The edit is gone. Every upgrade runs `install.sh`, so the second upgrade does it. `CHANGELOG.md` 1.17.16 describes this defect and its fix for "an installed command"; the two skill translations were not changed.
- **Verbatim:** `shutil.copy(skill_md, skill_md + ".perma-bak")`.
- **Evidence:** INFERENCE (a `wire` script may not be run). `grep -n perma-bak runtime/tests/test_antigravity_wire.py` shows one hit, for `hooks.json` only; no test covers a skill backup. A run that would confirm it: edit an installed skill, run `install.sh` twice, read the `.perma-bak`.
- **Fix:** back up only when the installed copy differs from what is about to be written, and never over an existing backup (the rule at `claude-code/wire:28-37`).

### P2-3 (P2) After the Cursor removal, nothing on the machine says its hooks are broken

- **Where:** removed `runtime/bindings/cursor/` (present at `v1.17.18`); `runtime/perma-help.sh:133-144`; `CHANGELOG.md` 1.17.19 migration note 2.
- **What happens:** the old `wire` wrote `sessionStart` and `stop` hooks into Cursor's global `hooks.json`, pointing at scripts in the binding folder, and skills under Cursor's skills folder. The upgrade deletes the scripts. The hook entries stay and now fail on every session. The skill copies stay and are never refreshed again. The only notice is the CHANGELOG note. `perma-help.sh` warns about the two other leftovers of this kind (old event hooks, `_meta/GROUPS.md`) but not this one.
- **Evidence:** search `git grep -n -i cursor -- runtime .githooks .github`: one hit, an unrelated comment (`runtime/bindings/antigravity/pre-invocation-hook.sh:9`). Control: the same pattern matches `SPEC.md:120` and `docs/TOOL-SUPPORT.md:65-73`. INFERENCE on how Cursor treats a hook whose script is missing; `git show v1.17.18:runtime/bindings/cursor/wire` shows what was written.
- **Fix:** one more line in `perma-help.sh`: if Cursor's `hooks.json` names `runtime/bindings/cursor/`, say so and point at the migration note.

### P2-4 (P2) The unattended nightly run is given the owner's role and told to "offer the owner" a board

- **Where:** `runtime/session-start.sh:97-117`; `runtime/nightly-consolidate.sh:121` and `:180`.
- **What happens:** the nightly job runs the headless CLI from inside Permanence. Session hooks are wired globally, so the session-start hook runs for it too. A registry row for the home folder (the template's example row) makes that folder resolve to `perma-meta`. With `runtime/.role` set to `pm`, the hook tells the nightly run to read the 168-line role file "and follow it for the whole session", and to offer the owner a `WIP.md`. Nobody is there. The run spends tokens on the role every night, and the role's rules (ask before spending on agents) can steer a run that is meant to fan out on its own.
- **Evidence:** reproduced for the hook: scratch `HOME`, a registry row mapping it to `perma-meta`, `.role` = `pm`, then `printf '{"cwd":"<home>/permanence"}' | bash runtime/session-start.sh` printed:

  ```
  [perma] Perma-meta context (...)
  [perma] ROLE: read <home>/permanence/runtime/roles/pm.md now and follow it for the whole session ...
  [perma] This stream has no WIP.md yet. Offer the owner once in this session to create one ...
  ```

  INFERENCE: that the CLI fires session hooks in `-p` mode. Confirm by reading one night's log for a role line or a read of `roles/pm.md`.
- **Fix:** `nightly-consolidate.sh` exports `PERMA_ROLE=none` before the run (`runtime/lib/role-file.sh:27` already honours it).

### P2-5 (P2) The nightly run keeps two grants with the write path that got `date` and `ls` removed

- **Where:** `runtime/nightly-consolidate.sh:137-141` (the reasoning), `:184-185` (the grants); `SPEC.md:26`.
- **What happens:** the script says `ls > <file>` could write a file, so `ls` was removed. The two remaining Bash grants, `timeline.sh:*` and `list-streams.sh:*`, are prefix grants of the same kind: `list-streams.sh > <any file>` would overwrite that file. The text written is not the caller's choice, but an overwritten stream file with uncommitted edits is lost work. `SPEC.md:26` says "no other granted command can write a file". Also, a headless run loads the owner's own settings file, so any allow rule there widens the boundary SPEC calls "real".
- **Evidence:** INFERENCE. As the CHANGELOG says for `date` and `ls`, whether the permission check lets a redirect through a prefix grant was not tested. A headless test run with one such command would confirm or close it.
- **Fix:** test it once and record the result in the script; if a redirect passes, have the script write both outputs to files under `.consolidation/` before the run and grant no Bash at all.

### P3-1 (P3) A removed command's skill folder stays behind in Antigravity and Devin

- **Where:** `runtime/bindings/antigravity/wire:245-250`, `runtime/bindings/devin/wire:207-212`; `CHANGELOG.md` 1.17.19 migration note 4.
- **What happens:** the cleanup deletes the whole folder only when it holds `SKILL.md` alone. After two installs it also holds the machinery's own `SKILL.md.perma-bak` (P2-2). So only `SKILL.md` is removed, the folder stays, and the message says "your other files in <name>/ kept". Harmless (no `SKILL.md`, so no skill loads), but four dead folders remain and the message is wrong.
- **Evidence:** INFERENCE from the code; no test covers it.
- **Fix:** treat `SKILL.md.perma-bak` as the machinery's own when deciding whether the folder is empty.

### P3-2 (P3) Text that still names removed features

- `runtime/resolve-stream.sh:4`: "so the events listener can resolve a session's stream the same way".
- `runtime/bindings/claude-code/wire:242`: "Core, so auto-wired (unlike events, which is opt-in)".
- `runtime/commands/perma-shutdown.md:32`: "or emitted to another stream" (shipped to every install as a command).
- `runtime/tests/test_register_commit.py:5`: "/perma-register-group, tested here too" (evidence, not target).
- **Fix:** delete the four phrases.

### P3-3 (P3) `/perma-consolidate` says the brief reads the timeline script; it does not, and the tools doc omits the script

- **Where:** `runtime/commands/perma-consolidate.md:36` ("the same one `perma-brief` reads") against `runtime/commands/perma-brief.md:11` (runs `git log ... -20` itself). `docs/TOOLS.md` has no row for `runtime/timeline.sh` (checked every `runtime/*.sh` name against the file; it is the only one missing).
- **Fix:** make the brief call `timeline.sh 20`, and add the row.

### P3-4 (P3) SPEC's table of per-install settings files leaves one out

- **Where:** `SPEC.md:51-60` ("Five small files") against `SPEC.md:12` and `runtime/stale-loops.sh:90` (`runtime/.stale-loops`).
- **Fix:** add the row; say "Six".

### P3-5 (P3) A comment in the nightly script describes a message the script no longer prints

- **Where:** `runtime/nightly-consolidate.sh:164-167` says the generic handler "says 'most likely the subscription token expired'". The handler at `:197` prints `ERROR: run failed (exit $RC)`. Search: `grep -n -i 'token expired'` finds the comment only.
- **Fix:** shorten the comment to what is true now.

### P3-6 (P3) A file with a stray `perma:end` marker is merged once, then refused for ever

- **Where:** `runtime/lib/block-merge.sh:40` (the branch is chosen on `perma:begin` alone), `:51`, `:70-92`.
- **What happens:** a file holding an end marker and no begin marker takes the "no block yet" branch, which prepends the block. The file now has one begin and two ends, so every later run refuses it.
- **Evidence:** reproduced in scratch by sourcing the library: first call `rc=0`; second call printed `WARN — ... has 1 perma:begin marker(s) and 2 perma:end marker(s) ... Left COMPLETELY UNTOUCHED`, `rc=1`.
- **Fix:** choose the branch on either marker being present, so the first run already refuses and warns.

### P3-7 (P3) The review command uses the run id one step before it sets it

- **Where:** `runtime/commands/perma-consolidate-review.md:96` writes `"$RUN"` into the lock; `:97` is where `RUN=<run-id>` is set.
- **Fix:** set `RUN` in step 1.

### P3-8 (P3) An untracked settings file keeps the tree "dirty", so backups never prune and the review's merge gate stops

- **Where:** `runtime/make-backup.sh:53` and `:108-109` (`git status --porcelain`; a dirty run skips the prune); `runtime/commands/perma-consolidate-review.md:106` ("must be empty"). `QUICKSTART.md:168` tells the owner to write `pm` into `runtime/.role` and does not say to commit it; `.gitignore` does not ignore it; `runtime/update.sh:513-516` deliberately leaves such files untracked.
- **What happens:** INFERENCE. With `runtime/.role` (or another per-install file) untracked, every backup prints the uncommitted-changes warning and keeps every old bundle, and the review waits at its clean-tree check until the owner commits the file.
- **Fix:** say "commit it" where the docs introduce each per-install file, or test tracked changes only in both places.

### Info-1 The old event hooks are left in place and fail on every prompt until removed by hand

`runtime/perma-help.sh:133-139` names the file that still holds them, and a test covers it. The Claude Code `wire` removes the older team hooks itself (`runtime/bindings/claude-code/wire:261-298`) but not these. A choice, not a defect; noted because it is the "left broken, with a warning" case.

### Info-2 The pre-push guard watches one address only

`.githooks/pre-push:44` acts only on a push to the address in `runtime/.update-source`. A push to a public fork of the template is not looked at. The header says so ("WHEN IT ACTS"). The address normaliser at `:39-42` was read for the common forms (https, scp-style, `ssh://`, with credentials) and holds; an `ssh://` address with a port does not match its https form.

## 4. Removal residue

Searches ran with `git grep -n -i -E` over `runtime .githooks .github SPEC.md README.md QUICKSTART.md docs`. Control: the patterns together match 51 lines in `CHANGELOG.md`.

| Removed feature | Pattern | What is left |
|---|---|---|
| Events system | `perma-emit\|emit-event\|events-listen\|stop-listen\|events\.jsonl\|\.events-seen\|outbox\|events` | The deliberate warning in `perma-help.sh:133-139`; the comments in P3-2; `.gitignore` still ignores the two data files (deliberate, commented). On an install: hand-wired hooks stay and fail (Info-1). |
| Programme groups | `GROUPS\.md\|register-group\|programme` | `SPEC.md:29` (the kept number); `perma-help.sh:143-144` (deliberate); one stale test docstring (P3-2). `_meta/` is outside the upgrade's paths, so an install's `_meta/GROUPS.md` stays, and `perma-help` says so. |
| `/perma-orchestrate` | `orchestrat\|emergent` | No hits. Claude Code's installed copy is moved to `*.perma-removed` (`claude-code/wire:51-62`, marker checked). |
| Cursor binding | `cursor` | `SPEC.md:120` and `docs/TOOL-SUPPORT.md:65-73` (deliberate). On an install: live hooks and skills with no warning (P2-3). |
| `CONTENTS.md`, `/perma-contents`, post-commit hook | `CONTENTS\.md\|perma-contents\|generate-contents\|post-commit` | `.gitignore:2-3` (deliberate); `perma-unregister.md:39` (correct: "an old CONTENTS.md"). The hook file is a plain template deletion, so `update.sh` removes it unless the install is in the P1-1 state. |

For all four removed commands in Antigravity and Devin: `SKILL.md` is removed; the folder can stay (P3-1).

## 5. Seams checked and found sound

- `update.sh` → `install.sh` status: `INSTALL_RC` is read on all three exit paths (`update.sh:214-219`, `:534-551`).
- `update.sh` deletions with a self-update: `git rm` runs before the self-update commit, so deletions land in it (`:441-468`).
- `update.sh` and the owner's per-install files: untracked ones never enter the diff; committed ones are classed "KEPT" (`:267`, `:282`).
- `install.sh` → `schedule-task.sh`: return codes 0, 2, 1 are mapped as documented (`install.sh:63-67`, `:144-148`); the HOME guard and the ownership guard run before any write.
- `install.sh` `.gitignore` append: the missing-final-newline case is handled (`install.sh:37-41`); covered by `test_install_gitignore.py`.
- Claude Code `wire` settings merge: unparseable or odd-shaped files are left alone with exit 1; a backup is written before any save.
- Claude Code removed-command cleanup: needs the marker on the last line naming the same file; moves aside, never deletes.
- Session start → `resolve-stream.sh` → role loading: one parser; backticks, trailing slash and a row with no leading bar are handled; a row whose stream has no folder is reported by both hooks.
- Devin and Antigravity hook wrappers: always print a JSON object, also with no `python3`.
- `block-merge.sh`: exactly one marker pair required; a link is written through; backup before in-place change (one edge: P3-6).
- `.githooks/pre-commit`: the diff format is forced against the owner's git settings; file headers are told apart from added lines that start `++`.
- `.githooks/pre-push`: fails closed once the push is known to go to the template; unknown remote tip handled; tag message and tagger read.
- `perma-find.sh`: a scratch fixture with a name wrapped over a line, in bold, with a no-break space, in UTF-16 and inside a gzip file. All found, or the file named as "compressed content not seen". Its own disk-count check agreed.
- `perma-dp-check.sh` → `update.sh`: only the exact disabled push value counts; → `list-streams.sh`: same list as every command; → `make-backup.sh`: same file pattern.
- `timeline.sh`: one argument, a whole number 1-1000, checked before `git` runs.
- `.github/workflows`: read-only default permission; the tagging job alone has write and runs only on a push to main after every other job; actions pinned by commit id.
- The test suite: passes unchanged from a clone copy with the stubs first on `PATH`.

## 6. Assumption ledger

| # | Assumption | Status |
|---|---|---|
| 1 | The documented install makes a fresh git history (`rm -rf .git && git init`), so an install shares no commits with the template | Verified: `QUICKSTART.md:11`, `README.md:34`. |
| 2 | `content_differs` compares blob ids, so a mode-only change is not a customisation | Verified by reading `update.sh:250-252`. |
| 3 | "Removed commands ... are cleaned up by the upgrade's install step" (CHANGELOG 1.17.19, note 4) | Verified by reading for Claude Code; partly true for the other two (P3-1). Not run. |
| 4 | "Now a command is backed up only when the installed copy differs" (CHANGELOG 1.17.16, S-28) | Verified by reading for Claude Code only; false for the two skill translations (P2-2). |
| 5 | "No other granted command can write a file" (`SPEC.md:26`) | Unknown. Needs one headless run with a redirect on a granted script (P2-5). |
| 6 | The headless CLI fires session hooks | Unknown. Check one night's log (P2-4). |
| 7 | A hook whose script is missing does not block a Cursor or Claude Code session | Unknown. Not tested; the CHANGELOG says "fails on every prompt". |
| 8 | `git checkout <tag> -- <path>` removes an untracked file at a parent path without a message | Verified by the run in P2-1. |
| 9 | A partial apply leaves `_meta/VERSION` unchanged | Verified by reading `update.sh:497-500` and the message at `:542`. Not run. |
| 10 | The suite needs the copy to be a git work tree | Verified: 19 errors from a plain archive copy (every one `git ls-files` exit 128), 0 from a clone copy. A setup matter, not a finding. |
| 11 | The pinned action commit ids match the releases named in their comments | Unknown. Needs the hosting site; not checked. |
| 12 | The Linux and Windows scheduler backends behave as written | Unknown. `schedule-task.sh:8-10` says they were not run-tested; only read here. |

## 7. Not covered

- `runtime/stale-loops.sh` (424 lines): its header and its settings file only.
- `runtime/perma-find.sh`: header, one fixture run and its own count check; the 1,197 lines were not read in full.
- `runtime/perma-dp-check.sh`: lines 1-345 read; checks 5 and 8 and the output code not read.
- `runtime/context-meter.sh`: read once; no probe run.
- `.github/workflows/ci.yml`: the tagging and tests jobs read; the upgrade-path and install-matrix jobs (about 400 lines) only skimmed by job name.
- `runtime/commands/`: `perma-startup.md`, `perma-list.md`, `perma-find.md`, `perma-dp-check.md`, `perma-help.md` not read.
- `runtime/roles/pm.md` and the four block files: not read.
- Windows paths everywhere; the docs say Windows is untested.
- No run of `install.sh`, `update.sh`, a `wire` script or the scheduler functions, as the safety rules require. Every finding that needs one is marked INFERENCE.
