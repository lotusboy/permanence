# Synthesis: whole-repo Two-Pass review of Permanence's machinery

Base commit `4a9cc80` (`v1.17.3-7`). Written 2026-12-04 by a fresh agent that wrote neither pass.
Inputs: `04-pass1-output.md` (26 findings), `05-pass2-output.md` (21 findings), and the reviewed files
(`runtime/`, `.githooks/`, `.github/workflows/ci.yml`).

## 1. Bottom line

**Verdict.** Each script on its own is careful. The defects sit where one part trusts something
another part does not guarantee. Nothing is P0. Six findings are P1. Two of those are Andon items.

**Merged counts.** 33 findings: **0 P0, 6 P1, 15 P2, 9 P3, 3 info.**

- 14 findings were found by both passes.
- 12 came from Pass 1 only.
- 7 came from Pass 2 only.
- 3 further items come from neither pass. They are held back in section 5.

**Andon (stop-and-look) items.**

- **S-1, security.** The pre-push privacy guard scans nothing on a plain `git push --force` when the
  remote's tip is not in the local clone. A private word reached the "public" repo. I re-ran it.
- **S-2, data loss.** `update.sh --apply` overwrites an owner's uncommitted file when a release adds a
  file at the same path. The trigger is narrow. The loss is permanent. Pass 2 rated this P2 and did
  not call it Andon. I keep Pass 1's P1 and Andon, because the file was never in git.

**The first thing to fix is S-1.** It is the only finding that publishes private text. The fix is
about 30 minutes with a test.

**The four P1 findings in `runtime/update.sh` (S-2, S-3, S-4, S-5) should be planned together.** They
are separate defects. They touch the same 100 lines. S-5's most likely trigger today arrives through
S-7.

### How to read each finding

Every finding says how far it was checked. Three words are used:

- **Re-run** means I ran the reproduction myself, on a copy in my scratch folder, with a scratch
  `HOME` and the refusing scheduler stubs first on `PATH`.
- **Read** means I read the code and the pass's recorded output and they agree. I did not run it.
  My rules forbid running `install.sh`, `update.sh`, `migrate-from-brain.sh`, `shutdown-nudge.sh` and
  the functions in `schedule-task.sh`, even on a copy. Every finding that rests on such a run is
  judged this way and says so.
- **INFERENCE** means nobody ran it. It is a lead. Each one names the check that would settle it.

Time estimates are mine. Each includes writing a test. They are estimates, not measurements.

### Where the passes disagreed, and how it was settled

1. **S-1 trigger.** Pass 1 said `--force` or `--force-with-lease` without fetching. Pass 2 said
   `--force` or a `+refspec`. My run settles it: `--force-with-lease` without a fetch is rejected by
   git itself ("stale info"), so only a plain force push leaks.
2. **S-8 reach.** Pass 2 listed the Antigravity, Cursor and Devin hook scripts as a sound seam,
   because they pass `PERMA_DIR` on. Pass 1 listed them as affected. My run settles it: all three
   print `{}` and do nothing at a non-default location. They pass on a value they computed from the
   default.
3. **Test suite.** Pass 1 saw 2 errors. Pass 2 saw 240 tests pass. Pass 1 explains its 2 errors: its
   copy had no `.git`. That is not a repo defect, so Pass 1's I-3 is dropped. I did not run the suite,
   because two of its files run `install.sh` and `update.sh`.
4. **Severity.** The passes differed on six findings (S-2, S-5, S-6, S-9, S-11, S-12). Each starts
   at the higher rating. I moved two findings down after checking: S-9 and S-22. Each says why.

### Method and limits

- I read every file a finding cites. I re-ran every reproduction my rules allow. The scripts I used
  are in my scratch folder, not in the repo.
- I did not run `install.sh`, `update.sh`, `migrate-from-brain.sh`, `shutdown-nudge.sh` or the
  functions in `schedule-task.sh`. No command was refused by the permission system.
- For the `update.sh` findings (S-2 to S-5, S-7, S-23) I ran only the single git commands the script
  uses, on a scratch repo, and judged the rest from the code and the passes' recorded output.
- I did not run the test suite. Two of its files run the installer and the upgrade script.
- Nothing was run on Linux or Windows. No harness was run.
- I did not read the owner's real Permanence, Claude Code's own data, shell history or memory files.
- Two of my own probes were wrong on the first run and were corrected before use: a control that
  pushed a commit already on the remote, and a fixture whose empty folder had been removed. Neither
  result is used above.

## 2. Findings by severity

### P1

#### S-1 — P1 — Andon — the pre-push guard scans nothing on a force push when the remote tip is not local

- **Where:** `.githooks/pre-push:62-67`.
- **What happens:** For an existing remote branch the hook lists commits with
  `git rev-list remote_sha..local_sha`. If `remote_sha` is not in the local clone, `git rev-list`
  exits 128. Line 67 sends the error to `/dev/null`. The loop runs zero times. No commit is scanned.
  The hook exits 0. The push goes through.
- **When:** The remote branch was moved by something other than this clone (the host's "Update
  branch" button, a merge on the host, a push from another machine). The owner then pushes with
  `--force` or a `+refspec` without fetching first.
- **Not when:** An ordinary push (git rejects it as non-fast-forward). `--force-with-lease` without
  a fetch (git rejects it as "stale info").
- **Evidence: Re-run.** Words list `acme`. Control: an ordinary push of the line `client is Acme Ltd`
  was stopped (exit 1, one `STOPPED` line). Then a second clone moved the remote branch. The same
  commit pushed with `--force` went through (exit 0, no `STOPPED` line), and the "public" repo held
  `client is Acme Ltd`. `git rev-list` with an unknown id returned 128.
- **Origin:** both (Pass 1 P1-1, Pass 2 P1-1). **Severity:** P1 in both; kept.
- **Smallest fix:** Before line 67, test `git cat-file -e "$remote_sha^{commit}"`. If it fails, use
  the new-ref range from line 63. If `git rev-list` itself fails, stop the push with a message. A
  guard must fail closed. About 30 minutes.

#### S-2 — P1 — Andon — `update.sh --apply` overwrites an owner's uncommitted file when a release adds that path

- **Where:** `runtime/update.sh:323` (the checkout). The conflict test at `:227-233` compares commits
  only. The guard at `:47` looks at tracked files only.
- **What happens:** The owner has a new, uncommitted file under `runtime/`, `docs/`, `design/` or
  `templates/`. A release adds a file with the same path. `HEAD` and the recorded version both lack
  the path, so the "did you change it" test says no. The checkout replaces the file on disk. The dry
  run lists the path as a plain `A` and says nothing about the local file. `SPEC.md:48` says a file
  the owner added is "kept exactly as they are".
- **When:** Only on a name collision with a newly shipped file. That is unlikely. When it happens
  the content is gone, because it was never committed.
- **Evidence: Read, with the git steps Re-run.** Both passes reproduced it through `update.sh`. I did
  not run `update.sh`. I ran the three git steps it uses, on a scratch repo: the `:47` guard returned
  0 with the untracked file present; both blob lookups returned empty, which reads as "not changed";
  `git checkout <tag> -- <path>` replaced `MY OWN TOOL - not committed` with `template newtool`.
- **Origin:** both (Pass 1 P1-2, Pass 2 P2-1). **Severity:** kept at P1, the higher of the two. The
  loss is silent, permanent and absent from the dry run. It is not P0 because of the narrow trigger.
- **Smallest fix:** Before the checkout, for each path the release adds that exists on disk and is
  not in `HEAD`: compare it with the release's blob, and if it differs, route it to `CONFLICTS`.
  About 45 minutes.

#### S-3 — P1 — `update.sh` ignores a failed checkout, records the new version, and the install stays on old machinery

- **Where:** `runtime/update.sh:323` (`... 2>/dev/null || true`), `:382` (version write), `:228-230`
  (the "yours" bucket that then holds the files).
- **What happens:** If the checkout fails, nothing is delivered and nothing is said. `CONFLICTS` is
  empty, so the new tag is written to `_meta/VERSION`. On the next run, each undelivered file differs
  from the recorded version and the release does not differ from the recorded version. That is the
  script's definition of "you customised it". The files are listed as yours and never applied. The
  run prints a success line. The state does not heal by itself.
- **When:** Any checkout failure. Pass 2 used a stale `.git/index.lock` (a killed git process, or an
  editor's git integration holding the lock). The comment at `:91-94` records that this same
  `|| true` hid a failed checkout once before.
- **Evidence: Read, with the git steps Re-run.** Pass 2 reproduced it through `update.sh` and showed
  three runs. I ran the git steps on a scratch repo: with a stale lock the checkout returned 128;
  with `|| true` the status became 0 and the file kept its old content; `git add` also failed;
  `git diff --cached --quiet` returned 0, which leads to the "Already up to date" branch. With the
  version file naming the new tag, both files fell in the "yours" bucket.
- **Origin:** Pass 2 only (P1-2). **Severity:** P1; kept.
- **Smallest fix:** Check the status of the checkout at `:323` and of `git rm` at `:327`. On
  failure, print git's error and exit before `install.sh` runs and before the version is written.
  About 45 minutes.

#### S-4 — P1 — an install cloned from `main` between releases is told it "customised" files it never touched

- **Where (seam):** `QUICKSTART.md:10-11` (clones the default branch, then removes `.git`) →
  `_meta/VERSION` (names the last tag) → `runtime/update.sh:228`.
- **What happens:** `update.sh` assumes the owner's files equalled the template at the tag in
  `_meta/VERSION` on install day. `main` is often ahead of that tag. QUICKSTART discards `.git`, so
  the real starting commit is lost. Every machinery file that differs between the tag and the cloned
  `main` reads as "you changed it". At the next release that edits such a file it becomes a
  conflict. `update.sh:381` then keeps the recorded version back until the owner resolves a conflict
  they did not create.
- **When:** Any install made by QUICKSTART step 1 on a day when `main` holds machinery changes that
  are not yet tagged. That is true today.
- **Evidence: Read.** Pass 1 reproduced it through `update.sh`. I did not run it. I checked the
  inputs: `git describe` gives `v1.17.3-7`; `git diff --stat v1.17.3 HEAD` over the machinery paths
  lists exactly two files, `runtime/commands/perma-consolidate.md` and `runtime/roles/pm.md`. Those
  are the two files in Pass 1's recorded output. The logic at `:227-233` gives the result Pass 1
  recorded.
- **Origin:** Pass 1 only (P1-3). **Severity:** P1; kept. It is on the default install path.
- **Smallest fix:** Two options from Pass 1. Option A: QUICKSTART clones the latest release tag, and
  CI fails a merge to `main` that changes a machinery path without a version bump. Option B: record
  the exact template commit at install time and compare against that. Option A is about 20 minutes
  for QUICKSTART plus about 45 for the CI check. Option A changes how releases are cut, so it needs
  the owner's decision (see section 6, question 5).

#### S-5 — P1 — `update.sh` prints "✅ … committed" when the commit failed

- **Where (seam):** `runtime/update.sh:416-417` and `:419-420`; the same unchecked commit at `:125`
  and `:352`. The other side is the `pre-commit` hook that `runtime/install.sh:31` arms in the same
  repository.
- **What happens:** No `git commit` status is checked. The success line prints whatever happened.
  After a failed commit: `HEAD` is unchanged, `_meta/VERSION` on disk names the new version,
  everything is left staged, and the script exits 0. The next run stops with "staged changes".
- **When:** The commit fails. Today the likely cause is the people-rule guard blocking it, because
  `update.sh:406` stages the owner's own untracked notes (S-7). Other causes: no git identity, a
  locked index.
- **Evidence: Read, with the git step Re-run.** Both passes reproduced it through `update.sh`. I ran
  the git step: a commit with a failing `pre-commit` hook returns 1 and leaves `HEAD` unchanged. The
  code does not test that status.
- **Origin:** both (Pass 1 P1-4, Pass 2 P2-3 first half). **Severity:** kept at P1, the higher of
  the two. The script reports success, exits 0, and leaves the version file ahead of the commit.
- **Depends on:** Fixing S-7 removes today's main trigger. S-5 still needs its own fix, because a
  commit can fail for other reasons.
- **Smallest fix:** Test each `git commit`. On failure, say what failed and that the changes are
  staged, exit non-zero, and do not print the ✅ line. About 20 minutes.

#### S-6 — P1 — every wired hook command is an unquoted path, so a space in the path breaks all hooks

- **Where:** `runtime/bindings/claude-code/wire:205,218,224,227`; `runtime/bindings/cursor/wire:32-33`;
  `runtime/bindings/devin/wire:38-39`; `runtime/bindings/antigravity/wire:35-36`. Compare
  `runtime/install.sh:43-48,59`, which quotes the scheduler command for this exact reason.
- **What happens:** The value written to the harness's settings is the bare path. If the harness
  runs the `command` string through a shell, the path splits at the space. Session start, the
  forcing read, the context meter and the pre-compact hook all fail. `install.sh` still prints
  "wired" and `done.`.
- **When:** The install path holds a space. That is rare on macOS. It is common on Windows, where
  the profile folder is often the person's full name.
- **Evidence: shell side Re-run; harness side INFERENCE.** I ran a bare path with a space through
  `/bin/sh -c`: `No such file or directory` at the first word. The same path in quotes ran. Neither
  pass, nor I, ran a harness under a spaced path. To confirm: one install under such a path, then
  open a session. About 15 minutes.
- **Origin:** both (Pass 1 P2-8, Pass 2 P1-3). **Severity:** kept at P1, the higher of the two.
  Where it triggers, every hook is dead while the install reports success. The harness link is not
  verified, so confirm before treating it as certain.
- **Smallest fix:** Write the command with `shlex.quote`. Match the quoted and the bare form when
  testing "already present", so a re-run adds no duplicate. `shlex.quote` leaves a path with no
  special character unchanged, so existing installs see no change. About 60 minutes for four wires.

### P2

#### S-7 — P2 — the upgrade commit sweeps in the owner's untracked files, including design notes

- **Where:** `runtime/update.sh:406` (`git add -A -- "${EXISTING_PATHS[@]}"`); `:37` (`design` and
  `docs` are in `PATHS`). The header at `:13-16` says it never touches design notes. The comment at
  `:391-393` says the tree "was guaranteed clean"; the guard only checks tracked files.
- **What happens:** Any untracked file under `runtime/`, `docs/`, `design/` or `templates/` is
  committed under the message "machinery refreshed". That includes the per-install settings
  (`runtime/.role` and the others), because the shipped `.gitignore` does not list them. A
  half-written note in `design/` goes in too. This is what feeds S-5.
- **Evidence: Read, with the git step Re-run.** Both passes showed the upgrade commit holding the
  owner's files. I ran `git add -A -- runtime design` on a scratch repo with an untracked
  `runtime/.role` and `design/my-draft.md`: both were staged. I checked `.gitignore`: it has no line
  for the per-install settings.
- **Origin:** both (Pass 1 P2-1, Pass 2 P2-2). **Severity:** P2 in both; kept.
- **Smallest fix:** Stage tracked files only: `git add -u`. Run it once per path, not once for the
  list. I checked this: one call with a path that holds no tracked file exits 128 and stages nothing
  for any path. About 20 minutes.

#### S-8 — P2 — an install at a non-default location is wired to hooks and a nightly job that do nothing

- **Where (seam):** the wires write a bare script path (same lines as S-6); `runtime/install.sh:59`
  schedules a bare path. Each target script then computes `PERMA="${PERMA_DIR:-$HOME/permanence}"`:
  `runtime/session-start.sh:7`, `runtime/session-load.sh:9`, `runtime/nightly-consolidate.sh:26`,
  `.githooks/post-commit:4`, and the three other bindings' hook scripts. `QUICKSTART.md:21-22` offers
  the override.
- **What happens:** The hook's environment does not carry `PERMA_DIR` unless the owner exported it
  where the harness was started. Without it, the hook finds no `~/permanence` and exits 0 in
  silence. The install reports every binding "wired". The launchd job never carries it: the plist
  written by `runtime/schedule-task.sh:168-190` has no environment block.
- **Evidence: hook side Re-run; nightly side Read.** From a copy at a non-default place:
  `session-start.sh` with no `PERMA_DIR` gave exit 0 and 0 bytes; with it set, 804 bytes starting
  `[perma] Registered stream`. The Cursor, Devin and Antigravity hook scripts each printed `{}`. The
  nightly job was not run.
- **Origin:** both (Pass 1 P2-2, Pass 2 P2-4). **Severity:** P2 in both; kept.
- **Smallest fix:** In each entry script, when `PERMA_DIR` is unset, derive the folder from the
  script's own location, as `runtime/migrate-from-brain.sh:24` does. About 60 minutes. Note: the
  installed commands also name `~/permanence` in their text (for example
  `runtime/commands/perma-unregister.md:46`), so full support for another location is a larger job.
  The other option is to stop offering the override in QUICKSTART (see section 6, question 2).

#### S-9 — P2 — on Linux the nightly consolidation can never run, while install schedules it

- **Where (seam):** `runtime/schedule-task.sh:196-200` (cron backend) →
  `runtime/nightly-consolidate.sh:99` (`/usr/sbin/ioreg`), `:109-115`, `:168-172` (`caffeinate`).
  Claim at `QUICKSTART.md:31`: "Works on macOS and Linux with no changes."
- **What happens:** `ioreg` exists only on macOS. Without it, idle time reads as 999999. The awake
  gate sleeps in a loop for 180 minutes, logs an ERROR and exits 1, every day. If the gate were
  passed, the `caffeinate` check exits 69.
- **Evidence: Read; not run on Linux by anyone (INFERENCE).** The code path is as both passes
  describe. To confirm on Linux: run the script and read `runtime/logs/nightly-consolidate.log`
  after three hours.
- **Origin:** both (Pass 1 P2-3, Pass 2 P1-4). **Severity:** moved down from P1 to P2. Reason: the
  failure is logged with an accurate cause (`:113`), and `/perma-brief` reads that log
  (`runtime/commands/perma-brief.md:21-24`), so it is a dead optional feature with a loud log, not a
  silent one. Nobody has run it on Linux.
- **Smallest fix:** Apply the awake gate and `caffeinate` only when `uname -s` is `Darwin`. Or say
  in QUICKSTART that the nightly pass is macOS-only and do not schedule it elsewhere. About 30
  minutes either way. Needs question 1 in section 6 answered first.

#### S-10 — P2 — the pre-push guard does not read the names of renamed, empty or binary files, nor tag messages

- **Where:** `.githooks/pre-push:71` (`grep -E '^(\+|\+\+\+ )'`). Its header at `:19-20` says it
  reads "the names of the files it touches".
- **What happens:** Names are taken from `+++` lines only. A pure rename, a new empty file and a
  binary file produce no `+++` line. An annotated tag's own message is never read.
- **Evidence: Re-run.** Words list `acme`. Four pushes went through with exit 0 and no `STOPPED`
  line: a rename to `acme-rollout-plan.md`, an empty `acme-empty.md`, a binary `acme-logo.png`, and a
  tag with the message "release for Acme". Control: a new text file named `acme-notes.md` was stopped.
- **Origin:** both (Pass 1 P2-4: rename, empty, tag; Pass 2 P2-5: binary, empty, rename).
  **Severity:** P2 in both; kept.
- **Smallest fix:** Add `git show --format= --name-only --no-renames "$c"` to the scanned text. For
  a pushed annotated tag, also scan `git cat-file -p` of the tag object. About 30 minutes.

#### S-11 — P2 — the pre-commit people guard checks nothing under common git settings, and a line starting `++ ` hides the rest of a file

- **Where:** `.githooks/pre-commit:70-78`.
- **What happens:** The reader expects `+++ b/<path>`. With `diff.mnemonicPrefix`, `diff.noprefix`,
  `diff.dstPrefix` or `diff.external` set, no line has that form. Every added line is dropped and
  the hook exits 0. Separately, an added line whose text starts with `++ ` appears in the diff as
  `+++ …`, is taken for a file header, and the later lines of that file are skipped.
- **Evidence: Re-run.** Staged `He is useless.` in a stream's `PEOPLE.md`. Default config: exit 1.
  Each of the four settings: exit 0. Default config again: exit 1. New file with `++ agreed` above
  the flagged line: exit 0. Same file without that line: exit 1.
- **Origin:** both (Pass 1 P3-1: the `++ ` line; Pass 2 P2-7: both parts). **Severity:** kept at
  P2, the higher of the two. Two of the settings are common, and the guard goes silent with no sign.
- **Smallest fix:** Call `git -c diff.noprefix=false -c diff.mnemonicPrefix=false diff --cached
  --no-ext-diff --src-prefix=a/ --dst-prefix=b/ …`. Accept a `+++ ` header only directly after a
  `--- ` line. About 30 minutes.

#### S-12 — P2 — a private-words file with Windows line endings switches the pre-push guard off

- **Where:** `.githooks/pre-push:44`. Related, same file: `:31` sets the default path from `$HOME`
  and ignores `PERMA_DIR`.
- **What happens:** Each pattern keeps its trailing carriage return. No line ever matches. The guard
  says nothing.
- **Evidence: Re-run.** One unpushed commit adding "Acme third". With the words file ending in a
  plain newline: stopped (exit 1). With the same file written with a carriage return and newline:
  pushed (exit 0). The `:31` point is by reading.
- **Origin:** both (Pass 1 P3-2, Pass 2 P2-6). **Severity:** kept at P2, the higher of the two. The
  whole guard is off, in silence, on a platform QUICKSTART names.
- **Smallest fix:** `tr -d '\r'` when building the patterns file. Default the path to
  `${PERMA_DIR:-$HOME/permanence}`. About 10 minutes.

#### S-13 — P2 — the block merge replaces a symlinked `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` with a regular file

- **Where:** `runtime/lib/block-merge.sh:48` and `:71` (`mv "$dst.tmp" "$dst"`). Callers:
  `runtime/bindings/claude-code/wire:185`, `runtime/install.sh:85-88`, the Devin and Antigravity wires.
- **What happens:** An owner who keeps the file as a link into a dotfiles repository loses the link.
  The dotfiles copy stops receiving edits. Nothing says so. The new file takes the default mode, not
  the original's.
- **Evidence: Re-run.** I sourced the library and called `_perma_block_merge` on a link whose target
  had mode 600. First run (the `:71` path): the link became a regular file, mode `-rw-r--r--`, and
  the dotfiles copy held 0 `perma:begin` lines. Second run on a fresh link whose target already held
  the block (the `:48` path): again a regular file, mode `-rw-r--r--`.
- **Origin:** both (Pass 1 P2-6, Pass 2 P2-8). **Severity:** P2 in both; kept.
- **Smallest fix:** When the target is a link, write through it: `cat "$dst.tmp" > "$dst" && rm
  "$dst.tmp"`. Keep the rename for a regular file, because the rename is atomic. About 20 minutes.

#### S-14 — P2 — `make-backup.sh` leaves an unencrypted copy of the whole Permanence readable by other accounts in `/tmp`

- **Where:** `runtime/make-backup.sh:36` (`mktemp /tmp/permanence.bundle.XXXXXX`) and `:54`
  (`git bundle create`).
- **What happens:** `mktemp` makes the file `0600`. `git bundle create` replaces it through a lock
  file, so it takes the default mode, `0644`. It holds every stream in plain form until the script
  ends. If the run is killed, the trap does not fire and the file stays.
- **Evidence: Re-run for the mode.** In my scratch folder, not `/tmp`: after `mktemp`, `-rw-------`;
  after `git bundle create`, `-rw-r--r--`. `make-backup.sh` itself was not run by anyone (it needs
  `age` and a key). Lead, not checked: the script's other temporary files (`:37`, `:71-72`) are in
  `/tmp` too.
- **Origin:** both (Pass 1 P2-7, Pass 2 P2-9). **Severity:** P2 in both; kept.
- **Smallest fix:** `umask 077` at the top of the script. Better: make the temporaries inside a
  `mktemp -d` folder. About 15 minutes.

#### S-15 — P2 — the nightly run's tool grant lets `git log` write any file (part INFERENCE)

- **Where:** `runtime/nightly-consolidate.sh:178` (`"Bash(git log:*)"` and the three
  `git -C … log:*` grants). `SPEC.md:27` calls the grant "a real permission boundary".
- **What happens:** `git log --output=<file>` writes `<file>`, and `--format` chooses the text. The
  run is unattended. It reads notes that can hold pasted third-party text. A run that followed an
  instruction planted in such text could write chosen text to any path the account can write.
  `Read`, `Glob` and `Grep` are granted with no path limit.
- **Evidence: git side Re-run; harness side INFERENCE.** `git log -1 --format='tformat:…'
  --output=<file>` replaced the file's content, exit 0. Whether the harness's prefix rule admits
  that command was not run by anyone. To confirm: one headless call with only that grant.
- **Origin:** both (Pass 1 P2-13, Pass 2 P2-10). **Severity:** P2 in both; kept.
- **Smallest fix:** Replace the `git log` grants with one wrapper script that accepts only a stream
  path and a count, and grant only that script. Or correct the SPEC sentence. About 60 minutes.

#### S-16 — P2 — `install.sh` prints `done.` and "nightly consolidate: daily at …" when no job was scheduled, and always exits 0

- **Where:** `runtime/install.sh:59`, `:149`, `:165-169`; `runtime/schedule-task.sh:155-156`,
  `:191-194`; `runtime/update.sh:371` (the status of `install.sh` is not used).
- **What happens:** `schedule_task` returns 0 on every path: skipped by the HOME guard, refused by
  the ownership guard, or a failed `launchctl bootstrap`. `install.sh` never counts scheduling in
  `INSTALL_FAILED` and always prints the "daily at" line. `install.sh` ends with `echo`, so "done,
  WITH FAILURES" is invisible to `update.sh`.
- **Evidence: Read.** The code is as described. Pass 2 saw "scheduling skipped" followed by "daily
  at 05:30" and `done.` in its scratch upgrade run. The failed-bootstrap path was not run by anyone.
  Pass 2's idea that `bootout` followed at once by `bootstrap` can fail is INFERENCE.
- **Origin:** Pass 2 only (P2-12, plus the second half of P2-3). **Severity:** P2; kept.
- **Smallest fix:** Return non-zero from `schedule_task` when nothing was scheduled. Print the
  "daily at" line only on success, and "not scheduled" otherwise. End `install.sh` with
  `exit "$INSTALL_FAILED"` and have `update.sh` report it. A skip by the HOME guard is intended, so
  it should be reported, not counted as a failure. About 40 minutes.

#### S-17 — P2 — `migrate-from-brain.sh` stops after the move, and its "re-run" advice cannot work

- **Where:** `runtime/migrate-from-brain.sh:46-49` (jobs unloaded), `:53` (move), `:72-75` (check
  and exit), `:28-30`.
- **What happens:** The uncommitted-changes check runs after the old jobs are unloaded and after the
  folder is moved. When it fails it says "commit or stash first, then re-run". The re-run finds no
  old folder and exits 0 with "nothing to migrate". The install is left half way: folder moved, old
  machinery, hooks still naming the old folder, scheduled jobs gone.
- **When:** Only an install that predates the rebrand and has uncommitted machinery edits.
- **Evidence: Read.** Pass 2 reproduced it on a copy. I did not run it. The order of lines 46, 53
  and 72 gives the result Pass 2 recorded.
- **Origin:** Pass 2 only (P2-11). **Severity:** P2; kept. The audience is small.
- **Related notes from Pass 1 (by reading, not rated there):** the script calls `launchctl` with no
  HOME guard (`:46-49`); it fixes the new location to the default (`:23`); it does not save
  `settings.json` when it only removed one hook from a mixed entry (`:143-152`). I read `:143-152`
  and agree with the last point.
- **Smallest fix:** Run the check against the old folder before line 46, so nothing has changed
  when it fails. About 20 minutes. If no such install remains, deleting the script is smaller (see
  section 6, question 3).

#### S-18 — P2 — the Antigravity binding wires an always-allow hook on every tool call, which now has no job (INFERENCE)

- **Where:** `runtime/bindings/antigravity/wire:56-58` (matcher `*`);
  `runtime/bindings/antigravity/pre-tool-use-hook.sh:7` (`echo '{"decision": "allow"}'`).
- **What happens:** The hook's own comment says a missing or malformed response "fails closed and
  blocks the tool call". So if the Permanence folder is moved or deleted, every Antigravity tool
  call in every project would be blocked by a hook that does nothing useful. Second risk: `allow` on
  `*` may answer the tool's own approval prompts. That is not known.
- **Evidence: INFERENCE.** I read the two files; the text is as quoted. Antigravity was not run by
  anyone. To confirm: rename the script and make one tool call; then check whether a tool that
  normally prompts still prompts with the hook present.
- **Origin:** Pass 1 only (P2-9). **Severity:** P2; kept as given.
- **Smallest fix:** Stop wiring it, and have the wire remove the `perma-pre-tool-use` key, as it
  already removes `perma-agent-roles` at `:66`. About 20 minutes after the check.

#### S-19 — P2 — `/perma-unregister` stages the whole Permanence, so its "revert to undo" also undoes unrelated notes

- **Where:** `runtime/commands/perma-unregister.md:46` (`git -C ~/permanence add -A`). Compare
  `runtime/commands/perma-shutdown.md:24`, which says not to use `git add -A` for this reason.
- **What happens:** Uncommitted edits in every other stream are committed under "unregister
  \<stream\>". Step 7 says reverting that commit restores the stream. The revert would also remove
  those other edits from the working tree. Nothing is lost: the edits are in the commit. Also, the
  prompt at `:35` asks "Delete … and its history?", but history is kept.
- **Evidence: Read.** The text is as quoted. That a model follows the step as written is INFERENCE.
- **Origin:** Pass 1 only (P2-10). **Severity:** P2; kept as given.
- **Smallest fix:** `git add -A -- <stream>/ _meta/REGISTRY.md`. Reword the prompt: history stays in
  git. About 10 minutes.

#### S-20 — P2 — a Windows-style working folder never resolves to a stream (harness side INFERENCE)

- **Where:** `runtime/resolve-stream.sh:26` (`case "$ws" in (/*) ;; (*) continue;; esac`), reached
  from `runtime/session-start.sh:44`. `QUICKSTART.md:31-33` says Windows works under Git Bash.
- **What happens:** A registry row must start with `/`. If the harness sends the working folder as
  `C:\…`, neither spelling of the row can match it. No stream loads.
- **Evidence: script side Re-run; harness side INFERENCE.** `C:\work\proj` gave nothing.
  `C:/work/proj` gave nothing. `/c/work/proj` resolved. A row written as `C:\…` matched nothing.
  Whether Claude Code on Windows sends `C:\…` was not checked by anyone. CI's Windows job checks
  that hooks are wired, not that a stream resolves. To confirm: log the hook's input on Windows.
- **Origin:** Pass 1 only (P2-11). **Severity:** P2; kept as given. If the check confirms it, the
  core function is off on Windows and the rating should rise.
- **Smallest fix:** Normalise both sides with `cygpath -u` when it exists. Add one CI step that
  resolves a row on Windows. About 60 minutes after the check.

#### S-21 — P2 — `generate-contents.sh` writes filesystem data instead of dates under GNU `stat` (INFERENCE)

- **Where:** `runtime/generate-contents.sh:23` and `:27`.
- **What happens:** On GNU, `stat -f` means "filesystem status". The call at `:23` would fail for
  the operand `%m` but still print a status block for the file, and only then add the epoch from the
  fallback. The call at `:27` would print a filesystem line, which is non-empty, so it is used as
  the date. The file's own comment at `:17-21` assumes the first call prints nothing on GNU.
- **Evidence: INFERENCE.** No GNU `stat` here. I checked that the one test
  (`runtime/tests/test_list_streams.py:96-103`) only asserts that `CONTENTS.md` exists. To confirm
  on Linux: run the script and read any `CONTENTS.md`.
- **Origin:** Pass 1 only (P2-12). **Severity:** P2; kept as given.
- **Smallest fix:** Choose the flavour once (`stat --version >/dev/null 2>&1` means GNU) and call
  only that form. About 20 minutes. Needs question 1 in section 6 answered first.

### P3

#### S-22 — P3 — `install.sh` joins a new ignore rule onto the last line of a `.gitignore` that has no final newline

- **Where:** `runtime/install.sh:35-37`; `runtime/update.sh:372-373` then commits the result.
- **What happens:** `printf '%s\n' "$ig" >> .gitignore` joins onto an unterminated last line. The
  owner's last ignore rule stops working. A file it protected becomes visible to the next
  `git add -A`.
- **Evidence: Re-run.** I copied the three lines out and ran them on a file ending
  `_personal/secrets.env` with no newline. Result: `_personal/secrets.env__pycache__/`. `git status`
  then listed `_personal/secrets.env` as untracked.
- **Origin:** Pass 1 only (P2-5). **Severity:** moved down from P2 to P3. Reason: the template's
  `.gitignore` at this commit already holds all three lines and ends with a newline, so a current
  install appends nothing. Only an install whose `.gitignore` predates one of the lines (at
  `v1.5.0` the file lacked `.pytest_cache/`) and lacks a final newline is hit, once.
- **Smallest fix:** Before appending, add a newline when `tail -c1 .gitignore` is not one. About 5
  minutes.

#### S-23 — P3 — a source with no tags, or without the recorded tag, can never upgrade

- **Where:** `runtime/update.sh:87-88`, `:214`, `:245-247`, `:382`.
- **What happens:** With an untagged source, the recorded version is not a known ref, so every
  changed file is held as a conflict on every run. Also, `:382` writes the literal text `FETCH_HEAD`
  as the version when there is no tag.
- **Evidence: Read.** Pass 2 reproduced the first part on a copy. I did not run it. My reading of
  the second part, not run: on the next run the recorded version `FETCH_HEAD` resolves to the newly
  fetched commit, which is also the target, so every upstream change would read as "yours".
- **Origin:** Pass 2 only (P3-1). **Severity:** P3; kept. The public template has tags.
- **Smallest fix:** Write the commit id, not the text `FETCH_HEAD`. About 15 minutes. Pass 2's fuller
  fix (treat a file as unmodified when it equals an earlier commit of the source) is about 45.

#### S-24 — P3 — registry rows that fail with no signal

- **Where:** `runtime/resolve-stream.sh:26`, `:31-33`; `runtime/session-start.sh:120-122`;
  `runtime/session-load.sh:44`.
- **What happens:** A path cell in backticks resolves to nothing. A stream cell in backticks
  resolves to the name with its backticks. A row whose letter case differs from the working folder
  resolves to nothing. A row naming a stream with no folder makes both hooks tell the session to
  read files that do not exist.
- **Evidence: Re-run.** All four: `` `/work/ticks` `` gave nothing; a backticked stream cell came
  back with its backticks; `/work/case` against a row `/Work/Case` gave nothing; a row with no
  stream folder printed "Registered stream … read the stream's operational files now".
- **Origin:** Pass 2 only (P3-2). **Severity:** P3; kept.
- **Smallest fix:** Strip backticks from both cells. Have `session-start.sh` say so when the stream
  folder is missing. `runtime/resolve-path.sh:19-22` uses the same parser, so it needs the same
  change. About 40 minutes.

#### S-25 — P3 — a cleared events outbox stops delivery until it grows past the old cursor

- **Where:** `runtime/events-listen.sh:37-38`. The cursor is a line count.
- **Evidence: Re-run.** Cursor at 3. I removed the outbox and emitted one event. Result: outbox 1
  line, delivered 0, cursor still 3.
- **Origin:** both (Pass 1 P3-3 second half, Pass 2 P3-3). **Severity:** P3 in both; kept.
- **Smallest fix:** If `total` is less than `seen`, set `seen=0`. About 5 minutes.

#### S-26 — P3 — nightly alerts pile up in the outbox when delivery is off, then arrive all at once

- **Where:** `runtime/nightly-consolidate.sh:32-39` (the comment says the alert "no-ops harmlessly
  if events aren't enabled"); `runtime/emit-event.sh:26` appends regardless.
- **What happens:** Each stream has its own cursor, starting at 0. The first time a listener runs
  for a stream, it gets every alert ever written.
- **Evidence: Re-run.** Three alerts emitted with no listener wired: outbox 3 lines. A first
  listener run delivered all 3.
- **Origin:** Pass 1 only (P3-3 first half). **Severity:** P3; kept.
- **Smallest fix:** Skip the alert when no listener hook is wired, or cap delivery by age. About 20
  minutes.

#### S-27 — P3 — `shutdown-nudge.sh --install <time>` does not validate the time (INFERENCE)

- **Where:** `runtime/shutdown-nudge.sh:34,40` → `runtime/schedule-task.sh:185`, inside the block
  that writes the plist (`:168-190`).
- **What happens:** A time such as `5pm` fails in the arithmetic after the plist has been opened for
  writing.
- **Evidence: arithmetic Re-run; the function itself not run (forbidden to me).** A stand-alone
  copy of the construct with `5pm` printed `10#5pm: value too great for base`, stopped the script,
  and left the output file holding only its first line.
- **Origin:** Pass 1 only (P3-4). **Severity:** P3; kept.
- **Smallest fix:** The same `case` test that `runtime/install.sh:53-58` uses. About 10 minutes.

#### S-28 — P3 — an owner's edit to an installed command is lost on the second install run

- **Where:** `runtime/bindings/claude-code/wire:28`.
- **What happens:** Every run copies the installed command to `.perma-bak` with no change test. Run
  one saves the owner's edit in the backup. Run two overwrites the backup with run one's fresh copy.
  Agents (`:66-76`) and skills keep edits properly.
- **Evidence: Read.** Line 28 is as described. Not run by anyone.
- **Origin:** Pass 1 only (P3-5). **Severity:** P3; kept.
- **Smallest fix:** Back up only when the installed copy differs, as the agents block does. About
  15 minutes.

#### S-29 — P3 — on Linux a failed `crontab -l` would replace the user's crontab with one line (INFERENCE)

- **Where:** `runtime/schedule-task.sh:199`.
- **What happens:** "No crontab" and "could not read it" look the same to the script. In the second
  case the new crontab holds only Permanence's line.
- **Evidence: INFERENCE.** The line is as described. Nobody showed a case where `crontab -l` fails
  and `crontab -` then succeeds.
- **Origin:** Pass 1 only (P3-6). **Severity:** P3; kept as given.
- **Smallest fix:** On a non-zero `crontab -l` whose error is not "no crontab for", stop. About 15
  minutes.

#### S-30 — P3 — the Windows task command nests unescaped double quotes (INFERENCE)

- **Where:** `runtime/schedule-task.sh:209`, with the command built at `runtime/install.sh:59`.
- **What happens:** The task command is `"<bash>" -lc "<command>"`, and `<command>` itself holds the
  install path in double quotes. The inner quotes end the outer argument.
- **Evidence: INFERENCE.** The nesting is plain from the two lines. No Windows machine was used. The
  file's own header (`:8-10`) says this backend is untested. To confirm: `schtasks /Query /V` after
  a Windows install.
- **Origin:** Pass 2 only (P3-4). **Severity:** P3; kept as given.
- **Smallest fix:** Escape the inner quotes, or point the task at a small launcher script. About 30
  minutes after the check.

### Info

- **S-31 — info — CI uses third-party actions by movable tag.** `.github/workflows/ci.yml:79,91,101`
  (and `actions/checkout@v7` throughout). Only the release job sets `permissions:` (`:18`). Read by
  me; the lines are as described. Origin: Pass 1 (I-1). Suggestion: pin by commit and set a
  read-only default.
- **S-32 — info — the context meter prints nothing for a model it does not know.**
  `runtime/context-meter.sh:39` documents this as intended. A new model family ends the warning
  with no sign. Read by me. Origin: Pass 1 (I-2).
- **S-33 — info — the people guard keys on pronouns.** `.githooks/pre-commit:35`. Re-run by me:
  "He is useless." is flagged; "Sam is useless." is not. The hook says it is a heuristic. Origin:
  Pass 2 (info-1).

## 3. Where each pass finding went

| Pass 1 | Merged | Pass 2 | Merged |
|---|---|---|---|
| P1-1 | S-1 | P1-1 | S-1 |
| P1-2 | S-2 | P1-2 | S-3 |
| P1-3 | S-4 | P1-3 | S-6 |
| P1-4 | S-5 | P1-4 | S-9 |
| P2-1 | S-7 | P2-1 | S-2 |
| P2-2 | S-8 | P2-2 | S-7 |
| P2-3 | S-9 | P2-3 | S-5 and S-16 |
| P2-4 | S-10 | P2-4 | S-8 |
| P2-5 | S-22 | P2-5 | S-10 |
| P2-6 | S-13 | P2-6 | S-12 |
| P2-7 | S-14 | P2-7 | S-11 |
| P2-8 | S-6 | P2-8 | S-13 |
| P2-9 | S-18 | P2-9 | S-14 |
| P2-10 | S-19 | P2-10 | S-15 |
| P2-11 | S-20 | P2-11 | S-17 |
| P2-12 | S-21 | P2-12 | S-16 |
| P2-13 | S-15 | P3-1 | S-23 |
| P3-1 | S-11 | P3-2 | S-24 |
| P3-2 | S-12 | P3-3 | S-25 |
| P3-3 | S-25 and S-26 | P3-4 | S-30 |
| P3-4 | S-27 | info-1 | S-33 |
| P3-5 | S-28 | | |
| P3-6 | S-29 | | |
| I-1 | S-31 | | |
| I-2 | S-32 | | |
| I-3 | dropped (not a repo defect, by Pass 1's own account) | | |

## 4. Patterns

At most three. Each is one cause behind several findings.

### Pattern A — a failure is swallowed, and then success is reported

A command's exit status is discarded (`2>/dev/null`, `|| true`, or simply not tested). The script
carries on and prints a success line or exits 0. A guard built this way fails open.

Explains: **S-1** (`rev-list` error discarded, push allowed), **S-3** (checkout failure discarded,
version recorded), **S-5** (commit status untested, "committed" printed), **S-16** (scheduling result
discarded, "daily at" and `done.` printed), **S-8** (hook exits 0 in silence, install says "wired").

One rule would cover them: a guard stops when it cannot check, and a success line is printed only
after the thing it claims has been verified.

### Pattern B — `update.sh` reasons from what is recorded, not from what is on disk

`update.sh` decides from the version file and from commits. It does not look at untracked files, and
it does not confirm that the version file is true.

Explains: **S-2** (an untracked file is invisible to the conflict test), **S-7** (the tree is called
"guaranteed clean" while untracked files sit in it), **S-4** (the version file names a tag the install
never matched), **S-3** (the version is written without confirming delivery), **S-23** (the text
`FETCH_HEAD` is recorded as a version).

### Pattern C — only the default shape of the environment is exercised

The code and its tests assume: the default folder, no space in the path, macOS tools, plain
line endings, default git settings, a registry row in its plain form. Outside that shape, parts go
quiet. CI does not exercise these shapes.

Explains: **S-6** (space in the path), **S-8** (non-default folder), **S-9**, **S-21**, **S-29**
(Linux), **S-20**, **S-30** (Windows), **S-10** (diffs without a `+++` line), **S-11** (non-default
diff settings), **S-12** (Windows line endings), **S-22** (no final newline), **S-24** (backticks,
letter case).

## 5. Held back: items traceable to neither pass

These came from my own checks. Neither pass reported them. They are for the owner to accept or drop.
They are not in the counts.

1. **After S-8, the hooks at a non-default install stop being silent and start giving wrong
   advice.** By reading: the nightly job run from a non-default install makes
   `~/permanence/runtime/logs` (`runtime/nightly-consolidate.sh:27`). Pass 1 noted that stray
   folder. I then ran `session-start.sh` with a scratch `HOME` holding only that folder. It printed
   "This workspace … is NOT registered in ~/permanence/_meta/REGISTRY.md" and the offer to register.
   So the session would be told to register into a folder that is not the real Permanence. The
   second half is Re-run. The first half is Read. S-8's fix removes it.
2. **A future release's own Markdown could block every owner's upgrade commit (INFERENCE).**
   `.githooks/pre-commit:75` exempts only the top-level `README.md` and `.githooks/`.
   `CHANGELOG.md`, `docs/` and `runtime/commands/*.md` are scanned. Pass 1 checked that today's
   shipped Markdown trips no pattern. Nothing keeps that true. If a changelog entry quoted a flagged
   phrase, the upgrade commit would be blocked for every owner, and S-5 would print success. A CI
   step that stages every shipped `.md` and runs the hook would guard it. About 20 minutes.
3. **A caution on the fix both passes propose for S-7.** `git add -u -- <paths>` in one call exits
   128 and stages nothing when one of the paths holds no tracked file. Re-run by me. The fix must
   call it once per path. This is already written into S-7's fix line.

## 6. Suggested order

Each line gives the reason. "Needs" states a dependency in words.

### Fix first

1. **S-1.** The only finding that publishes private text. Re-run. About 30 minutes.
2. **S-3 and S-5 together.** Same file, same cause (Pattern A): test the status of the checkout and
   of each commit. They stop `update.sh` reporting success after a failure. About 65 minutes.
3. **S-2 and S-7 together.** Same file, same cause (Pattern B): untracked files. S-2 is the data-loss
   item. S-7 removes today's main trigger for S-5. About 65 minutes.
4. **S-4.** It affects every install made between releases, including one made today. Needs
   question 5 answered first.
5. **S-10, S-11, S-12 together.** The two git guards, one pull request. All three are re-run and all
   three make a guard go quiet. About 70 minutes.
6. **S-14.** One line (`umask 077`) closes a plain-text copy of everything. About 15 minutes.

### Fix next

1. **S-6.** Confirm with one install under a spaced path first (about 15 minutes). The fix does not
   change existing installs, so it is safe to make even before the check.
2. **S-8.** Needs question 2 answered first: support another location, or stop offering it.
3. **S-13.** Small, re-run, and it changes a file the owner keeps elsewhere. About 20 minutes.
4. **S-16.** Makes the install's last lines true. Check first that CI's install job does not rely on
   exit 0 after a failure. About 40 minutes.
5. **S-15.** Needs one headless check of the grant first.
6. **S-19.** A ten-minute text change to one command.

### Can wait

- **S-9, S-21, S-29, S-20, S-30.** All Linux or Windows. Needs question 1 answered first. If the
  answer is "not supported yet", one sentence in QUICKSTART replaces five fixes.
- **S-18.** Needs the two Antigravity checks first.
- **S-22, S-25, S-27, S-28.** Each is 5 to 15 minutes. Fold each into the next change to its file.
- **S-23, S-24, S-26.** Low harm. No hurry.

### Could be dropped

- **S-17.** If no install still sits in the pre-rebrand folder, delete the script instead of fixing
  it. Needs question 3 answered.
- **S-29.** Nobody showed that it can happen.
- **S-32, S-33.** Both are documented limits. Recorded so the limit is known.
- **S-31.** A hardening suggestion, not a defect.

### Questions, all for the owner

1. **Are Linux and Windows supported now?** `QUICKSTART.md:31` says yes. Decides S-9, S-20, S-21,
   S-29, S-30: fix them, or change the sentence.
2. **Is an install outside the default folder supported?** `QUICKSTART.md:21-22` offers it. Decides
   the size of S-8.
3. **Does any install still sit in the pre-rebrand folder?** Decides S-17: fix or delete.
4. **Can someone with Antigravity run two checks?** Decides S-18.
5. **Should every machinery change on `main` carry a version bump?** Decides which fix S-4 gets.
