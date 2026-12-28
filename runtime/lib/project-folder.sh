#!/usr/bin/env bash
# project-folder.sh — sourced, never run directly. The one place that decides which folder a session's
# project is looked up by, so session-start.sh and session-load.sh always name the same project. The rule
# stood in session-start.sh alone until the review of 2026-12-24 (S-6): session-load.sh then said nothing
# in a session whose project session-start.sh had named.
#
# What a change here must keep:
#   - A working folder registered to a stream decides; the project folder is asked only when the working
#     folder has no row, or matches a perma-meta one.
#   - resolve-stream.sh is given one folder and nothing else. An upgrade can hold back an owner's changed
#     copy of it, so this file can stand beside an earlier one.
#   - Nothing is printed here: each hook has its own words. session-start.sh compares the two answers to
#     say which fallback was taken.
#   - session-load.sh runs this on every prompt of a session that has no project: look up no more than needed.

# shellcheck disable=SC2034  # the hooks that source this file read the two answers
_perma_session_stream() {  # <working folder>: sets OWN_STREAM (that folder's own answer) and SESSION_STREAM
  local project theirs
  OWN_STREAM="$("$PERMA/runtime/resolve-stream.sh" "$1" 2>/dev/null)"
  SESSION_STREAM="$OWN_STREAM"
  # After a compaction the hook's cwd is wherever the shell last was — a scratchpad, say — not the project.
  # On 2026-10-08 that unloaded a stream and the PM role for the rest of a session. So when cwd resolves
  # to nothing, try the session's project folder, which Claude Code sets for every hook.
  #
  # The same after a compaction when cwd is inside ~/permanence: a session launched in a project can cd
  # into its own notes folder, and every folder there matches the perma-meta row, so the session lost
  # its stream (2026-11-15). The launch folder is the session's identity: use its stream when it has a
  # real one. A session launched in a perma-meta folder resolves to perma-meta here too, and stays so.
  case "$OWN_STREAM" in (""|perma-meta) ;; (*) return 0 ;; esac
  [ -n "${CLAUDE_PROJECT_DIR:-}" ] || return 0
  # The registry holds physical paths, so a symlinked project folder is resolved with pwd -P first.
  # The "." keeps a line break at the end of the folder's name, which $(...) takes off.
  project="$(cd "$CLAUDE_PROJECT_DIR" 2>/dev/null && pwd -P && printf .)"
  project="${project%$'\n'.}"
  [ -n "$project" ] || project="$CLAUDE_PROJECT_DIR"
  [ "$project" != "$1" ] || return 0
  theirs="$("$PERMA/runtime/resolve-stream.sh" "$project" 2>/dev/null)"
  [ -z "$theirs" ] || SESSION_STREAM="$theirs"
  return 0
}
