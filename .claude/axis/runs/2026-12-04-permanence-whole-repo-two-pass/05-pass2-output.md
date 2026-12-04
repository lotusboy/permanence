# Pass 2 (adversarial): whole-repo review of Permanence's machinery

Base commit `4a9cc80`. Axes: Genba, Chaos Engineering, Poka-yoke. Target: `runtime/`, `.githooks/`,
`.github/workflows/ci.yml`. All reproductions ran on copies in the scratch folder, with a scratch
`HOME` and `PERMA_DIR` and the refusing stubs first on `PATH`. `<scratch>` below stands for that folder.

## 1. Bottom line

The machinery is carefully built and its own test suite passes (240 tests, 3 skipped, macOS). The
defects are at the seams. The verdict is: fix the four P1 items before the next release.

Counts: 0 P0, 4 P1, 12 P2, 4 P3, 1 info. 21 findings.

The three most important:

1. **P1-1 (Andon).** The pre-push guard checks nothing on a forced push when the remote's tip is not
   in the local clone. Private words reach the public template. Reproduced.
2. **P1-2.** `update.sh` ignores a failed checkout, then records the new version. Every later run
   classes the undelivered files as "you customised" and never applies them, while printing a
   success line. Reproduced with a stale `.git/index.lock`.
3. **P1-3.** Every wired hook command is an unquoted path. A home folder with a space in its name
   breaks all hooks, and the install still prints `done.`. Reproduced at the shell level.

## 2. Andon

- **P1-1, security (confidentiality).** `.githooks/pre-push:62-67`. A forced push whose remote tip is
  unknown locally is not scanned at all. Detail and reproduction below.
- Not Andon, but data-loss class: **P2-1** (an upgrade overwrites an untracked file of the owner's).
  I rated it P2 because the trigger is narrow (same file name as a file a release adds). The
  adjudicator may rate it higher.

## 3. Findings

### P1-1 (P1, Andon) — pre-push guard is silent on a forced push when the remote tip is not local

- **Where:** `.githooks/pre-push:62-67`.
- **Snippet:** `for c in $(git rev-list "${range[@]}" 2>/dev/null); do`
- **What happens:** For an existing remote ref the range is `remote_sha..local_sha`. When
  `remote_sha` is not in the local object store, `git rev-list` fails. The error is discarded, the
  loop runs zero times, no hit is recorded, and the hook exits 0. Trigger: `git push --force` (or a
  `+refspec`) to the public template after the remote moved without a local fetch. Common causes: a
  pull request merged on the host, a "commit suggestion" or "update branch" made on the host, a push
  from another machine.
- **Evidence (reproduced):** bare repo `pub.git`; clone `dev` with the hook, a words file holding
  `acme`, and `.update-source` naming `pub.git`. A second clone pushes one commit. Then in `dev`:

  ```
  $ echo "Acme Corp contract terms" > secret.md; git add -A; git commit -qm "notes for Acme"
  $ git push --force origin main          # no "pre-push: STOPPED" line is printed
  public tip now: 1e6f516 notes for Acme; files: .githooks a.txt runtime secret.md
  $ git rev-list <remote_sha>..HEAD
  fatal: Invalid revision range daf0e1d...4ade01..HEAD
  ```

  Control: the same content on an ordinary push is stopped (`STOPPED` printed once).
- **Fix:** When `rev-list` fails for the range, fall back to
  `"$local_sha" --not "--remotes=$remote_name"`, and stop the push if that fails too (fail closed).

### P1-2 (P1) — `update.sh`: a failed checkout is ignored, the version is recorded, and the install is stuck on old machinery while reporting success

- **Where:** `runtime/update.sh:323` (checkout), `:382` (version write), `:228-230` (the "yours"
  bucket that then traps the files).
- **Snippet:** `git -C "$PERMA" checkout -q "$TARGET" -- "${APPLY_FILES[@]}" 2>/dev/null || true`
- **What happens:** If the checkout fails, nothing is delivered. The script continues. `CONFLICTS`
  is empty, so it writes the new tag into `_meta/VERSION`. On the next run the recorded version
  equals the target. For each undelivered file, "recorded version vs HEAD" differs and "recorded
  version vs target" does not. That is the definition of "you customised it, the template did not".
  The files are listed as yours and never applied again. Trigger used: a stale `.git/index.lock`
  (a git process that was killed, or an editor's git integration holding the lock at that moment).
- **Evidence (reproduced):** template tagged `v1.0.0` and `v1.0.1` (two runtime files changed);
  owner install made the QUICKSTART way.

  ```
  $ : > owner/.git/index.lock ; update.sh --apply
  ...
  done.
  Already up to date — no machinery changes.
  $ git status --short ; cat _meta/VERSION ; grep -c 'release-2 marker' runtime/perma-help.sh
   M _meta/VERSION
  v1.0.1
  0
  $ rm owner/.git/index.lock ; update.sh --apply
  installed: v1.0.1  →  latest: v1.0.1
  🛡  2 file(s) you customised that the template did not change ...
    runtime/list-streams.sh
    runtime/perma-help.sh
  ✅ Machinery updated to v1.0.1 and committed; your streams are untouched.
  $ grep -c 'release-2 marker' runtime/perma-help.sh runtime/list-streams.sh
  runtime/perma-help.sh:0
  runtime/list-streams.sh:0
  ```

  A third run (dry run) gives the same "you customised" list. The state does not heal by itself.
- **Fix:** Check the exit status of the checkout (and of `git rm` at `:327`). On failure, print the
  git error and exit before `install.sh` and before the version write. Poka-yoke: write
  `_meta/VERSION` only after `git diff --quiet "$TARGET" -- <applied files>` confirms delivery.

### P1-3 (P1) — every wired hook command is an unquoted path; a space in the home path breaks all hooks

- **Where:** `runtime/bindings/claude-code/wire:205`, `:218`, `:224`, `:227`. Same construction at
  `runtime/bindings/antigravity/wire:35`, `runtime/bindings/devin/wire:38-39`,
  `runtime/bindings/cursor/wire:32-33`. Other side of the seam: `runtime/install.sh:59`, where the
  scheduler command is quoted for exactly this reason.
- **Snippet:** `cmd = f"{perma}/runtime/session-start.sh"`
- **What happens:** The value written to `settings.json` is the bare path. A harness runs a hook's
  `command` through a shell. With a home folder whose name holds a space (an account named `Anna Smith`), the shell splits the
  path at the space. Session start, the forcing read, the context meter and the pre-compact hook
  all fail. `install.sh` prints `done.` because the merge itself succeeded.
- **Evidence (reproduced at the shell level):** the scratch install's `settings.json` holds
  `"command": "<scratch>/owner/runtime/session-start.sh"` (no quotes inside the value). Running a
  path of that form that holds a space:

  ```
  $ echo '{"cwd":"/x"}' | /bin/sh -c "<scratch>/sp2/Anna Smith/permanence/runtime/session-start.sh"
  /bin/sh: <scratch>/sp2/Anna: No such file or directory
  ```

  Not reproduced end to end: I did not run the installer under a home path with a space (see
  "Method and limits"). The claim that the harness uses a shell is in the assumption ledger.
- **Fix:** Write the command as a shell-quoted string (`shlex.quote(path)`), and match an existing
  entry against both the quoted and the bare form so a re-run does not add a duplicate.

### P1-4 (P1, INFERENCE) — on Linux the nightly consolidation can never run, yet `install.sh` schedules it and QUICKSTART says Linux works with no changes

- **Where:** `runtime/nightly-consolidate.sh:99` and `:109-115` (awake gate), `:168-171`
  (caffeinate); `runtime/schedule-task.sh:196-200` (cron backend); `QUICKSTART.md:31`.
- **Snippet:** `/usr/sbin/ioreg -c IOHIDSystem 2>/dev/null |`
- **What happens:** `ioreg` exists only on macOS. On Linux the idle probe returns nothing, so `IDLE`
  becomes 999999. The script polls once a minute for 180 minutes, then exits 1 with "the probe is
  broken". If the gate were passed, `command -v caffeinate` fails and the script exits 69. So the
  cron job runs every day, sleeps for three hours, and never writes a report. The failure alert goes
  through the events outbox, which is opt-in.
- **Evidence:** INFERENCE. No Linux machine was available, so no reproduction was possible. The
  reading is deterministic. `grep -n "nightly-consolidate\|ioreg" .github/workflows/ci.yml` finds
  only the shellcheck step, so CI does not exercise this script on any OS. To confirm: on a Linux
  box run `ls /usr/sbin/ioreg; command -v caffeinate`.
- **Fix:** Branch on `uname -s`. On non-Darwin, skip the gate and run `claude` without `caffeinate`
  (or use `systemd-inhibit` when present). Until then, say in QUICKSTART that the nightly pass is
  macOS-only and do not schedule it elsewhere.

### P2-1 (P2, data loss, narrow trigger) — an upgrade overwrites an untracked file of the owner's without backup

- **Where:** `runtime/update.sh:323`; the guard at `:47` does not see untracked files.
- **What happens:** `git checkout <tag> -- <path>` replaces whatever is on disk. If the owner has an
  uncommitted file at a path a release adds, the owner's content is gone. Nothing warns.
- **Evidence (reproduced):**

  ```
  $ echo "OWNER'S OWN UNTRACKED SCRIPT" > owner/runtime/newtool.sh     # untracked
  (template v1.0.2 adds runtime/newtool.sh)
  $ update.sh --apply ; cat owner/runtime/newtool.sh
  template newtool
  ```
- **Fix:** Before the checkout, for each `A` path that exists on disk and is not in HEAD, route it
  to `CONFLICTS`.

### P2-2 (P2) — an upgrade commits the owner's untracked files under the machinery paths

- **Where:** `runtime/update.sh:406` (`git add -A -- "${EXISTING_PATHS[@]}"`), `:37` (`design` and
  `docs` are in `PATHS`), comment at `:391-393`.
- **What happens:** The comment says the tree "was guaranteed clean when this script started". The
  guard only checks tracked files. Any untracked file under `runtime/`, `docs/`, `design/` or
  `templates/` is committed inside the upgrade commit. This includes the per-install settings
  (`runtime/.role` and the others), because the shipped `.gitignore` does not ignore them. The file
  header (`:13-14`) says the script never touches "design notes"; it does.
- **Evidence (reproduced):** with untracked `runtime/.role` and `design/my-draft.md`:

  ```
  $ git show --stat --format=%s HEAD
  perma-upgrade: machinery refreshed to v1.0.2 (...)
   design/my-draft.md      | 1 +
   runtime/.role           | 1 +
  ```
- **Fix:** Replace `add -A` with `git add -u -- <paths>` (tracked files only). Mode noise is on
  tracked files, so `-u` still covers the case the comment describes.

### P2-3 (P2) — `update.sh` reports "committed" when the commit failed, and cannot see an install that failed

- **Where:** `runtime/update.sh:416-417` and `:419-420` (commit status unchecked), `:371`
  (`install.sh` status unused); `runtime/install.sh:165-169` (always exits 0).
- **What happens:** The upgrade commit runs the pre-commit people-guard. If the guard stops it, the
  script still prints the success line. Everything stays staged. The next run refuses with "staged
  changes". Separately, `install.sh` ends with `echo`, so "done, WITH FAILURES" is invisible to its
  caller.
- **Evidence (reproduced):** an untracked `docs/meeting-notes.md` holding a flagged phrase is swept
  in by P2-2:

  ```
  $ update.sh --apply | grep '✅'
  ✅ Machinery updated to v1.0.1 and committed; ...
  $ git log --oneline | head -1
  b961d0e My Permanence                      # no upgrade commit exists
  $ update.sh --apply | tail -1
  Your Permanence has staged changes — commit or unstage them first, ...
  ```
- **Fix:** `git commit ... || { echo "commit failed"; exit 1; }`. Make `install.sh` end with
  `exit "$INSTALL_FAILED"` and have `update.sh` report it.

### P2-4 (P2) — a non-default location (`PERMA_DIR`) installs hooks that do nothing

- **Where:** `runtime/bindings/claude-code/wire:205-227` (the command carries no `PERMA_DIR`);
  `runtime/session-start.sh:7-9`; `QUICKSTART.md:21-22` (documents the override).
- **What happens:** The hook command is the absolute path of the script. At run time the script
  computes `PERMA` from `PERMA_DIR`, which the harness does not set, so it looks at `~/permanence`.
  That folder does not exist, and the script exits 0 with no output. The install looks complete and
  is inert. The scheduled job has the same gap (`runtime/install.sh:59`,
  `runtime/nightly-consolidate.sh:26-27`); there `mkdir -p "$LOG_DIR"` would create `~/permanence`
  (INFERENCE, not run).
- **Evidence (reproduced for the hook):** the wired command from the scratch install, run as a
  harness would run it and then with the variable set:

  ```
  no PERMA_DIR in env   | exit 0 | stdout bytes: 0
  PERMA_DIR set         | exit 0 | stdout bytes: 511 | [perma] This workspace (...
  ```
- **Fix:** Have each script derive `PERMA` from its own location
  (`$(cd "$(dirname "$0")/.." && pwd)`) when `PERMA_DIR` is unset.

### P2-5 (P2) — pre-push guard does not read the names of binary, empty or renamed files

- **Where:** `.githooks/pre-push:71`; header claim at `:19-20` ("the names of the files it touches").
- **What happens:** Names are taken from `+++ ` lines only. A binary file, an empty file and a pure
  rename produce no `+++ ` line in `git show`.
- **Evidence (reproduced):** words file `acme`; three pushes, none stopped:

  ```
  acme-logo.png (binary)  -> pushed      acme-empty.md (empty) -> pushed
  git mv a.txt acme-plan.txt -> pushed
  $ git --git-dir=pub.git ls-tree --name-only main
  acme-empty.md  acme-logo.png  acme-plan.txt ...
  ```
- **Fix:** Add `git show --format= --name-only --no-renames "$c"` to the text that is scanned.

### P2-6 (P2) — a words file with Windows line endings switches the pre-push guard off

- **Where:** `.githooks/pre-push:44`.
- **What happens:** Each pattern keeps its trailing carriage return, so no line ever matches.
- **Evidence (reproduced):** `printf 'acme\r\n' > words.txt`; a commit adding "Acme again" was
  pushed with no `STOPPED` line.
- **Fix:** `tr -d '\r'` when building `$tmp/patterns`.

### P2-7 (P2) — the pre-commit people-guard checks nothing under common git settings, and a line starting `++ ` hides the rest of a file

- **Where:** `.githooks/pre-commit:70-78`.
- **What happens:** The awk reader expects `+++ b/<path>`. With `diff.mnemonicPrefix`,
  `diff.noprefix`, `diff.dstPrefix` or `diff.external` set, no line has that form. Every added line
  is then dropped by the `file == ""` test and the hook exits 0. Also, an added line whose text
  starts with `++ ` appears in the diff as `+++ ...`, is taken for a file header, and clears `file`
  for the rest of that file.
- **Evidence (reproduced):** staged `He is useless.` in a stream's `PEOPLE.md`:

  ```
  default config: exit=1          diff.mnemonicPrefix=true: exit=0
  diff.noprefix=true: exit=0      diff.external=/usr/bin/true: exit=0
  diff.dstPrefix=y/: exit=0
  new file "++ agreed" + "He is useless.": exit=0   (control without the first line: exit=1)
  ```
- **Fix:** Call `git -c diff.noprefix=false -c diff.mnemonicPrefix=false diff --cached --no-ext-diff
  --src-prefix=a/ --dst-prefix=b/ ...`, and accept a `+++ ` header only directly after a `--- ` line.

### P2-8 (P2) — the block merge replaces a symlinked standing-instruction file with a plain file and widens its mode

- **Where:** `runtime/lib/block-merge.sh:48` and `:71` (`mv "$dst.tmp" "$dst"`).
- **What happens:** An owner who keeps `CLAUDE.md` (or `AGENTS.md`, `GEMINI.md`) as a link into a
  dotfiles repo loses the link on the first install. The dotfiles copy stops receiving changes. The
  new file takes the default mode.
- **Evidence (reproduced):** `home/.claude/CLAUDE.md -> ../../dotfiles/CLAUDE.md`, mode 600. After
  `_perma_block_merge`: `CLAUDE.md` is a regular file, mode `-rw-r--r--`; the dotfiles copy has 0
  `perma:begin` lines.
- **Fix:** Write through the file: `cat "$dst.tmp" > "$dst" && rm "$dst.tmp"`. (The `settings.json`
  merge already writes through, `wire:281`.)

### P2-9 (P2) — `make-backup.sh` leaves a plain copy of the whole Permanence readable by other accounts in `/tmp`

- **Where:** `runtime/make-backup.sh:36` and `:54`.
- **What happens:** `mktemp` makes the file 0600. `git bundle create` writes a lock file and renames
  it over the target, so the bundle ends at the umask default, 0644. It holds every stream in plain
  form until the script ends. If the run is killed, the trap does not fire and the file stays.
- **Evidence (reproduced for the mode):** `mktemp` file `-rw-------`; after
  `git bundle create <file> --all` it is `-rw-r--r--` (umask 022). `make-backup.sh` itself was not
  run (it needs `age` and a key).
- **Fix:** `umask 077` at the top of the script, and make the temp files inside `mktemp -d`.

### P2-10 (P2, part INFERENCE) — the nightly run's tool grant lets `git log` write any file

- **Where:** `runtime/nightly-consolidate.sh:178`; claim at `SPEC.md:27` ("a real permission
  boundary") and `nightly-consolidate.sh:141-144`.
- **What happens:** `Bash(git log:*)` and the three `git -C ... log:*` grants are prefix rules.
  `git log` takes `--output=<file>` and a free-text `--format`. A run that follows an instruction
  planted in a stream file (pasted mail, a quoted message) could write chosen text to any path the
  account can write. `Read`, `Glob` and `Grep` are also granted without a path.
- **Evidence:** the git half is reproduced:

  ```
  $ git log -1 --format='tformat:arbitrary text chosen by the caller' --output=<scratch>/r12-written.txt
  $ cat <scratch>/r12-written.txt
  arbitrary text chosen by the caller
  ```

  INFERENCE: that the harness's prefix rule accepts this command. I did not run `claude`. To confirm:
  run `claude -p` once with only that grant and ask for the command.
- **Fix:** Drop the bare `git log` grants in favour of a small wrapper script that accepts only a
  stream path and a count, or correct the SPEC sentence.

### P2-11 (P2) — `migrate-from-brain.sh` stops after the move, and its "re-run" advice cannot work

- **Where:** `runtime/migrate-from-brain.sh:53` (move), `:72-75` (check and exit), `:28-30`.
- **What happens:** The uncommitted-changes check runs after the old jobs are unloaded and after
  `mv "$OLD" "$NEW"`. When it fails, it says "commit or stash first, then re-run". The re-run finds
  no old folder and exits 0 with "nothing to migrate". The install is left half way: folder moved,
  old machinery, hooks and `CLAUDE.md` block still naming the old folder, scheduled jobs gone.
- **Evidence (reproduced):**

  ```
  moved <scratch>/mg/home/brain -> <scratch>/mg/home/permanence
  ERROR: ... has uncommitted changes under runtime/, ... commit or stash first, then re-run.
  --- re-run:
  No <scratch>/mg/home/brain found — nothing to migrate.
  ```
- **Fix:** Run the check against `$OLD` before line 46, so nothing has changed when it fails.

### P2-12 (P2) — `install.sh` prints `done.` and "nightly consolidate: daily at 05:30" when no job was scheduled

- **Where:** `runtime/install.sh:59`, `:149`, `:165-166`; `runtime/schedule-task.sh:155-156`,
  `:191-194`.
- **What happens:** `schedule_task` returns 0 on every path: skipped by the HOME guard, refused by
  the ownership guard, or `launchctl bootstrap` failed. `install.sh` never sets `INSTALL_FAILED`
  for scheduling and always prints the "daily at" line.
- **Evidence:** observed in the scratch upgrade run: the line "perma-consolidate: scheduling skipped
  — HOME ... is not this account's home folder" is followed by "nightly consolidate: daily at 05:30"
  and `done.`. The bootstrap-failure path is read, not run. INFERENCE: `bootout` directly followed
  by `bootstrap` (`:191-192`) can fail while launchd is still removing the old job; to confirm, run
  the pair in a loop on a test label.
- **Fix:** Return non-zero from `schedule_task` on WARN paths; print the "daily at" line only on
  success; count a failed schedule in `INSTALL_FAILED`.

### P3-1 (P3) — a source with no tags, or without the recorded tag, can never upgrade

- **Where:** `runtime/update.sh:214`, `:245-247`; also `:382` writes the literal text `FETCH_HEAD`
  when there is no tag.
- **Evidence (reproduced):** untagged template, two runs: "recorded version v1.0.0 isn't a known ref
  here — treating all 2 changed file(s) as needing review"; nothing applied either time.
- **Fix:** When the recorded version is unknown and HEAD's blob for a path equals some earlier
  commit of the source, treat it as unmodified; and write the commit id, not `FETCH_HEAD`.

### P3-2 (P3) — registry rows that fail without a signal

- **Where:** `runtime/resolve-stream.sh:26`, `:31-33`; `runtime/session-start.sh:120-122`;
  `runtime/session-load.sh:44`.
- **Evidence (reproduced):** a path cell in backticks resolves to nothing; a stream cell in
  backticks resolves to the name with its backticks; a row whose case differs from the working
  folder resolves to nothing (macOS file systems ignore case); a row naming a stream with no folder
  makes both hooks tell the session to read files that do not exist.
- **Fix:** Strip backticks from both cells; have `session-start.sh` say so when `$STREAM_DIR` is not
  a folder; let `list-streams.sh --check` report rows it cannot parse.

### P3-3 (P3) — a cleared events outbox stops delivery until it grows past the old cursor

- **Where:** `runtime/events-listen.sh:38`.
- **Evidence (reproduced):** cursor file holds 9, outbox removed, one new event emitted:
  "outbox lines: 1; delivered lines: 0; cursor now: 9".
- **Fix:** If `total` is less than `seen`, set `seen=0`.

### P3-4 (P3, INFERENCE) — the Windows task command nests unescaped double quotes

- **Where:** `runtime/schedule-task.sh:209`, with the command built at `runtime/install.sh:59`.
- **What happens:** `tr_cmd` is `"<bash>" -lc "<command>"`, and `<command>` itself holds
  `"$PERMA"` in double quotes. The inner quotes end the outer argument. Not run (no Windows machine;
  the file's own header says the backend is untested). To confirm: `schtasks /Query /V` after a
  Windows install and compare "Task To Run" with the intended line.
- **Fix:** Escape the inner quotes for `/TR`, or point the task at a small launcher script.

### info-1 — the people-guard keys on pronouns

`.githooks/pre-commit:35`: "He is useless." is flagged; "Sam is useless." is not (observed). The
hook says it is a heuristic. Noted so the limit is on record.

## 4. Seams checked and found sound

- Scheduler HOME guard: a scratch `HOME` skipped scheduling and called no scheduler (observed).
- `settings.json` merge: second run prints "hook + permission already present"; no duplicate entries.
- `update.sh` staged-changes guard: refuses when anything is staged (observed).
- `update.sh` with an unknown recorded version: applies nothing blind (observed; see P3-1 for the cost).
- Pre-push control: an added line holding a listed word stops an ordinary push (observed).
- `resolve-stream.sh`: a path with a space and a non-ASCII character, and a CRLF row, both resolve.
- `perma-find.sh`: 9 probes in a scratch fixture. Found: a name split across a line break, in bold,
  with a non-breaking space, with two spaces, in UTF-16, inside a stored zip, in a file whose name
  has a space and an accent. A `.gz` was named as "compressed content not seen". Only "Smith, Alice"
  was missed, which is an alias the caller must supply.
- `stale-loops.sh`, `perma-dp-check.sh`, `perma-help.sh` with no registry and no VERSION: exit 0,
  no error text.
- Antigravity, Cursor and Devin hook scripts pass `PERMA_DIR` to the core scripts they call (read).
- Block merge: one matched marker pair refreshed in place with a backup (observed in the scratch run).

## 5. Assumption ledger

| Assumption | Status | Evidence, or how to check |
|---|---|---|
| The test suite passes on this machine | Verified | `Ran 240 tests ... OK (skipped=3)` in a scratch copy |
| `update.sh:391` "working tree was guaranteed clean" | Verified false | P2-2: untracked files are not covered |
| `update.sh:13-14` "never touches ... design notes" | Verified false | `design` is in `PATHS` (`:37`); P2-2 |
| Pre-push header: reads "the names of the files" | Verified false | P2-5 |
| SPEC inv. 5: nightly grant is "a real permission boundary" | Unknown | git half shown (P2-10); run `claude -p` with the grant |
| QUICKSTART: "Works on macOS and Linux with no changes" | Unknown; false for the nightly pass by reading | Run `nightly-consolidate.sh` on Linux |
| A harness runs a hook `command` through a shell | Unknown | Wire a hook whose path has a space; see if it fires |
| The harness passes a physical, true-case working folder | Unknown | Start a session through a symlink and print the hook input |
| `tag --merged ... --sort=-v:refname \| head -1` picks the newest release | Unknown | Add a `v1.18.0-rc1` tag upstream and dry-run |
| The self-update re-exec settles in one hop | Unknown | Not run by me; CI's upgrade-path job claims it |
| Events: "each message is delivered exactly once" | Unknown | `total` is read before the file is parsed; append between the two |
| `bootout` then `bootstrap` is reliable | Unknown | Loop the pair on a test label |
| `make-backup.sh` round-trip check works | Unknown | Needs `age`; not run |

## 6. Not covered

- `runtime/context-meter.sh` (skimmed only), the internals of `stale-loops.sh`, `perma-dp-check.sh`
  and `perma-help.sh` (smoke-run only), `perma-find.sh --history` and `--people`.
- The skill-translation halves of the Antigravity, Cursor and Devin `wire` scripts.
- The prompt text in `runtime/commands/*.md` and `runtime/roles/pm.md`.
- `.github/workflows/ci.yml` beyond its job list and what it does not exercise.
- Anything on Linux or Windows by execution. Windows path forms in the registry.
- An old install upgrading across several real releases; the self-update re-exec path.
- Two sessions racing on `WIP.md` or `.perma-lock`; a detached HEAD during an upgrade.

## Method and limits

- I ran scratch copies of `update.sh --apply`, which runs `install.sh`, under safety rule 2 (scratch
  `HOME` and `PERMA_DIR`, refusing stubs first on `PATH`). No real scheduler was called: the HOME
  guard skipped scheduling each time. Later, one direct run of `install.sh` in a scratch folder was
  refused by the permission system. After that I did not run the installer again. P1-3 and P2-4
  therefore rest on the artefact of the earlier scratch run plus shell-level runs.
- `session-load.sh` writes its once-per-session marker in `/tmp`. One probe created such a marker
  (`/tmp/.perma-loaded-p2probe*`); I removed it.
- Two of my own probes were wrong on the first try and were corrected before use (a control phrase
  the guard does not cover, and a diff that did not contain the line under test).
