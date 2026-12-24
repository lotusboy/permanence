# Pass 2 (adversarial) output: whole-repo review of Permanence's machinery

Reviewed: the clone at commit `5e5ccdf` (release `v1.17.19`). Method: Genba (read the code and ran it),
Chaos Engineering (faults injected on scratch copies), Poka-yoke (is the mistake impossible, or only
unlikely). Ran on Darwin only. `install.sh`, `update.sh`, the `wire` scripts, `shutdown-nudge.sh` and the
scheduler functions were never run, as the safety rules require: findings about them are labelled
INFERENCE.

## 1. Bottom line

The machinery is in good order for the common path. The repo's own suite passes unchanged (322 tests, 1
skipped, 194 s). The five removals left little behind in the code. The problems are at seams, and in
fixes that reached one file but not its siblings.

Counts: 2 at P1, 7 at P2, 9 at P3, 2 info.

The three most important findings:

1. **P1-1 (Andon, data loss).** `/perma-unregister` deletes a stream with `rm -rf <stream>/` after telling
   the owner "its history stays in git". For a stream folder that is a link, or a stream that is its own
   git repository, that is false: the notes are deleted for good, and the command's own safety check
   passes. Reproduced.
2. **P1-2.** After one upgrade that holds a file back ("keep mine", or "merge by hand"), the recorded
   version never advances. Every later release then reports files the *upgrade itself* delivered as
   "customized locally". Shown with git plumbing; `update.sh` itself was not run.
3. **P2-3.** The fix for "an owner's edit is lost on the second install" (S-28) reached the Claude Code
   wire only. The Devin and Antigravity wires still overwrite the backup on every run. The same line
   also stops their clean-up of removed commands from removing the folder, which the v1.17.19 changelog
   says it does.

## 2. Andon

- **P1-1: `/perma-unregister` can delete notes that git does not hold, while saying git holds them.**
  Conditions: the stream's folder is a symbolic link (macOS), or the stream is a nested git repository
  committed to Permanence. Both shapes are ones Permanence's own tools name (`perma-dp-check.sh` checks 4
  and 5, `list-streams.sh` header). Details under P1-1 below.

No security hole at P0 or P1 was found.

## 3. Findings

### P1-1 (P1, data loss): `/perma-unregister` deletes a linked or nested-repository stream for good, after saying it can be brought back

- **Where:** `runtime/commands/perma-unregister.md:11-13` (the promise), `:22-26` (the check), `:34-40`
  (the delete). Seam: `runtime/list-streams.sh:11-12` and `runtime/perma-dp-check.sh:26-32` both treat a
  linked folder and a nested repository as states a Permanence can be in.
- **Snippet:** "`rm -rf ~/permanence/<stream>/`, not `git rm -r`".
- **What happens.** Step 2 runs `git status --short -- <stream>/ _meta/REGISTRY.md` and stops if anything
  shows. Step 3 tells the owner "Its history stays in git; reverting the commit brings back its tracked
  files". Step 4 runs `rm -rf ~/permanence/<stream>/`.
  - Case A, the stream folder is a symbolic link to a folder outside Permanence. Git holds only the link.
    `git status` shows nothing. On macOS, `rm -rf link/` (with the trailing slash) deletes the folder the
    link points to. Nothing of it is in git.
  - Case B, the stream is its own git repository, added and committed in Permanence. Git holds only a
    gitlink (mode 160000). `git status` shows nothing. `rm -rf` deletes the notes and the nested
    repository's whole history. `git revert` brings back an empty folder.
  - In both cases the check passes and the promise is false.
- **Evidence (reproduced on Darwin, scratch copy, `<scratch>/probes/chaos5.sh`):**

  ```
  status linked: []
  status nested: []
  what git holds for them: 120000 acme/linked;160000 acme/nested;
  == step 4 as written: rm -rf ~/permanence/<stream>/   (Darwin)
  rm exit: 0
  outside folder now holds: [ls: .../outside/realstream: No such file or directory ]
  after git revert, acme/nested holds: []
  ```

  Not checked: `rm` on Linux (it is expected to refuse `link/`; case B does not depend on it).
- **Fix:** in step 2, stop when `<stream>` is a link (`[ -L ]`) or when `find <stream> -name .git` prints
  anything, and say why. Write step 4 without the trailing slash (`rm -rf -- ~/permanence/<stream>`), so a
  link is removed and not followed.

### P1-2 (P1): after an upgrade that holds one file back, later releases flag files the owner never touched, and the version never advances

- **Where:** `runtime/update.sh:319-325` (the "you changed it" test), `:276` (the same test for
  deletions), `:497-500` (the version is written only when nothing was held). Seam:
  `runtime/commands/perma-upgrade.md:41-44` and `:102-103` ("Keep mine", "I'll merge by hand": "leave
  untouched").
- **Snippet:** `if content_differs "$CURRENT" HEAD "$path"; then`
- **What happens.** "You changed it" means "HEAD differs from the recorded version". That is true only
  while every difference from the recorded version is the owner's.
  1. The owner customised file A. A release changes A and B. The upgrade applies B, holds A, and leaves
     `_meta/VERSION` at the old version (by design, line 493-500).
  2. The owner answers "keep mine" for A, or merges it by hand. Either way A still differs from both the
     old version and the new one, so A stays a conflict on every later run. The version can never advance.
  3. The next release changes B again. HEAD's B is the copy the first upgrade delivered. It differs from
     the recorded (old) version, and the old version differs from the new target. So B is put in
     CONFLICTS and printed as "customized locally", although the owner never touched it.
  4. The set of false conflicts grows with each release. The same test at line 276 holds back deletions
     the same way.
- **Evidence.** INFERENCE for `update.sh` itself (it must not be run). The classification was reproduced
  with git alone, using the script's own comparisons (`<scratch>/probes/sim-partial.sh`: a template with
  tags v1, v2, v3; an install at v1 that customised `a.sh`; the partial upgrade to v2 built by hand as
  lines 437 and 540 would build it):

  ```
  recorded version after the partial upgrade: v1
  update.sh:319  HEAD differs from TARGET -> not skipped
  update.sh:324  runtime/b.sh -> CONFLICTS (reported as customized locally)
  who last changed runtime/b.sh in the owner's history:
    perma-upgrade: partial machinery update, 1 file(s) left for review
  ```

  No test covers it: a search of `runtime/tests/` for `partial|keep mine|left for review` finds only
  `test_update_file_modes.py:145,162`, which is a different case. To confirm: run `update.sh --apply`
  across two releases with one file held.
- **Fix:** before counting a path as customised (lines 276 and 320), treat it as untouched when HEAD's
  blob for it equals that path's blob at any release tag between the recorded version and the target: the
  upgrade delivered that copy. A held file then stays the only conflict. Separately, give "keep mine" a
  way to end (record the kept file, so the version can advance).

### P2-1 (P2): the last row of `_meta/REGISTRY.md` is not read when the file has no final newline

- **Where:** `runtime/resolve-stream.sh:15-38`, `runtime/resolve-path.sh:14-24`,
  `runtime/list-streams.sh:41-53` (all `while IFS= read -r line; do ... done < file`).
- **What happens.** `read` returns non-zero on a last line with no newline, so the loop body never sees
  it. The row most likely to be last is the one just added by `/perma-register`. Its workspace then
  reports "NOT registered", and the session offers to register it again.
- **Evidence (reproduced, `<scratch>/probes/chaos1.sh`, T1f):**

  ```
  printf '| %s | acme/shop |' "$HOME/work/proj" > _meta/REGISTRY.md
  resolve-stream.sh "$HOME/work/proj"   ->   no-final-newline: []
  ```

  The same row with a final newline resolves to `acme/shop` (T1d). No test covers it (search of
  `test_registry_rows.py` and `test_list_streams.py` for `newline|no final` finds nothing).
- **Fix:** `while IFS= read -r line || [ -n "$line" ]; do` in all three files.

### P2-2 (P2): the block merge makes a private standing-instruction file readable by other accounts

- **Where:** `runtime/lib/block-merge.sh:29` (`mv "$dst.tmp" "$dst"`), with the temporary file made at
  `:69`, `:84` and `:90`.
- **What happens.** For a plain file, the new content is written to `<file>.tmp` with the default mode,
  then renamed over the file. A `CLAUDE.md`, `AGENTS.md` or `GEMINI.md` that was mode 600 becomes 644 on
  every install run. The v1.17.11 fix kept the mode for a linked file only.
- **Evidence (reproduced, `<scratch>/probes/chaos2.sh`, B1 and B2):**

  ```
  == B1 a private (0600) file with no block: mode after merge
  mode: 644  backup mode: 600
  == B2 same file, second merge (block present): mode
  mode: 644
  ```
- **Fix:** in `_perma_block_put`, for a plain file, write through as the link branch does (`cat "$dst.tmp"
  > "$dst"`), or copy the mode onto the temporary file before the `mv`.

### P2-3 (P2): the Devin and Antigravity wires still overwrite the backup on every run, and their clean-up of removed commands leaves the folder

- **Where:** `runtime/bindings/devin/wire:176-177` and `:207-212`;
  `runtime/bindings/antigravity/wire:214-215` and `:245-250`. The fixed sibling:
  `runtime/bindings/claude-code/wire:28-37`. The claim: `CHANGELOG.md:51-53`.
- **What happens.**
  1. Every run copies `SKILL.md` to `SKILL.md.perma-bak` with no test. The first run after an owner's
     edit saves the edit there. The second run replaces that backup with the fresh copy. The edit is
     gone. This is the S-28 defect, fixed in v1.17.16 for Claude Code's commands only.
  2. So after two install runs every skill folder holds two files. The clean-up removes the folder only
     when `os.listdir(...) == ["SKILL.md"]`. For a removed command (`perma-emit`, `perma-orchestrate`,
     `perma-contents`, `perma-register-group`) it therefore takes the other branch: it removes `SKILL.md`,
     leaves the folder with the backup in it, and prints "your other files in <name>/ kept". The
     changelog says "the other tools' skill files are removed".
- **Evidence.** INFERENCE (a wire script must not be run). The condition was checked alone:
  `os.listdir(d) == ["SKILL.md"]` is `False` for a folder holding `SKILL.md` and `SKILL.md.perma-bak`. The
  one clean-up test (`runtime/tests/test_antigravity_wire.py:63-81`) builds a folder with `SKILL.md` only,
  the first-install state, so it passes. No test file exercises the Devin skills step. To confirm: run
  each wire twice against a scratch HOME, edit a skill between runs, then remove a command and run again.
- **Fix:** copy to `.perma-bak` only when the installed file differs from what is about to be written,
  and never over an existing backup (the rule at `claude-code/wire:28-37`). In the clean-up, ignore
  `SKILL.md.perma-bak*` when deciding whether the folder is empty.

### P2-4 (P2): the pre-push guard is not switched on in the clone that pushes to the public template

- **Where:** `.githooks/pre-push:15-17`; `runtime/install.sh:31` (the only place that sets
  `core.hooksPath`, and only for `~/permanence`); `README.md:123` and `docs/TOOLS.md:61` (the promise).
- **What happens.** The guard acts on a push to the repository named in `runtime/.update-source`. In
  `~/permanence` the only remote to that repository is `_machinery`, whose push address `update.sh:161`
  disables. A push to the public template is made from a working clone of the template. Nothing sets
  `core.hooksPath` there, and no document says to. In that clone the guard never runs, and prints nothing.
- **Evidence (reproduced, `<scratch>/probes/chaos4.sh`, PP8, against a scratch bare repository):**

  ```
  hooksPath in a fresh clone: []
  PP8 fresh clone, word in an added line: PUSHED
  ```

  With `core.hooksPath` set, the same push is stopped (PP1). Absence search: `git grep -n hooksPath`
  outside `.claude/`, `design/`, the changelog and the tests gives 5 lines (`.githooks/pre-commit:20`,
  `QUICKSTART.md:100`, `install.sh:31,42`, `make-backup.sh:15`); none is about a working clone. Unknown:
  whether the maintainer's own clone has it set by hand (`git config core.hooksPath` there would say).
- **Fix:** one line in `README.md` and `docs/TOOLS.md`: "in a working clone of the template, run `git
  config core.hooksPath .githooks` once". Stronger: a CI step cannot hold the words, so the hook is the
  only guard; say so beside that line.

### P2-5 (P2): `session-load.sh` does not have the two fallbacks `session-start.sh` gained, so the two hooks disagree

- **Where:** `runtime/session-start.sh:50-68` (project-folder fallback, and the perma-meta rule);
  `runtime/session-load.sh:39-41` (neither). The stated aim: `runtime/session-start.sh:11-16`.
- **What happens.** When the hook's working folder is not the project folder (the shell has moved, or the
  session is inside `~/permanence`), `session-start.sh` resolves the stream from `CLAUDE_PROJECT_DIR`.
  `session-load.sh` uses the working folder only. In a new session in that state, the passive line names
  the stream, and the forcing read (the one SPEC §3 calls "the reliable one") prints nothing. Inside
  `~/permanence` it also sets its once-per-session marker (line 41), so it stays silent for that session.
- **Evidence (reproduced, `<scratch>/probes/chaos6.sh`):**

  ```
  session-start: [perma] The working folder (.../scratch) i|[perma] Registered stream for this workspace: acme/shop ...
  session-load : []
  ```

  Search: `grep -c CLAUDE_PROJECT_DIR` gives 4 in `session-start.sh`, 0 in `session-load.sh`.
- **Fix:** move the two fallbacks into `resolve-stream.sh` (or one small sourced function), and call it
  from both hooks.

### P2-6 (P2): an install that used the Cursor binding is left with dead hooks and live, stale skills, and nothing mechanical says so

- **Where:** `CHANGELOG.md:46-48` (manual note); `runtime/perma-help.sh:133-144` (warns for the removed
  event hooks and for `_meta/GROUPS.md`, not for Cursor); `runtime/install.sh:107-132` (wires only the
  bindings that still exist).
- **What happens.** The upgrade deletes `runtime/bindings/cursor/`. `~/.cursor/hooks.json` still names
  `runtime/bindings/cursor/session-start-hook.sh` and `stop-hook.sh`. `~/.cursor/skills/perma-*` stay
  installed, are never refreshed again, and include the removed commands. The only signal is the
  changelog note, which reaches the owner only through `/perma-upgrade` Phase 4. An owner who runs
  `update.sh --apply` directly sees one generic line (`update.sh:384`).
- **Evidence.** INFERENCE from the code and from `git show v1.17.18:runtime/bindings/cursor/wire` (what it
  wrote). To confirm: wire v1.17.18 into a scratch HOME with `~/.cursor`, upgrade, and read
  `~/.cursor/hooks.json`.
- **Fix:** in `perma-help.sh`, beside the event-hook check, one more `off` line when
  `~/.cursor/hooks.json` contains `runtime/bindings/cursor/` or `~/.cursor/skills/perma-*` exists. No
  automatic edit is needed.

### P2-7 (P2): SPEC says the nightly run's grant cannot write a file; by the script's own reasoning two grants still can, and it is untested

- **Where:** `runtime/nightly-consolidate.sh:137-138` (the reason `date` and `ls` were removed),
  `:184-185` (the grants that remain); `SPEC.md:26` ("no other granted command can write a file");
  `CHANGELOG.md:101-103` ("was not tested").
- **What happens.** `date` and `ls` were removed because, with a shell redirect, a granted prefix could
  write a file. The same holds for the two grants kept: `list-streams.sh > <any file>` and
  `timeline.sh 30 > <any file>` would overwrite any file the account can write. The text is not the
  caller's to choose, so the harm is a clobbered file (an uncommitted stream file, a shell profile), not
  a planted one. Second gap: `--allowedTools` adds to the owner's own `permissions.allow` rules; it does
  not replace them. An owner who allows, say, `Bash(git:*)` for every session has also allowed it for the
  unattended run.
- **Evidence.** INFERENCE. Whether the harness lets a redirect through a prefix rule is Unknown; the
  changelog says it was not tested. To confirm: one headless run with only the `list-streams.sh` grant,
  asked to run `list-streams.sh > <scratch file>`.
- **Fix:** have `nightly-consolidate.sh` run both scripts itself and save their output under
  `.consolidation/` before the run (as it already does for the run id), then grant no `Bash` at all. Or
  run the one test and record the result in SPEC.

### P3-1 (P3): QUICKSTART still describes the removed contents hook

- **Where:** `QUICKSTART.md:100`: "(the people-rule guard + contents refresh)".
- **What happens.** The post-commit hook that refreshed `CONTENTS.md` was removed in v1.17.19. The line
  also leaves out the pre-push guard, which `install.sh:42` names.
- **Evidence:** `git grep -n 'contents refresh'` gives that one line; `.githooks/` holds `pre-commit` and
  `pre-push` only.
- **Fix:** "(the people-rule guard and the pre-push guard)".

### P3-2 (P3): small leftovers of the removed features in code and tests

- **Where and what:**
  - `runtime/perma-help.sh:94`: the heading "Finding and talking" now holds `/perma-list` only; "talking"
    was `/perma-emit`.
  - `runtime/resolve-stream.sh:4`: "so the events listener can resolve a session's stream the same way".
  - `runtime/bindings/claude-code/wire:242`: "(unlike events, which is opt-in)".
  - `runtime/bindings/devin/wire:142-157,163-165` and `runtime/bindings/antigravity/wire:180-195,201-203`:
    the `harness:` filter. No command carries `harness:` any more (`grep -n -i 'harness:'
    runtime/commands/*.md` finds nothing; the control is the wires themselves, which the same pattern
    matches), so the "skipped (needs another harness…)" branch cannot run.
  - `runtime/tests/test_register_commit.py:5`: the docstring says `/perma-register-group` is "tested here
    too".
  - `runtime/install.sh:97-101`: the comment says Devin's and Antigravity's paths "weren't confirmed";
    both have bindings.
- **Fix:** reword each line; delete the dead filter or keep it with a comment that no command uses it.

### P3-3 (P3): the people-rule guard does not read a Markdown file named `.MD`

- **Where:** `.githooks/pre-commit:76-77` (pathspec `'*.md'`, case-sensitive).
- **Evidence (reproduced, `<scratch>/probes/chaos3.sh`):** `PC1 plain .md: blocked`; `PC2 upper-case .MD:
  COMMITTED (guard silent)`.
- **Fix:** `':(icase)*.md'`.

### P3-4 (P3): the pre-push guard goes quiet when the address does not match letter for letter

- **Where:** `.githooks/pre-push:39-44`.
- **What happens.** A push is checked only when the normalised push address equals the normalised content
  of `runtime/.update-source`. Any other spelling of the same repository passes unchecked, with no
  message. So does a `.update-source` with a second line (a comment), because all lines are joined.
- **Evidence (reproduced, `<scratch>/probes/chaos4.sh`):** `PP2b path through a symlink: PUSHED`, `PP2c
  path with /./: PUSHED`, `PP3 two-line .update-source: PUSHED`. (A `file://` spelling was stopped, PP2a.)
  For a hosted repository the like cases would be an alternative host name or port; not tested.
- **Fix:** read only the first non-blank, non-`#` line of `.update-source`; and when a words file exists
  and the address does not match, print one line saying the push was not checked.

### P3-5 (P3): every release that changes a command leaves a backup of the unedited installed copy

- **Where:** `runtime/bindings/claude-code/wire:32-37`.
- **What happens.** The installed copy is compared with the *new* source. After any release that changes
  a command, an unedited copy differs, so it is saved as `<name>.md.perma-bak`, then as
  `.perma-bak.<timestamp>` on later releases, with the line "the installed copy differed". The files pile
  up in `~/.claude/commands/`, and a real edit's backup is hard to tell from them. The skills block in the
  same file avoids this with a fingerprint (`:117-121`).
- **Evidence.** INFERENCE (reading; the wire must not be run). `test_command_backup.py` covers "nothing
  changed" and "an owner's edit", not "the source changed".
- **Fix:** keep a fingerprint of each command as installed, as the skills block does, and back up only a
  copy that no longer matches its own fingerprint.

### P3-6 (P3): the dry run of `update.sh` writes to the owner's repository

- **Where:** `runtime/update.sh:10` ("no writes") against `:151-169`, which run before the mode is read
  at `:387`.
- **What happens.** A dry run adds or repoints the `_machinery` remote, sets its push address, and
  fetches with `--force --tags`, which replaces any local tag of the same name.
- **Evidence.** INFERENCE (reading). To confirm: `git tag` and `git remote -v` before and after a dry run.
- **Fix:** change the header line to say what a dry run does write (the remote and the fetched tags).

### P3-7 (P3): two statements in the specification that the code contradicts

- `SPEC.md:51-60` says "Five small files under `runtime/` configure an install" and lists five. There is
  a sixth, `runtime/.stale-loops` (`runtime/stale-loops.sh:88-99`, `SPEC.md:12`).
- `runtime/update.sh:13-15` says it touches `runtime/, .githooks/, templates/, SPEC/README/QUICKSTART/
  CHANGELOG` and "never touches … design notes". `PATHS` at `:37` includes `docs` and `design`
  (`docs/UPGRADE.md:82` has it right). An owner's stream folder named `design`, `docs` or `templates`
  would be treated as machinery: an open edit there stops `--apply` (`:47`).
- **Fix:** correct both texts.

### P3-8 (P3): `/perma-consolidate-review` uses `$RUN` one step before it sets it

- **Where:** `runtime/commands/perma-consolidate-review.md:96` (the lock line uses `"$RUN"`), `:97`
  (`RUN=<run-id>` is set).
- **What happens.** Run as written, the lock's second line holds no run id. The lock still works (line 1
  is the time).
- **Fix:** set `RUN=<run-id>` in step 1's command.

### P3-9 (P3): a registry row with an empty stream cell hides a shorter, valid row

- **Where:** `runtime/resolve-stream.sh:33-36` (the longest path wins before the stream is checked).
- **Evidence (reproduced, T1e):** rows `| <home>/work | acme/shop |` and `| <home>/work/proj |  |`;
  resolving `<home>/work/proj/x` prints nothing.
- **Fix:** `[ -n "$stream" ] || continue` before the comparison.

### Info-1: the release job can tag a later commit than the release commit

`.github/workflows/ci.yml:14-53` tags whichever commit's run first finds the version untagged. Two pushes
to `main` close together (the release commit, then another) can put the tag on the second. There is no
`concurrency:` group. With one open pull request at a time this is unlikely. Not reproduced.

### Info-2: `update.sh` takes the highest tag of any name

`runtime/update.sh:171` sorts every tag merged into the fetched branch; QUICKSTART filters `v*`. All 59
tags in the clone start with `v` today (`git tag | grep -v '^v'` prints nothing), so nothing is wrong
now. A tag with another name, or a pre-release suffix, would be picked.

## 4. Removal residue

Search used, over every tracked file except `.claude/`, `design/` and `CHANGELOG.md`; the control is the
same pattern on `CHANGELOG.md`, which gives 53 matching lines.

| Removed feature | Pattern | What is left |
|---|---|---|
| Events system | `perma-emit\|emit-event\|events-listen\|stop-listen\|events\.jsonl\|\.events-seen\|outbox\|events listener\|events system\|unlike events` | Deliberate: `.gitignore:16-18`, `perma-help.sh:133-139` (the warning), tests that use the old file names as fixtures. Leftover: two comments (P3-2), the help heading (P3-2). Old hooks in the owner's settings are named by `/perma-help` and by the migration note, not removed: sound, by design. |
| Programme groups | `GROUPS\.md\|register-group\|programme` | Deliberate: `SPEC.md:29`, `perma-help.sh:143-144`. Leftover: one test docstring (P3-2). `_meta/` is outside the upgrade's paths, so the owner's `GROUPS.md` stays, harmless. |
| `/perma-orchestrate` | `orchestrat\|emergent` | Nothing. The dead `harness:` filter in two wires (P3-2) is its only trace. `example/` is outside the upgrade's paths, so an old install keeps `example/_meta/emergent.md`, harmless. |
| Cursor binding | `cursor` | Deliberate: `SPEC.md:120`, `docs/TOOL-SUPPORT.md:65-73`. On an old install: dead hooks and stale skills in `~/.cursor` (P2-6). |
| `CONTENTS.md` | `CONTENTS\.md\|perma-contents\|generate-contents\|post-commit` | Deliberate: `.gitignore:2-3`, one example in `perma-unregister.md:39`. Leftover: `QUICKSTART.md:100` (P3-1). The hook file is deleted by the upgrade when unedited; an edited one is held as a conflict and would then fail after each commit (harmless, and reported). |

Removed commands on an upgraded install: Claude Code's copies are moved aside as `*.perma-removed`
(`claude-code/wire:51-62`, read, sound). Devin's and Antigravity's are only half removed (P2-3).

A dangling-reference sweep (every `runtime/…`, `.githooks/…`, `docs/…`, `templates/…`, `_meta/…` path
named in the docs, scripts and workflows, tested for existence) found no reference to a removed file,
apart from the deliberate ones above.

## 5. Seams checked and found sound

- `update.sh` interrupted after checkout and before commit, then run again: the staged-changes guard
  stops it with a clear line; after the owner commits, the next run finishes and records the version
  (read: `:42-52`, `:189-224`, `:319`).
- `update.sh` deletion rule: a path is deleted only when the template shipped it at the recorded version
  and the owner did not change it (`:260-283`). Holds across several releases.
- `update.sh` → `install.sh` exit status → final line (`:123-133`, `:551`); `install.sh` →
  `schedule_task` return codes 0, 1, 2 (`install.sh:63-67`, `:144-148`).
- Scheduler guards: scratch HOME (`schedule-task.sh:97-108`), another install's job (`:129-154`),
  unreadable crontab (`:159-173`). Read only; covered by `test_schedule_home_guard.py`,
  `test_install_schedule_status.py`, `test_linux_paths.py`.
- Registry parsing with a space, a non-ASCII letter, backticks, CRLF, a missing trailing pipe, a missing
  or empty file, a trailing slash, glob characters (T1a-T1g): all behave as documented, apart from P2-1
  and P3-9.
- `session-start.sh` with a JSON `cwd` holding a space and a non-ASCII letter, under `LC_ALL=C`: resolves.
- `runtime/.role` with blank lines, padding, CRLF: resolves; with a byte-order mark it says the file is
  missing (loud).
- Block merge: one matched pair only; a fenced copy of the markers in the owner's text is refused, file
  untouched (B5); an unwritable folder is refused (B8).
- Pre-commit guard: a non-ASCII or tab file name, CRLF, a `-diff` attribute, a rename with an added line,
  a detached worktree, a repository path with a space: all blocked (PC4-PC13). A stream's `README.md` is
  read; the top-level one is exempt as documented.
- Pre-push guard: a new branch, a lightweight tag, a `file://` spelling, an unreadable pattern (stopped,
  fails closed): PP1, PP2a, PP4, PP5, PP7.
- `timeline.sh` refuses anything but one count (`5 --output=…` → usage, exit 2).
- `perma-help.sh`, `perma-dp-check.sh`, `perma-find.sh`, `stale-loops.sh`, `list-streams.sh` on a
  Permanence whose path holds a space and a non-ASCII letter: all run and give sensible output.
- CI: default permission is read; only the tag job writes; actions are pinned by commit id; a pull
  request from a fork gets no secret and the term check is skipped with a notice.

## 6. Assumption ledger

| Assumption | Status | Evidence, or how to check |
|---|---|---|
| The suite passes at `5e5ccdf` | Verified | Unchanged suite from a scratch clone, stubs first on PATH: 322 tests, OK, 1 skipped, 194 s |
| S-28 (edit lost on second install) is fixed | Verified for Claude Code commands; false for Devin and Antigravity skills | Reading: `claude-code/wire:28-37` against `devin/wire:176-177`, `antigravity/wire:214-215` |
| "Removed commands … the other tools' skill files are removed" (`CHANGELOG.md:51-53`) | Unknown, likely half true | P2-3; run each wire twice, then remove a command |
| S-13: a linked standing-instruction file keeps its mode | Unknown (not probed); a plain file loses its mode | P2-2 for the plain file |
| S-24: backticks ignored by every registry reader | Verified | T1a |
| The two session hooks agree on the stream (`session-start.sh:11-16`) | False in one state | P2-5 |
| A partial upgrade leaves a state the next run handles | False | P1-2 (plumbing only) |
| A hook whose script is missing "exits 2, which blocks" (`claude-code/wire:264`) | Unknown | Needs the harness |
| The harness lets a redirect through a prefix grant | Unknown | P2-7; one headless run |
| `rm -rf link/` follows the link | Verified on Darwin; Unknown on Linux | chaos5 |
| The hook payload's `cwd` is a physical path | Unknown | Needs the harness; a symlinked workspace would show it |
| The pinned action commit ids are the releases named beside them | Unknown | Compare each id with its tag on the hosting site |
| The Linux and Windows backends behave as on macOS | Unknown | Everything here ran on Darwin; the suite's Linux tests are simulated |
| `update.sh` settles in one restart after it updates itself | Unknown (not run) | The CI job "Upgrade Path" exercises it |
| All release tags start with `v` | Verified | `git tag \| grep -v '^v'` prints nothing; 59 tags |

## 7. Not covered

- `install.sh`, `update.sh`, the three `wire` scripts, `shutdown-nudge.sh` and the scheduler functions
  were read, not run. Every finding about them is INFERENCE.
- `runtime/perma-find.sh` (1,197 lines): header and side-effect points only, plus one run. It did not
  change since `v1.17.3`.
- `runtime/stale-loops.sh` and `runtime/context-meter.sh`: read in full, one run of the first, no fault
  injection.
- `runtime/make-backup.sh` and `runtime/nightly-consolidate.sh`: read, not run.
- `.github/workflows/ci.yml` lines 184-445 (the upgrade-path job) and 543-743: skimmed.
- Command files other than `perma-upgrade.md`, `perma-unregister.md` and parts of the two consolidate
  files; `runtime/roles/pm.md`.
- Linux and Windows: nothing was run there. Two sessions at once: not probed (the fixed-name
  `<file>.tmp` in `block-merge.sh` and the non-atomic `json.dump` in the wires are the places to look).
- An old install upgraded across several releases by its own old `update.sh`: reasoned about, not run.
