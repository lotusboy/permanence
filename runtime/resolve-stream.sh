#!/bin/bash
# resolve-stream.sh <path> — print Permanence stream registered for <path> (longest-prefix
# match against _meta/REGISTRY.md), or print nothing if unregistered. Used by the two session hooks,
# session-start.sh and session-load.sh (through runtime/lib/project-folder.sh), by /perma-startup,
# /perma-shutdown and /perma-unregister, and by the pm role (runtime/roles/pm.md).
# Output: the stream name on stdout (e.g. "home/kitchen" or "perma-meta"), or empty.

PERMA="${PERMA_DIR:-$HOME/permanence}"
REG="$PERMA/_meta/REGISTRY.md"
[ -f "$REG" ] || exit 0

TARGET="${1:-$(pwd -P)}"

BEST_PATH=""
BEST_STREAM=""
# "|| [ -n "$line" ]": read fails on a last line with no newline after it, but has filled $line.
# Without it the last row was never seen, and the project registered last read as not registered.
while IFS= read -r line || [ -n "$line" ]; do
  # A row missing its leading "|" used to silently shift every field by one — the workspace path
  # column would be read as the stream name, fail the "starts with /" check below, and the row
  # would vanish with no signal that it was ever in the file. Requiring the (whitespace-trimmed)
  # line to start with "|" makes that skip an explicit, intentional one instead of an accident of
  # how IFS='|' happens to split a malformed row.
  trimmed="${line#"${line%%[![:space:]]*}"}"
  case "$trimmed" in ('|'*) ;; (*) continue ;; esac
  IFS='|' read -r _ ws stream _ <<< "$line"
  ws=$(echo "$ws" | sed 's/`//g;s/^[[:space:]]*//;s/[[:space:]]*$//')
  stream=$(echo "$stream" | sed 's/`//g;s/^[[:space:]]*//;s/[[:space:]]*$//')
  # Backticks are stripped above: Markdown invites `/path` and `stream`, and a backticked path used to
  # match nothing while a backticked stream came back with its backticks (review 2026-12-04, S-24).
  case "$ws" in (/*) ;; (*) continue;; esac          # only path rows
  # A row that names no stream is passed over. It used to win by length and hide the valid row of a parent
  # folder (review 2026-12-24, S-15). A row that says perma-meta keeps a subfolder out of its parent's project,
  # for a session launched there; one launched in the parent keeps the parent's project when it moves in
  # (runtime/lib/project-folder.sh).
  [ -n "$stream" ] || continue
  # Normalize a trailing slash before comparing — "/Users/me/proj/" and "/Users/me/proj" must
  # match the same workspaces. Left as-is, a trailing slash made a row match NEITHER the
  # directory itself nor anything under it, so it silently matched nothing at all.
  case "$ws" in (?*/) ws="${ws%/}" ;; esac
  case "$TARGET" in
    ("$ws"|"$ws"/*)
      if [ ${#ws} -gt ${#BEST_PATH} ]; then BEST_PATH="$ws"; BEST_STREAM="$stream"; fi
      ;;
  esac
done < "$REG"

[ -n "$BEST_STREAM" ] && printf '%s\n' "$BEST_STREAM"
exit 0
