# Pass 1 (analytical): whole-repo review of Permanence's machinery

Base commit `4a9cc80` (`v1.17.3-7`). Reviewed 2026-12-04. Fresh context; no earlier review was read.
All reproductions ran on copies under the scratch folder (written `<scratch>` below), with a scratch
`HOME`, a scratch `PERMA_DIR`, and the refusing scheduler stubs first on `PATH`. macOS only.

## 1. Bottom line

Verdict: **the single scripts are careful; the seams between them are where an owner gets hurt.**
Most findings are one part trusting something another part does not guarantee.

Counts: **4 P1, 13 P2, 6 P3, 3 info.** No P0.

The three most important findings:

1. **P1-1 (security).** The pre-push privacy guard scans nothing, and lets the push through, when
   the remote branch was moved by someone else and the owner force-pushes. Reproduced: a private
   word reached the "public" repo.
2. **P1-2 (data loss).** `update.sh --apply` silently overwrites an owner's uncommitted file when a
   release adds a file at the same path. Reproduced. No backup, no warning, not in the dry run.
3. **P1-3 (wrong behaviour on the default install path).** An install made today by following
   QUICKSTART step 1 is told on day one that it "customised" two files it never touched. At the
   next release those become false conflicts and the recorded version stops advancing. Reproduced.

## 2. Andon

- **ANDON-A = P1-1.** Security hole: `.githooks/pre-push` fails open on a force push whose remote
  tip is not in the local repository. Private words are published.
- **ANDON-B = P1-2.** Data loss: `runtime/update.sh:323` overwrites an untracked owner file. The
  trigger is narrow (a name collision with a newly shipped file). When it fires, the content is
  unrecoverable.

The review continued after both.

## 3. Findings

### P1

#### P1-1 — P1 — pre-push guard scans nothing when the remote tip is unknown locally (fail-open)

- **Where:** `.githooks/pre-push:62-67`.
  Snippet: `for c in $(git rev-list "${range[@]}" 2>/dev/null); do`
- **What happens:** For an existing remote ref the range is `remote_sha..local_sha`. If
  `remote_sha` is not an object in the local repository, `git rev-list` fails. Its error is sent to
  `/dev/null`. The loop body never runs. No commit is scanned. The hook exits 0.
  Trigger: the remote branch was moved by something other than this clone (the host's "Update
  branch" button on a pull request, or a push from another machine), and the owner then pushes
  with `--force` or `--force-with-lease` without fetching. Rebasing a PR branch and force-pushing
  is an ordinary workflow.
- **Evidence (reproduced):**
  ```
  # dev clone: .update-source = the bare "public" repo; words list holds "acme"
  $ git push origin feature            # control, ordinary push
  pre-push: STOPPED. ... 1 line(s) it would add match your private-words list
    af50822  4:+client is Acme Ltd
  # a second clone pushes one commit to public "feature"; dev does not fetch
  $ git push --force origin feature
   + 5c0c6da...af50822 feature -> feature (forced update)
  $ git --git-dir=public.git show feature:notes.md
  hello / more / client is Acme Ltd
  ```
- **Fix:** Check `git cat-file -e "$remote_sha^{commit}"` first. If it fails, use the new-ref range
  (`"$local_sha" --not "--remotes=$remote_name"`). If `git rev-list` itself exits non-zero, stop the
  push with a message. A guard must fail closed.

#### P1-2 — P1 — `update.sh --apply` overwrites an owner's untracked file when a release adds that path

- **Where:** `runtime/update.sh:323` (the checkout); the conflict test at `runtime/update.sh:227-234`
  compares commits only, so it cannot see a file that was never committed.
  Snippet: `git -C "$PERMA" checkout -q "$TARGET" -- "${APPLY_FILES[@]}" 2>/dev/null || true`
- **What happens:** The owner has an uncommitted new file under a machinery path (`runtime/`,
  `docs/`, `design/`, `templates/`). A release adds a file with the same path. `HEAD` and the
  recorded version both lack the path, so `content_differs "$CURRENT" HEAD` says "not customised".
  `git checkout <tree> -- <path>` then replaces the working-tree file. The guard at
  `runtime/update.sh:47` only looks at tracked files (`git diff`), so it does not stop the run.
  The dry run lists the path as a plain `A` and says nothing about the local file.
  SPEC.md §3 says a file the owner added is "kept exactly as they are".
  Likelihood is low (it needs a name collision). The loss is permanent, because the file was never
  in git.
- **Evidence (reproduced):**
  ```
  # install at v1.17.3; template release v1.18.0 adds runtime/newtool.sh
  $ printf 'MY OWN TOOL - not committed yet\n' > runtime/newtool.sh
  $ bash runtime/update.sh            # dry run:  "A  runtime/newtool.sh", no warning
  $ bash runtime/update.sh --apply
  ✅ Machinery updated to v1.18.0 and committed; your streams are untouched.
  $ cat runtime/newtool.sh
  #!/bin/bash
  echo template newtool
  ```
- **Fix:** Before the checkout, for each `A` path that exists in the working tree and is not in
  `HEAD`, compare it with the release's blob; if it differs, route it to `CONFLICTS`.

#### P1-3 — P1 — an install cloned from `main` between releases gets false "customised" files, then false conflicts

- **Where (seam):** `QUICKSTART.md:10` (`git clone https://github.com/lotusboy/permanence.git ~/permanence`,
  which takes `main`) → `_meta/VERSION` (names the last tag) → `runtime/update.sh:228`.
  Snippet: `if content_differs "$CURRENT" HEAD "$path"; then`
- **What happens:** `update.sh` assumes the owner's files equalled the template **at the tag in
  `_meta/VERSION`** on install day. `main` is routinely ahead of that tag (today: 7 commits, two
  machinery files). QUICKSTART then discards `.git`, so the real starting commit is lost. Every file
  that differs between the tag and the cloned `main` reads as "you changed it". At the next release
  that touches such a file, it becomes a conflict. `runtime/update.sh:381` then refuses to advance
  the version until the owner resolves a conflict they did not create.
- **Evidence (reproduced, owner changed nothing):**
  ```
  # fresh install exactly as QUICKSTART step 1, from 4a9cc80
  $ bash runtime/update.sh
  installed: v1.17.3  →  latest: v1.17.3
  🛡  2 file(s) you customised that the template did not change ...
    runtime/commands/perma-consolidate.md
    runtime/roles/pm.md
  # template then releases v1.18.0, which edits runtime/roles/pm.md
  $ bash runtime/update.sh
  ⚠️  1 file(s) need review before being applied (customized locally, ...):
    runtime/roles/pm.md
  ```
- **Fix:** Smallest: QUICKSTART clones the latest release tag (`git clone --branch <tag>`), and CI
  fails a merge to `main` that changes a machinery path without bumping `_meta/VERSION`. Sturdier:
  record the exact template commit in `_meta/VERSION` at install time and compare against that.

#### P1-4 — P1 — `update.sh` prints "✅ … committed" when the commit failed

- **Where (seam):** `runtime/update.sh:416-417` (and `:125-127`, `:352`, `:419-420`) → the
  `pre-commit` hook that `runtime/install.sh:31` arms in the same repository.
  Snippet: `git -C "$PERMA" commit -q -m "perma-upgrade: machinery refreshed to ${LATEST_TAG:-$TARGET} ($SRC)"`
- **What happens:** No `git commit` exit status is checked. The success line is printed whatever
  happens. The commit can fail because the people-rule guard blocks it, or because no git identity
  is set. The guard can block it because `runtime/update.sh:406` stages the owner's own untracked
  notes (see P2-1). After the failure: `HEAD` is unchanged, `_meta/VERSION` on disk already names
  the new version, everything is left staged, and the script exits 0. The next run refuses with
  "staged changes". The owner was told to "start a fresh session".
- **Evidence (reproduced):**
  ```
  $ printf '# draft\nQuote from the meeting, to reframe later: "she is just lazy".\n' > design/my-private-note.md
  $ bash runtime/update.sh --apply ; echo rc=$?
  ⚠️  Permanence people-rule guard — staged phrasing to review: ...
  ✅ Machinery updated to v1.18.0 and committed; your streams are untouched. ...
  rc=0
  $ git log --oneline -1          →  ec45450 My Permanence      (no upgrade commit)
  $ cat _meta/VERSION             →  v1.18.0
  $ git status --short            →  M README.md / M _meta/VERSION / A design/my-private-note.md / A runtime/newtool.sh
  $ bash runtime/update.sh --apply
  Your Permanence has staged changes — commit or unstage them first ...
  ```
- **Fix:** Test each `git commit`; on failure print what failed and that the changes are staged,
  and exit non-zero. Do not print the ✅ line.

### P2

#### P2-1 — P2 — the upgrade commit sweeps in the owner's untracked files, including design notes

- **Where:** `runtime/update.sh:401-407` (`git add -A -- "${EXISTING_PATHS[@]}"`), `runtime/update.sh:37`
  (`PATHS` includes `design`); the header at `runtime/update.sh:13-16` says it "never touches your
  streams, _meta/REGISTRY, design notes".
- **What happens:** Any untracked file under `runtime/`, `docs/`, `design/` or `templates/` is
  committed under the message "machinery refreshed". The per-install settings (`runtime/.role`,
  `.consolidate-time`, `.context-warn`, `.compact-instructions`) are untracked on a normal install,
  because the template neither ships nor ignores them. A half-written note in `design/` goes in
  too. This is also what feeds P1-4.
- **Evidence (reproduced):** the upgrade commit in the P1-2 run:
  ```
  README.md | _meta/VERSION | design/my-private-note.md | runtime/.role | runtime/newtool.sh
  ```
- **Fix:** Stage only tracked paths there (`git add -u -- …`) plus the files this run applied.

#### P2-2 — P2 — an install at a custom `PERMA_DIR` is wired to hooks and a nightly job that do nothing

- **Where (seam):** the wires write a bare script path — `runtime/bindings/claude-code/wire:205,218,224,227`,
  `runtime/bindings/cursor/wire:32-33`, `runtime/bindings/devin/wire:38-39`,
  `runtime/bindings/antigravity/wire:35-36`; `runtime/install.sh:59` schedules a bare path too.
  Every target script then recomputes `PERMA="${PERMA_DIR:-$HOME/permanence}"`
  (`runtime/session-start.sh:7`, `runtime/session-load.sh:9`, `runtime/nightly-consolidate.sh:26`,
  `.githooks/post-commit:4`).
- **What happens:** `PERMA_DIR` is not in a harness's or a scheduler's environment. The hook finds
  no `~/permanence` and exits 0 in silence. The nightly job runs the custom copy's script against
  `$HOME/permanence`, and its `mkdir -p "$LOG_DIR"` (`:27`) creates a stray `~/permanence/runtime/logs`.
  `install.sh` reports every binding "wired" and "done." `QUICKSTART.md:21-22` offers `PERMA_DIR`.
- **Evidence (reproduced for the hook; the nightly part is by reading, it was not run):**
  ```
  $ printf '{"cwd":"<proj>"}' | env -u PERMA_DIR HOME=<scratch>/custom/home bash <scratch>/custom/perm/runtime/session-start.sh
  rc=0 output=[]
  $ ... PERMA_DIR=<scratch>/custom/perm ...
  [perma] Registered stream for this workspace: home/proj (...)
  ```
- **Fix:** In each entry script, when `PERMA_DIR` is unset, derive `PERMA` from the script's own
  location (`$(cd "$(dirname "$0")/.." && pwd)`), as `migrate-from-brain.sh:24` already does.

#### P2-3 — P2 — on Linux the nightly consolidate can never run, while install reports it scheduled (INFERENCE)

- **Where (seam):** `runtime/schedule-task.sh:196-200` (cron backend) → `runtime/nightly-consolidate.sh:99`
  (`/usr/sbin/ioreg`), `:109-115`, `:168-172` (`caffeinate`); claim at `QUICKSTART.md:31`
  ("Works on macOS and Linux with no changes").
- **What happens:** With no `ioreg`, idle time reads as 999999. The awake gate sleeps in a loop for
  180 minutes, logs an ERROR and exits 1, every day. If that were passed, the `caffeinate` check
  exits 69. The same holds under Git Bash on Windows.
- **Evidence:** INFERENCE from the code path; no Linux machine here. Confirm on Linux: run the
  script and read `runtime/logs/nightly-consolidate.log` after three hours.
- **Fix:** Apply the awake gate and `caffeinate` only when `uname -s` is `Darwin`; otherwise start
  directly. Or state in QUICKSTART that the nightly run is macOS-only and do not schedule it elsewhere.

#### P2-4 — P2 — pre-push guard does not see file names in renames or empty files, nor tag messages

- **Where:** `.githooks/pre-push:71` (`grep -E '^(\+|\+\+\+ )'`); its header at `:19-20` says it
  reads "the names of the files it touches".
- **What happens:** A pure rename prints `rename to …`, not a `+++` line. A new empty file prints
  no `+++` line. An annotated tag's own message is never read.
- **Evidence (reproduced, words list = `acme`):** all three pushes went through:
  ```
  $ git mv plan.md acme-rollout-plan.md && git commit -m rename && git push origin ren      → pushed
  $ : > acme-empty.md && git add -A && git commit -m empty && git push origin ren2          → pushed
  $ git tag -a v9 -m "release for Acme" && git push origin v9                               → pushed
  ```
- **Fix:** Add `git diff-tree -r --no-renames --name-only --root "$c"` to the scanned text, and
  `git cat-file -p` of a pushed tag object.

#### P2-5 — P2 — `install.sh` corrupts the last `.gitignore` rule when the file has no final newline

- **Where:** `runtime/install.sh:35-37`; `runtime/update.sh:372-373` then commits the result.
- **What happens:** `printf '%s\n' "$ig" >> .gitignore` joins onto an unterminated last line. The
  owner's last ignore rule stops working. A file it protected becomes visible to the next
  `git add -A`.
- **Evidence (reproduced, the three lines run as written):**
  ```
  before:  .consolidation/⏎_personal/secrets.env        (no final newline)
  after:   .consolidation/⏎_personal/secrets.env__pycache__/⏎*.pyc⏎.pytest_cache/⏎
  ```
- **Fix:** Before appending, add a newline when `tail -c1 .gitignore` is not one.

#### P2-6 — P2 — the block merge replaces a symlinked `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` with a regular file

- **Where:** `runtime/lib/block-merge.sh:48` and `:71` (`mv "$dst.tmp" "$dst"`); callers
  `runtime/bindings/claude-code/wire:185`, `runtime/install.sh:85-88`, the devin and antigravity wires.
- **What happens:** An owner who keeps the file as a link into a dotfiles repository loses the
  link. The dotfiles copy stops receiving edits, and nothing says so. The new file also takes the
  umask's mode, not the original's.
- **Evidence (reproduced):** after `_perma_block_merge` on a link, `ls -l` shows a regular
  `CLAUDE.md`; the dotfiles target still holds the old text.
- **Fix:** Write through the link: `cat "$dst.tmp" > "$dst" && rm "$dst.tmp"`.

#### P2-7 — P2 — `make-backup.sh` leaves the whole Permanence, unencrypted and world-readable, in `/tmp` while it runs

- **Where:** `runtime/make-backup.sh:36` (`mktemp /tmp/permanence.bundle.XXXXXX`) and `:54`
  (`git bundle create`).
- **What happens:** `mktemp` makes the file `0600`. `git bundle create` replaces it through a lock
  file, so it takes the umask's mode. With the usual umask it is `0644` in a shared folder. It
  stays until the `EXIT` trap; a kill or power loss leaves it there. SPEC.md invariant 7 (custody)
  and `/perma-dp-check`'s "only you can open" result do not cover this copy.
- **Evidence (reproduced):**
  ```
  after mktemp:             -rw-------
  after git bundle create:  -rw-r--r--      (umask 022)
  ```
- **Fix:** `umask 077` at the top of the script, and make the temporaries inside a `mktemp -d` folder.

#### P2-8 — P2 — hook commands are written unquoted, so a path with a space breaks every hook

- **Where:** the same wire lines as P2-2. `runtime/install.sh:43-48` already handles this case for
  the scheduler and calls it "a real macOS possibility"; the wires do not.
- **What happens:** A harness runs a hook's `command` string through a shell. The path splits at
  the space. Common on Windows profiles.
- **Evidence:** shell side reproduced (`sh -c "<w>/k/Anna Smith/permanence/runtime/session-start.sh"`
  → `sh: <w>/k/Anna: No such file or directory`). That each harness uses a shell is INFERENCE;
  confirm with one install under a spaced path.
- **Fix:** Write the command shell-quoted (`shlex.quote`), and match the quoted and bare forms when
  testing "already present".

#### P2-9 — P2 — the Antigravity binding wires an always-allow hook on every tool call, which now has no job (INFERENCE)

- **Where:** `runtime/bindings/antigravity/wire:56-58` (matcher `*`),
  `runtime/bindings/antigravity/pre-tool-use-hook.sh:7` (`echo '{"decision": "allow"}'`).
- **What happens:** The hook's own comment says a missing or malformed response "fails closed and
  blocks the tool call". So if `~/permanence` is moved or deleted, every Antigravity tool call in
  every project is blocked by a hook that does nothing useful since the team hooks left in v1.12.0.
  Second risk: `allow` on `*` may answer the tool's own approval prompts. That is not known here.
- **Evidence:** INFERENCE; Antigravity was not run. Confirm: rename the script and make one tool
  call; then check whether a normally-prompted tool still prompts with the hook present.
- **Fix:** Stop wiring it, and have the wire remove the `perma-pre-tool-use` key as it already
  removes `perma-agent-roles` (`:66`).

#### P2-10 — P2 — `/perma-unregister` stages the whole Permanence, so its "revert to undo" also undoes unrelated notes

- **Where:** `runtime/commands/perma-unregister.md:46` (`git -C ~/permanence add -A`), against
  `runtime/commands/perma-shutdown.md:24` ("`git add` only this stream's files").
- **What happens:** Uncommitted edits in every other stream are committed under "unregister
  <stream>". Step 7 tells the owner that reverting that commit restores the stream. The revert
  would also remove those other edits from the working tree. The command also asks "Delete
  `<stream>` and its history?", but history is kept; an owner could read that as erasure.
- **Evidence:** INFERENCE that a model follows the step as written; `git add -A` semantics are not
  in doubt.
- **Fix:** `git add -A -- <stream>/ _meta/REGISTRY.md`. Reword the prompt: history stays in git.

#### P2-11 — P2 — a Windows-style working folder never resolves to a stream (INFERENCE for the harness side)

- **Where:** `runtime/resolve-stream.sh:26` (`case "$ws" in (/*) ;; (*) continue;; esac`), reached
  from `runtime/session-start.sh:44`. `QUICKSTART.md:31-33` says Windows works under Git Bash.
- **What happens:** A registry row must start with `/`. A hook's `cwd` on native Windows is
  `C:\…`. Neither spelling of the row can match it.
- **Evidence:** script side reproduced: `C:\work\proj -> []`, `C:/work/proj -> []`,
  `/c/work/proj -> [home/winproj]` (the run used a made-up path under a users folder; it is
  shortened here to keep home-folder paths out of this file). That the harness sends `C:\…` is INFERENCE. CI's Windows
  job (`.github/workflows/ci.yml:573-589`) checks the hooks are wired, not that a stream resolves.
- **Fix:** Normalise both sides with `cygpath -u` when it exists; add one CI step that resolves a row.

#### P2-12 — P2 — `generate-contents.sh` writes filesystem data instead of dates under GNU `stat` (INFERENCE)

- **Where:** `runtime/generate-contents.sh:23` and `:27`.
- **What happens:** On GNU, `stat -f '%m' FILE` means "filesystem status": it fails for the operand
  `%m` but still prints a status block for `FILE` on stdout, and only then does the `||` fallback
  add the epoch. `:27` (`-f '%Sm' -t …`) prints a terse filesystem line, which is non-empty, so it
  is used as the date. The one test (`runtime/tests/test_list_streams.py:96-103`) checks only that
  `CONTENTS.md` exists.
- **Evidence:** INFERENCE; no GNU `stat` here. Confirm on Linux: `bash runtime/generate-contents.sh`
  and read any `CONTENTS.md`.
- **Fix:** Choose the flavour once (`stat --version >/dev/null 2>&1` → GNU), and discard stdout of
  the failed branch.

#### P2-13 — P2 — the nightly run's allow-list lets `git log` write any file (INFERENCE)

- **Where:** `runtime/nightly-consolidate.sh:178` (`"Bash(git log:*)"` and the three `git -C … log:*`
  grants). SPEC.md invariant 5 calls the grant "a real permission boundary".
- **What happens:** `git log --output=<file>` overwrites `<file>`. The run is unattended and reads
  notes that can hold pasted third-party text. `Read` is also unscoped.
- **Evidence:** git side reproduced: `git log --output=../victim.txt -1` replaced the file's
  content, rc 0. Whether Claude Code's matcher allows that exact command under this rule is
  INFERENCE; confirm with one headless call.
- **Fix:** Replace the prefix grants with one wrapper script that runs a fixed `git log` form, and
  grant only that script.

### P3

- **P3-1 — people-rule guard stops reading a file after a line that starts with `++ `.**
  `.githooks/pre-commit:71-75`. Such a line appears in the diff as `+++ …` and is taken for a file
  header; `file` becomes empty and later added lines are skipped. Reproduced: with a `++ agenda item`
  line above the flagged phrase the hook exits 0; without it, 1. Fix: read `+++` headers only
  straight after a `---` line, or use `git diff --cached --name-only -z` and diff each file.
- **P3-2 — a private-words file with CRLF line ends matches nothing; the default path ignores `PERMA_DIR`.**
  `.githooks/pre-push:44` and `:31`. Reproduced: `printf 'acme\r\n'` list, a commit adding "Acme again"
  was pushed. Fix: strip `\r`; default to `${PERMA_DIR:-$HOME/permanence}`.
- **P3-3 — nightly alerts pile up in the outbox when delivery is off, then arrive all at once.**
  `runtime/nightly-consolidate.sh:36-39` says the alert "no-ops harmlessly if events aren't enabled";
  `runtime/emit-event.sh:26` appends regardless. Reproduced: three alerts emitted, a first listener
  run printed all three. Each stream has its own cursor, so each stream gets the backlog. The
  cursor is a line count (`runtime/events-listen.sh:34-38`), so truncating the outbox silently
  hides new events. Fix: skip the alert when no listener hook is wired, or cap by age.
- **P3-4 — `shutdown-nudge.sh --install <time>` does not validate the time (INFERENCE).**
  `runtime/shutdown-nudge.sh:34` → `runtime/schedule-task.sh:185`. `5pm` gives
  `10#5pm: value too great for base` (reproduced for the arithmetic) after the plist has already
  been opened for writing at `:190`. Fix: the same `case` test `runtime/install.sh:53-58` uses.
- **P3-5 — an owner's edit to an installed command is lost on the second install run (by reading).**
  `runtime/bindings/claude-code/wire:28` copies the installed file to `.perma-bak` on every run with
  no marker or change test, so run two overwrites the backup with run one's fresh copy. Agents
  (`:66-76`) and skills keep edits properly. Fix: back up only when the installed copy differs.
- **P3-6 — on Linux a failed `crontab -l` replaces the user's crontab with one line (INFERENCE).**
  `runtime/schedule-task.sh:199`. "No crontab" and "could not read it" look the same. Fix: on a
  non-zero `crontab -l` whose stderr is not "no crontab for", stop.

### Info

- **I-1.** Third-party actions are referenced by movable tags (`.github/workflows/ci.yml:79,91,101`),
  and only one job sets `permissions:`. Pin by commit and set a read-only default.
- **I-2.** `runtime/context-meter.sh` prints nothing for a model id that is not in its lists, and
  nothing when use exceeds its window estimate. A new model family silently ends the warning.
- **I-3.** The suite run here gave 2 errors (`test_role_file.InstallRun`, `test_update_file_modes`).
  Both come from my copy being a `git archive` extract with no `.git`; they are not repo defects.
  All other tests passed (3 skipped).

## 4. Seams checked and found sound

- `update.sh` → `install.sh` → `schedule-task.sh`: with a scratch `HOME` the HOME guard skipped scheduling and said so (seen in the apply run).
- `update.sh` three-bucket logic for committed files: an owner file the template did not change stayed put; modes follow the release.
- `update.sh` → `_machinery` remote → `perma-dp-check.sh` `remotes()`: both use the same dead push address string.
- `install.sh:30` chmod set vs the tree: every file it touches is already `100755`, so it leaves no mode-only diff.
- People-rule guard vs the template's own Markdown: staging every shipped `.md` trips no pattern, so a clean upgrade commit is not blocked by release content.
- `session-start.sh` → `resolve-stream.sh` → `lib/role-file.sh`: longest-prefix match, trailing slash, perma-meta fallback to the project folder, missing role file message — read and consistent.
- `session-start.sh` / `events-listen.sh` / `stop-listen.sh` share the same project-folder fallback rule.
- `list-streams.sh` is the one list used by `generate-contents.sh` and `perma-dp-check.sh`; `PERMA_DIR` reaches it through the environment.
- `/perma-brief` reads the nightly log, so a failed or skipped night is surfaced without the events hooks.
- `perma-find.sh` on a small fixture: plain, line-wrapped and quoted forms of a name found; an ignored nightly log searched; a `.gz` named as not seen inside; its `find` cross-check balanced.
- `block-merge.sh` marker handling: one pair required, backup before replace (read; the symlink case is P2-6).
- Ownership guard in `schedule-task.sh` (read only): quote stripping and the `"$home/"` match are consistent with what `install.sh:59` writes.
- `make-backup.sh` ↔ `perma-dp-check.sh` `backups()`: same folder and name pattern; temp names do not match the plaintext glob.

## 5. Assumption ledger

| # | Assumption | Status | Evidence / how to check |
|---|---|---|---|
| 1 | QUICKSTART's install starts from `main`, not a tag | Verified | `QUICKSTART.md:10-11` |
| 2 | `main` is ahead of the tag in `_meta/VERSION` today | Verified | `git describe` → `v1.17.3-7`; two machinery files differ |
| 3 | `update.sh` comment: "Leaves your personal streams + registry + notes untouched, always" | Verified false in part | P1-2, P2-1 |
| 4 | pre-push header: reads "the names of the files it touches" | Verified false in part | P2-4 |
| 5 | `git checkout <tree> -- <path>` overwrites an untracked file | Verified | P1-2 run |
| 6 | The people guard runs on the upgrade commit | Verified | P1-4 run |
| 7 | Harnesses run a hook `command` through a shell | Unknown | install under a spaced path and open a session |
| 8 | Harness and scheduler environments do not carry `PERMA_DIR` | Unknown (very likely) | print `env` from a hook |
| 9 | Claude Code on Windows sends `cwd` as `C:\…` | Unknown | log the hook's stdin on Windows |
| 10 | GNU `stat -f '%m' FILE` prints a filesystem block for `FILE` | Unknown | run it on Linux |
| 11 | Antigravity blocks tool calls when a PreToolUse hook is missing | Unknown (the script's own comment says so) | rename the script, make a tool call |
| 12 | Claude Code's `Bash(git log:*)` rule admits `--output=` | Unknown | one headless call with that rule |
| 13 | Linux and Windows scheduler backends work | Unknown | not run; `schedule-task.sh:8-10` says the same |
| 14 | `QUICKSTART.md:31` "Works on macOS and Linux with no changes" | Unknown, doubted | P2-3, P2-12 |
| 15 | `nightly-consolidate.sh:138-139` comment: the three path spellings fix a custom location | Unknown, doubted | P2-2 shows the job does not receive `PERMA_DIR` at all |
| 16 | The test suite passes at this commit | Verified with a caveat | I-3 |

## 6. Not covered

- `runtime/stale-loops.sh` and `runtime/perma-help.sh`: not read.
- `runtime/perma-find.sh` internals (about 1,100 lines): header and command doc read, six black-box probes only; `--history` and `--people` not exercised.
- `runtime/context-meter.sh`: read once, not tested.
- `runtime/migrate-from-brain.sh`: read once, not run. Noted in passing: it calls `launchctl` and removes plists with no HOME guard (`:46-49`), fixes `NEW` to the default location (`:23`), and does not save `settings.json` when it only removed one hook from a mixed entry (`:143-152`).
- `.github/workflows/ci.yml`: structure, triggers, the release job and the tests job read; the `upgrade-path` and `install-matrix` step bodies were not.
- `runtime/commands/*.md`: only `perma-unregister`, parts of `perma-brief`, `perma-find` and `perma-consolidate-review` were read. `runtime/roles/pm.md` was not.
- `install.sh` run directly with a custom `PERMA_DIR`: the permission system declined that one command, so P2-2 rests on the wire's code, the settings file from the allowed upgrade run, and a direct run of `session-start.sh`.
- `nightly-consolidate.sh` was never executed (it would start a real `claude` run).
- Nothing was run on Linux or Windows.
