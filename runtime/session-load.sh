#!/usr/bin/env bash
# Permanence session-load (UserPromptSubmit hook) — reliable per-session context auto-load.
# ---------------------------------------------------------------------------------
# Why: the SessionStart hook injects "read this project's stream" as PASSIVE context, which the
# model sees but doesn't reliably ACT on until the user references it ("refer to Permanence"). A
# UserPromptSubmit hook fires on the user's actual turn, so the model acts on the injected
# instruction. This fires that load ONCE per session (first prompt only) when the workspace is a
# registered stream — then stays silent. Best-effort, local, zero output when there's nothing to do.
PERMA="${PERMA_DIR:-$HOME/permanence}"
[ -d "$PERMA" ] || exit 0

input=$(cat 2>/dev/null)   # UserPromptSubmit delivers a JSON object on stdin (session_id, cwd, …)
if command -v python3 >/dev/null 2>&1; then
  # Each value ends in a NUL byte, so a blank or a line break in a folder's name stays part of it, as in
  # session-start.sh (review of W16, F1).
  { IFS= read -r -d '' SID; IFS= read -r -d '' CWD; } < <(printf '%s' "$input" | python3 -c '
import json,sys
try: d=json.load(sys.stdin)
except Exception: d={}
print(d.get("session_id") or d.get("transcript_path") or "nosid", d.get("cwd") or "", sep="\0", end="\0")
' 2>/dev/null)
else
  # No python3: without it, SID silently came back empty, the "${SID:-nosid}" check below then
  # read as already-nosid, the once-per-session marker never got set, and this hook's whole
  # auto-load paragraph re-injected on EVERY prompt of the session rather than just the first.
  # A plain-text extraction is good enough here — session_id/cwd are simple strings, and this is
  # a degraded fallback, not the primary path.
  SID="$(printf '%s' "$input" | sed -n 's/.*"session_id"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')"
  CWD="$(printf '%s' "$input" | sed -n 's/.*"cwd"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')"
  [ -n "$SID" ] || SID="nosid"
fi
[ -n "${CWD:-}" ] || CWD="$(pwd -P)"   # the physical path, as session-start.sh does

# Once per session: a marker keyed by session id. (Falls through to inject-every-prompt only in the
# rare case no session id is provided — functional, just chattier.)
if [ "${SID:-nosid}" != "nosid" ]; then
  marker="/tmp/.perma-loaded-$(printf '%s' "$SID" | tr -c 'A-Za-z0-9' _)"
  [ -f "$marker" ] && exit 0
fi

# Which folder is looked up: one rule, shared with session-start.sh (see there), read from this hook's own
# folder. Without it, the working folder alone; session-start.sh is the hook that says the file is missing.
HOOK="${BASH_SOURCE[0]}"
while [ -L "$HOOK" ]; do
  LINK="$(readlink "$HOOK")"
  case "$LINK" in (/*) HOOK="$LINK" ;; (*) HOOK="$(dirname "$HOOK")/$LINK" ;; esac
done
# shellcheck source=lib/project-folder.sh
. "$(dirname "$HOOK")/lib/project-folder.sh" >/dev/null 2>&1
if declare -F _perma_session_stream >/dev/null; then
  _perma_session_stream "$CWD"
else
  OWN_STREAM="$("$PERMA/runtime/resolve-stream.sh" "$CWD" 2>/dev/null)"
  SESSION_STREAM="$OWN_STREAM"
fi
stream="$SESSION_STREAM"
[ -z "$stream" ] && exit 0            # unregistered / non-Permanence workspace → nothing to load
if [ "$stream" = "perma-meta" ]; then  # brief-level only
  # Settled for the session only when the working folder itself is perma-meta. When only the project folder
  # is, the session can still move to a project, and is told to load it then (review of W16, F3).
  [ "$OWN_STREAM" = "perma-meta" ] && [ -n "${marker:-}" ] && touch "$marker"
  exit 0
fi

[ -n "${marker:-}" ] && touch "$marker"
if [ ! -d "$PERMA/$stream" ]; then     # a registry row naming a stream with no folder (review S-24)
  printf 'Permanence: this workspace is registered as the "%s" stream, but that stream has no folder (%s/%s). Nothing to load; tell the owner the registry row needs fixing.\n' "$stream" "$PERMA" "$stream"
  exit 0
fi
printf 'Permanence auto-load (once this session): this workspace is the "%s" stream. Before answering, read its current context now — %s/%s/PROJECT.md and QUESTIONS.md, plus the recent tail of LOG.md (and STRATEGY.md / PEOPLE.md if present) — so you continue with the project state instead of a blank slate. Keep it updated as things move.\n' "$stream" "$PERMA" "$stream"
