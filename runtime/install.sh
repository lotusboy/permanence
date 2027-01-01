#!/bin/bash
# Bind Permanence's runtime to this machine's AI-harness bindings.
# Idempotent — run after clone, after pulling runtime changes, or any time to verify.

set -u
PERMA="${PERMA_DIR:-$HOME/permanence}"

# One install at a time in one home folder (W24): every step below writes files that another install writes too.
# The system holds the lock, on file descriptor 9, which every program started below inherits. It frees the lock
# when the last of them has ended, a wire that outlives a killed install.sh included. So there is no process id to
# check, no age to judge and nothing to clean up. The lock is for the home folder, not for $PERMA: two Permanence
# folders share one home. The file is empty and is never deleted: deleting it would let two installs each lock a
# file of their own.
LOCK="$HOME/.perma-install.lock"
take_lock() {  # 0: this install has it; 1: another install has it; anything else: no lock can be had here
  # perl first: macOS, Git for Windows and most Linux systems have it, and it tells "held" from every other
  # refusal. It runs as a direct child, not in a subshell: the lock belongs to the open file that it shares with
  # this shell, so it outlives perl.
  perl -e 'use Fcntl ":flock"; use Errno "EWOULDBLOCK"; open(my $f, ">&=", 9) or exit 2;
    exit(flock($f, LOCK_EX | LOCK_NB) ? 0 : $! == EWOULDBLOCK ? 1 : 2)' 2>/dev/null
  local rc=$? said
  [ "$rc" -le 1 ] && return "$rc"
  # flock of BusyBox ends with 1 for a held lock and for any error, but it has something to say only for an error.
  said="$(flock -n 9 2>&1)"; rc=$?
  [ "$rc" -eq 1 ] && [ -n "$said" ] && rc=2
  return "$rc"
}
lock_rc=2
# Only a plain file, or none yet. A named pipe at that name would hold the open for ever.
if [ -f "$LOCK" ] || [ ! -e "$LOCK" ]; then
  # For reading when it cannot be written, as after one install run by root.
  { exec 9>>"$LOCK" || exec 9<"$LOCK"; } 2>/dev/null && { take_lock; lock_rc=$?; }
fi
# PERMA_INSTALL_PARENT: the process id of the install whose personal script (near the end) started this one. While
# that install runs, it is the one that has the lock, and it waits for this one, so this one does not wait for it.
# Known limit: when it is killed while this one runs, its lock is free, and a third install can run beside this one.
# shortcut: a process id can be given out again after that install ended, upgrade when a personal script that leaves
# a program running, which installs much later, turns up: look for the id among this process's own parents.
if [ "$lock_rc" -eq 1 ] && ! kill -0 "${PERMA_INSTALL_PARENT:-none}" 2>/dev/null; then
  # Under the 2 minutes after which an AI tool's shell can stop an upgrade that waits here.
  WAIT=90
  echo "Permanence install: another install is running in this home folder. Waiting for it to end, for $WAIT seconds at most ..."
  # By the clock, so that slow tries do not add up; and by a count, so that a clock that is set back does not either.
  tries=$WAIT; SECONDS=0
  while [ "$lock_rc" -eq 1 ] && [ "$tries" -gt 0 ] && [ "$SECONDS" -lt "$WAIT" ]; do
    sleep 1 2>/dev/null && tries=$((tries - 1))
    take_lock; lock_rc=$?
  done
  if [ "$lock_rc" -eq 1 ]; then
    echo "Permanence install: FAILED — the other install did not end within $WAIT seconds, so this one stopped and changed nothing. When the other one has ended, or you have closed it, re-run install.sh."
    exit 1
  fi
fi
[ "$lock_rc" -le 1 ] || echo "  install lock: none can be had here ($LOCK cannot be opened, or this system cannot lock it), so do not run two installs at the same moment. This one goes on."

SHA=$(git -C "$PERMA" rev-parse --short HEAD 2>/dev/null || echo "unversioned")

# Tracks whether a step that matters actually succeeded, so the final line can say so honestly.
# Without this, install.sh printed "done." unconditionally — an unparseable settings.json or a
# broken harness-binding wire script all left the install silently incomplete while reporting
# success. Not every possible failure in this script is caught (a full `set -e` audit was judged
# riskier — several lines here rely on an expected, harmless failure via `2>/dev/null` or `||`,
# and blanket -e risks a NEW silent-abort mode instead of fixing this one); this covers the
# concrete cases most likely to leave hooks unwired.
INSTALL_FAILED=0

# Collects standing-instruction files block-merge.sh refused to touch (a mismatched perma:begin/end
# marker, or something that is neither a file nor a folder) — a deliberate soft warning, never a wire
# failure, but easy to miss scrolling past a long install log otherwise. Exported so every binding's wire subprocess (a separate process) can
# append to the same file as install.sh's own direct block-merge.sh calls (step 3 below).
PERMA_ATTENTION_FILE="$(mktemp 2>/dev/null || echo "/tmp/.perma-attention-$$")"
export PERMA_ATTENTION_FILE
: > "$PERMA_ATTENTION_FILE" 2>/dev/null
trap 'rm -f "$PERMA_ATTENTION_FILE"' EXIT

echo "Permanence install — runtime @ $SHA"

# 1. Executable bits + git hooks path (re-run needed once after any re-clone)
chmod +x "$PERMA/runtime/"*.sh "$PERMA/.githooks/"* "$PERMA/runtime/bindings/"*/detect "$PERMA/runtime/bindings/"*/wire 2>/dev/null
git -C "$PERMA" config core.hooksPath .githooks
# .gitignore is the owner's file and no upgrade replaces it, so a line the machinery starts to need
# is added here, once, at the end. Without this an upgraded install showed runtime/__pycache__/ as an
# untracked file for ever.
# A last line with no final newline gets one first; otherwise the new rule joined onto it, and the
# owner's last rule stopped working (review S-22: "secrets.env" became "secrets.env__pycache__/").
for ig in '__pycache__/' '*.pyc' '.pytest_cache/'; do
  grep -qxF "$ig" "$PERMA/.gitignore" 2>/dev/null && continue
  [ -s "$PERMA/.gitignore" ] && [ -n "$(tail -c1 "$PERMA/.gitignore")" ] && printf '\n' >> "$PERMA/.gitignore"
  printf '%s\n' "$ig" >> "$PERMA/.gitignore"; echo "  .gitignore: added $ig"
done
echo "  hooks: core.hooksPath=.githooks (pre-commit people-guard + pre-push guard)"

# 2. Scheduled tasks — cross-platform via schedule-task.sh (launchd/cron/schtasks, per OS)
mkdir -p "$PERMA/runtime/logs"
source "$PERMA/runtime/schedule-task.sh"
# $PERMA is embedded here inside its own literal double-quotes ("$PERMA"), not bare — this
# string is re-parsed as a shell command line a second time, by launchd/cron/schtasks, once the
# scheduled job actually fires. A bare, unquoted $PERMA containing a space (a real macOS
# possibility — "/Users/Anna Smith") word-splits at that second parse: launchd tried to run
# "/Users/Anna" as the command with "Smith/permanence/..." as its argument, confirmed by running
# it. Embedding the quote characters now is what survives that second parse.
# The run time is a per-install setting (v1.5.0): runtime/.consolidate-time holds one line, HH:MM.
# No file (the template ships none) means 05:30, as before. A laptop that sleeps overnight wants a
# time when it is normally open — the awake gate in nightly-consolidate.sh skips a day it is not.
CONSOLIDATE_TIME="$(grep -v '^[[:space:]]*$' "$PERMA/runtime/.consolidate-time" 2>/dev/null | head -n1 | tr -d '[:space:]')"
case "$CONSOLIDATE_TIME" in
  [01][0-9]:[0-5][0-9]|2[0-3]:[0-5][0-9]) ;;
  "") CONSOLIDATE_TIME="05:30" ;;
  *)  echo "  FAILED: runtime/.consolidate-time is '$CONSOLIDATE_TIME' — expected HH:MM (24-hour). Using 05:30."
      INSTALL_FAILED=1; CONSOLIDATE_TIME="05:30" ;;
esac
schedule_task "perma-consolidate" "\"$PERMA\"/runtime/nightly-consolidate.sh >> \"$PERMA\"/runtime/logs/nightly-consolidate.log 2>&1" "daily $CONSOLIDATE_TIME"
# 0 scheduled, 2 skipped on purpose (said why above), 1 the scheduler refused it (review S-16).
SCHEDULE_RC=$?
# Anything but scheduled (0) or skipped on purpose (2) is a failure, here and in the summary below.
case "$SCHEDULE_RC" in 0|2) ;; *) INSTALL_FAILED=1 ;; esac

# Cognitive-debt scan removed (v1.2.0) — nothing here can reschedule it anymore, so clean up a
# job an earlier install may have left behind. Gated on a job actually existing so this stays
# silent for everyone who never had it (the common case going forward).
if [ -n "$(_existing_job_command "perma-cogdebt" 2>/dev/null)" ]; then
  echo "  cogdebt scan: no longer supported, removing its scheduled job"
  unschedule_task "perma-cogdebt"
fi

# 3. AGENTS.md (other AI tools that read it — Claude Code has its own binding, step 4 below):
#    the same delimited-block merge, into GLOBAL per-machine paths ONLY — never a project-
#    committed AGENTS.md, which invariant 1 forbids (that file is meant to be shared with every
#    contributor). Only touches a tool's config path if that tool's own config directory already
#    exists (real signal it's installed) — never invents one. The emerging unifying standard path
#    is written unconditionally since it's dedicated to exactly this purpose, not a directory
#    shared by unrelated tools. `_perma_block_merge` (runtime/lib/block-merge.sh) is the one
#    place that splices into someone else's file, so it carries the safety net there: refuse to
#    touch a mismatched begin/end pair (writing through one would delete everything after it) and
#    back up before any in-place replace.
if [ -f "$PERMA/runtime/lib/block-merge.sh" ]; then
  source "$PERMA/runtime/lib/block-merge.sh"
else
  lib=runtime/lib/block-merge.sh
  # Said once, here, for the wires of step 4 too: they load the same file, and go on to their later steps without it.
  # HEAD while it still holds the file; once the removal is committed, the parent of the commit that removed it.
  at=HEAD; git -C "$PERMA" cat-file -e "HEAD:./$lib" 2>/dev/null \
    || at="$(git -C "$PERMA" -c log.showSignature=false log -1 --diff-filter=D --format=%p -- "$lib" 2>/dev/null)"
  if [ -n "$at" ]; then how="git -C \"$PERMA\" checkout $at -- $lib"
  else how="copy it from a new clone of the Permanence template"; fi
  echo "  standing instructions: FAILED — $PERMA/$lib is missing, so no AGENTS.md, CLAUDE.md or GEMINI.md got its Permanence block; none was touched. Get the file back ($how), then re-run install.sh."
  INSTALL_FAILED=1
  _perma_block_merge() { return 1; }
fi
AGENTS_BLOCK_SRC="$PERMA/runtime/agents-md-block.md"
merge_agents_block() {  # merge_agents_block <target-file>
  local dst="$1"
  _perma_block_merge "$dst" "$AGENTS_BLOCK_SRC" && echo "  AGENTS.md: Permanence block refreshed at $dst"
}
merge_agents_block "$HOME/.config/agents/AGENTS.md"                 # emerging unifying standard — always
[ -d "$HOME/.codex" ]   && merge_agents_block "$HOME/.codex/AGENTS.md"    # OpenAI Codex, if installed
[ -d "$HOME/.factory" ] && merge_agents_block "$HOME/.factory/AGENTS.md" # droid, if installed
[ -f "$HOME/.config/AGENTS.md" ] && merge_agents_block "$HOME/.config/AGENTS.md"  # Amp, if it already exists
# Devin and Google Antigravity are not in the list above on purpose: each has its own binding
# (runtime/bindings/devin/, runtime/bindings/antigravity/), which step 4 below runs when its detect
# script finds the tool. A tool that has no binding and reads none of the files above is left to
# the manual fallback (see docs/TOOL-SUPPORT.md).

# 4. AI-harness bindings — every runtime/bindings/<harness>/ directory, Claude Code included:
#    its own detect script decides whether it applies to this machine, its own wire script does
#    the actual merge. install.sh knows nothing about any specific harness here — adding one is a
#    new directory, not an edit to this file. See design/harness-binding-mechanism.md.
for b in "$PERMA/runtime/bindings/"*/; do
  [ -d "$b" ] || continue
  name="$(basename "$b")"
  if [ ! -x "$b/detect" ]; then
    echo "  binding: $name — no executable detect script, skipping (step 1's chmod should have covered this; check the file exists and is committed with the executable bit set)"
    continue
  fi
  "$b/detect" >/dev/null 2>&1
  detect_rc=$?
  if [ "$detect_rc" -eq 0 ]; then
    if [ -x "$b/wire" ] && "$b/wire"; then
      echo "  binding: $name wired"
    elif [ -x "$b/wire" ]; then
      echo "  binding: $name — FAILED to wire (see above)"
      INSTALL_FAILED=1
    else
      echo "  binding: $name detected, no wire script yet"
    fi
  elif [ "$detect_rc" -ne 1 ]; then
    # The detect contract is exit 0 (present) or 1 (absent) — anything else means detect itself
    # is broken (a crash, a typo, a missing intermediate command), not a clean "not installed"
    # signal, and was previously indistinguishable from one.
    echo "  binding: $name — detect exited with unexpected code $detect_rc (expected 0 or 1) — treating as broken, not absent"
    INSTALL_FAILED=1
  fi
done

# 5. Shutdown nudge (macOS) — OPT-IN. A weekday end-of-day notification reminding you to run
#    /perma-shutdown. Not installed automatically (a desktop ping is a personal choice).
echo "  shutdown nudge: to get a weekday reminder to run /perma-shutdown, enable it:"
echo "      $PERMA/runtime/shutdown-nudge.sh --install 17:00   (change the time, or --uninstall to remove)"

if [ -s "$PERMA_ATTENTION_FILE" ]; then
  n=$(wc -l < "$PERMA_ATTENTION_FILE" | tr -d ' ')
  echo "  NEEDS ATTENTION: $n standing-instruction file(s) did not get the current Permanence block (a malformed perma:begin/end marker, a link whose file could not be written, or something at its name that is neither a file nor a folder) — see the WARN line(s) above for which file(s) and how to fix."
fi

case "$SCHEDULE_RC" in
  0) echo "  nightly consolidate: daily at $CONSOLIDATE_TIME (change it: echo HH:MM > $PERMA/runtime/.consolidate-time, then re-run install.sh)" ;;
  2) echo "  nightly consolidate: NOT scheduled — skipped, see the scheduling line above for why" ;;
  *) echo "  nightly consolidate: NOT scheduled — FAILED, see the scheduling line above" ;;
esac
if [ -z "$(grep -v '^[[:space:]]*$' "$PERMA/runtime/.role" 2>/dev/null)" ]; then
  echo "  role: none. Optional — have Claude act as your project manager in every session: echo pm > $PERMA/runtime/.role (see runtime/roles/pm.md)"
fi
# v1.13.1: a role file of the owner's own, written before v1.12.0, can still send every session to the
# project team's tools, which moved to bakehouse. No upgrade edits the owner's file, so say so here,
# on the install run that follows every upgrade. A warning only: it never edits the file or fails the run.
# shellcheck source=lib/role-file.sh
{ . "$PERMA/runtime/lib/role-file.sh" && _perma_role_check; } 2>/dev/null || true

# The owner's personal Claude config (skills, hooks, agents, a personal CLAUDE.md block), if this install
# keeps one. It lives in _personal/, which never travels with the template; this line only runs it.
if [ -x "$PERMA/_personal/claude/install-personal.sh" ]; then
  # 9>&-: what this script starts and leaves running does not keep the lock.
  PERMA_INSTALL_PARENT=$$ bash "$PERMA/_personal/claude/install-personal.sh" 9>&-
fi

if [ "$INSTALL_FAILED" -eq 0 ]; then
  echo "done."
else
  echo "done, WITH FAILURES — see the lines above marked FAILED. Fix those, then re-run install.sh (safe to re-run any time)."
fi
# The status tells a caller (update.sh, CI) what the last line says (review S-16).
exit "$INSTALL_FAILED"
