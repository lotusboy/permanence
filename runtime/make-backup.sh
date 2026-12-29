#!/bin/bash
# Make an age-encrypted backup of the whole Permanence (all history, one opaque file).
# Repeatable: run any time to refresh the backup. Restore = decrypt + git clone (see below).
#
# ONE-TIME SETUP (do once, before the first run):
#   age-keygen -o ~/.config/age/perma-backup.key
#   → copy that key file's contents into your password manager + one more place.
#     Lose the laptop: restore from the blob + key. Lose the key: the backup is gone.
#     NEVER store the key alongside the .age blob.
#
# RESTORE (pick the dated bundle you want — newest unless you're deliberately rolling back):
#   age -d -i ~/.config/age/perma-backup.key -o permanence.bundle ~/Backups/perma-YYYY-MM-DD-HHMM.bundle.age
#   git clone permanence.bundle ~/permanence
#   git -C ~/permanence remote remove origin
#   git -C ~/permanence config core.hooksPath .githooks   # re-arm the people-guard
#   bash ~/permanence/runtime/install.sh                  # rebuilds commands, skills, harness hooks, CLAUDE.md
#
# TWO artefacts are written, because two different problems:
#   perma-*.bundle.age       Permanence itself — full git history. Also carries everything install.sh
#                            can REBUILD: commands, personal skills, harness hooks, the CLAUDE.md blocks.
#   claude-state-*.tar.age   the bits install.sh CANNOT rebuild — Claude's memory files, settings.json,
#                            and the skills' credentials files (deliberately kept out of Permanence repo).
#
#   RESTORE the state blob, after Permanence is back and install.sh has run:
#     age -d -i ~/.config/age/perma-backup.key ~/Backups/claude-state-YYYY-MM-DD-HHMM.tar.age \
#       | tar -xzf - -C ~
set -euo pipefail
# Every file this script makes is the owner's alone. The plain-text bundle and archive below are a full
# copy of Permanence: `git bundle create` replaces mktemp's 0600 file with one in the default mode
# (0644, readable by other accounts) unless the umask says otherwise.
umask 077
PERMA="${PERMA_DIR:-$HOME/permanence}"
KEY="$HOME/.config/age/perma-backup.key"
KEEP=3                                          # dated bundles to retain locally (real retention = your off-machine Drive copies)
OUT="$HOME/Backups/perma-$(date +%Y-%m-%d-%H%M).bundle.age"
[ -f "$KEY" ] || { echo "No key at $KEY — run: age-keygen -o $KEY (then store it safely)"; exit 1; }
RECIP=$(grep -oE 'age1[a-z0-9]+' "$KEY" | head -1)
[ -n "$RECIP" ] || { echo "Could not read public recipient from $KEY"; exit 1; }
mkdir -p "$(dirname "$OUT")"
# All plain-text temporaries live in one private folder (0700), so even a file left by a killed run
# cannot be read by another account, and one trap removes them all.
# prune <the file this run has just written> <its kind> <all files of that kind>: keeps the newest $KEEP by
# date, and always the one just written, also when a clock moved back dates the others later.
prune() {
  local new="$1" kind="$2" n=1 old; shift 2
  ls -1t "$@" 2>/dev/null | while IFS= read -r old; do
    [ "$old" = "$new" ] && continue
    n=$((n + 1))
    [ "$n" -le "$KEEP" ] || { rm -f "$old" && echo "    pruned older local $kind: $(basename "$old")"; }
  done
}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/permanence-backup.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
TMP="$WORK/permanence.bundle"
VER="$WORK/permanence.verify"

# Pre-flight: a git bundle only ever captures COMMITTED history. Bundling silently while the
# tree is dirty produces a backup that omits whatever hasn't been committed yet — and without
# this check, the "round-trip verified" line below would say the backup succeeded with no
# mention that today's still-uncommitted notes are not in it. Dirty is not fatal (a backup of
# everything-but-today still beats no backup), but it must be loud. It does not change the pruning
# below: an older bundle holds committed history only as well. (The exception: work whose commit was undone
# later, by git reset, git stash pop or a deleted branch, can be in an older bundle and not in this one.)
DIRTY="$(git -C "$PERMA" status --porcelain 2>/dev/null)"
if [ -n "$DIRTY" ]; then
  echo "WARN  ~/permanence has uncommitted changes — this backup will NOT include them:"
  printf '%s
' "$DIRTY" | sed 's/^/      /'
  echo "      Run /perma-shutdown (or commit by hand) first for a backup that covers everything."
fi

git -C "$PERMA" bundle create "$TMP" --all
git -C "$PERMA" bundle verify "$TMP" >/dev/null
age -r "$RECIP" -o "$OUT.tmp" "$TMP"
mv "$OUT.tmp" "$OUT"                         # atomic swap — never clobber a good copy
# round-trip: decrypt the blob we just wrote + verify it restores, before trusting it
age -d -i "$KEY" -o "$VER" "$OUT"
git -C "$PERMA" bundle verify "$VER" >/dev/null
if [ -n "$DIRTY" ]; then
  echo "OK  wrote $OUT ($(du -h "$OUT" | cut -f1)) · recipient $RECIP · round-trip verified — COMMITTED HISTORY ONLY, see WARN above"
else
  echo "OK  wrote $OUT ($(du -h "$OUT" | cut -f1)) · recipient $RECIP · round-trip verified"
fi

# --- second artefact: the ~/.claude state install.sh cannot rebuild ---------------------------
# Allowlist, never a blanket tar of ~/.claude: that directory also holds sessions/, history.jsonl,
# shell-snapshots/ and telemetry — full transcript history we do not want in a backup blob.
SOUT="$HOME/Backups/claude-state-$(date +%Y-%m-%d-%H%M).tar.age"
LIST="$WORK/claude.state.list"
STAR="$WORK/claude.state.tar"
# Each path is looked for only if it exists. Under set -e and pipefail, a missing one (a failing find,
# or a false [ -f ] as the block's last command) used to end the whole script here, with no message,
# after the Permanence backup and before this one and the pruning. A real failure still stops it, and
# find says why.
{
  if [ -d "$HOME/.claude/projects" ]; then find "$HOME/.claude/projects" -maxdepth 2 -type d -name memory; fi
  if [ -d "$HOME/.claude/skills" ]; then find "$HOME/.claude/skills" -name credentials; fi   # secrets: kept OUT of Permanence repo
  for f in "$HOME/.claude/settings.json" "$HOME/.claude/settings.local.json"; do
    if [ -f "$f" ]; then echo "$f"; fi
  done
} | sed "s|^$HOME/||" > "$LIST"

if [ -s "$LIST" ]; then
  tar -czf "$STAR" -C "$HOME" -T "$LIST"
  age -r "$RECIP" -o "$SOUT.tmp" "$STAR"
  mv "$SOUT.tmp" "$SOUT"
  # round-trip: decrypt and confirm the archive lists, before trusting it
  age -d -i "$KEY" "$SOUT" | tar -tzf - >/dev/null
  echo "OK  wrote $SOUT ($(du -h "$SOUT" | cut -f1)) · $(wc -l < "$LIST" | tr -d ' ') paths · round-trip verified"
  prune "$SOUT" "state backup" "$HOME/Backups"/claude-state-*.tar.age
else
  echo "WARN  no ~/.claude state paths matched — state blob NOT written"
fi
# Retain only the last $KEEP dated bundles locally; prune older ones (newest-first by mtime).
# Whatever the state of the tree: a per-install settings file that stays untracked used to stop the pruning
# for good, and a file that was never committed is in no bundle, old or new. Work whose commit was undone
# later can be in an older bundle only, and goes with it; the owner chose this rule knowing that. This runs
# last, so nothing is pruned before the new bundle has been decrypted and verified above.
prune "$OUT" "backup" "$HOME/Backups"/perma-*.bundle.age
echo "    local retention: newest $KEEP kept in ~/Backups. Upload THIS file to your Drive and keep 3 there (real off-machine retention)."
