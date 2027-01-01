#!/usr/bin/env bash
# block-merge.sh — sourced, never run directly. Defines _perma_block_merge, the one place
# Permanence splices a delimited block into a file it doesn't own outright (CLAUDE.md, AGENTS.md,
# and any AI-harness binding's own standing-instruction file). Shared because the safety net
# (refuse a mismatched begin/end pair, back up before any in-place replace) must not drift between
# call sites — duplicating this function was the risk, not the fix.
#
# Sourced by: runtime/install.sh (the AGENTS.md step, for OTHER AGENTS.md-reading tools) and
# runtime/bindings/claude-code/wire (CLAUDE.md). Any future binding's own standing-instruction
# write should source this too, rather than reimplementing the splice.

# One change (W24): the file is read once, into a private copy that no other process knows of. The markers,
# the backup and the new text all come from that copy, and the new text goes in place by one rename. Until
# W24 the file was read twice and the new text had one fixed name, <file>.tmp: two installs at the same
# moment then made a file that grew until the disk was full, lost the owner's text, or left two blocks.
# install.sh lets one install run at a time; this holds without that too, on a machine that has no lock, and
# for a tool that reads the file meanwhile. Beside an install of an earlier release the owner's text is kept
# too, but a file that had no block yet can end with two: that release's own merge looks for a block first and
# copies the file later, and nothing here can stop it.
#
# A merge that is killed can leave a private copy behind, <file>.tmp.<number>. No later run reads it or
# trips over it, and it can be deleted.

# A new empty file beside <file> that is this process's alone; prints its name. set -C makes the file with
# O_EXCL, so the kernel gives a name to one caller only. Fails when no file can be made there.
_perma_block_private() {  # _perma_block_private <file> <umask>
  local f="$1.tmp.$$" n=0
  until (set -C; umask "$2"; : > "$f") 2>/dev/null; do
    [ -e "$f" ] || return 1
    n=$((n + 1)); f="$1.tmp.$$.$n"
  done
  printf '%s\n' "$f"
}

# The file that a link leads to in the end, or the name itself when it is no link. When that cannot be
# worked out (a loop, no readlink), the name as given: it is then written through the link, or refused, by the system.
_perma_block_real() {  # _perma_block_real <target-file>
  local f="$1" to n=0
  while [ -L "$f" ] && [ "$n" -lt 40 ]; do
    to="$(readlink "$f" 2>/dev/null)" || { f="$1"; break; }
    case "$to" in /*) f="$to" ;; *) f="$(dirname "$f")/$to" ;; esac
    n=$((n + 1))
  done
  if [ -L "$f" ] || { [ -e "$1" ] && ! [ "$f" -ef "$1" ]; }; then f="$1"; fi
  printf '%s\n' "$f"
}

# True when the target is no longer what $was holds: another program wrote it since it was read. cksum comes with
# the tools that the merge needs anyway; cmp does not, and a missing cmp read as a change. Where cksum cannot
# answer, both answers are empty, and nothing is taken for a change.
_perma_block_moved() {  # _perma_block_moved <target-file>
  if [ -z "$was" ]; then [ -f "$1" ]; else [ "$was" != "$1" ] && [ "$(cksum < "$was")" != "$(cksum < "$1")" ]; fi 2>/dev/null
}

# Make $my, the private file for the new text: beside the real file, so that it can be renamed onto it, or
# else beside the link. It gets the mode that the merge has always left: that of the file behind a link, and
# for a plain file the one that a new file gets here.
_perma_block_new() {  # _perma_block_new <target-file>; may set the caller's $real
  local mask; mask="$(umask)"
  [ -L "$1" ] && [ -e "$real" ] && mask=077
  my="$(_perma_block_private "$real" "$mask" || _perma_block_private "$1" "$mask")" || { my=""; return 1; }
  if [ -L "$1" ] && [ -w "$real" ] && ! cp -p "$was" "$my" 2>/dev/null; then
    real="$1"   # its mode cannot be copied, so the text goes through the link
  fi
  return 0
}

# Remove a private copy. cp -p gives it the file's ACL and, on macOS, its lock flag (Finder's "Locked"), so that
# nobody else can read it; either can refuse the removal, so then they go first.
_perma_block_drop() {  # _perma_block_drop <private file>
  rm -f "$1" 2>/dev/null || { chflags 0 "$1"; chmod 600 "$1"; chmod -N "$1"; rm -f "$1"; } 2>/dev/null
}

# Copy $was to <target>.perma-bak. A backup that is there is replaced by one rename, once the new one is whole: a
# full disk must not leave a part of it. It keeps its mode, as with a plain cp; where that cannot be copied, only you
# can read the new one. Returns 1 when there is no new backup, and 2 when the one that is there is write-protected
# and stays.
_perma_block_backup() {  # _perma_block_backup <target-file>
  local bak="$1.perma-bak" to new
  [ -d "$bak" ] && bak="$bak/${1##*/}"   # a folder there: one copy inside it, under the file's own name
  # A folder in that folder too (W25), or a named pipe, a device or a socket (W27): no place for a backup. A pipe
  # holds the copy for ever, and /dev/null takes it and keeps nothing. A link to a file that is not there yet passes.
  [ -e "$bak" ] && [ ! -f "$bak" ] && return 1
  if [ -f "$bak" ]; then
    [ -w "$bak" ] || { cp "$was" "$bak" && return 0; return 2; }
    to="$(_perma_block_real "$bak")"
    if new="$(_perma_block_private "$to" 077)"; then
      cp -p "$bak" "$new" 2>/dev/null || chmod 600 "$new" 2>/dev/null   # for the mode only (W25)
      if ! cp "$was" "$new" 2>/dev/null; then _perma_block_drop "$new"; return 1; fi
      [ ! -L "$to" ] && mv -f "$new" "$to" 2>/dev/null && return 0
      _perma_block_drop "$new"   # no rename here: written in place below, and there is room for it
    fi
    cp "$was" "$bak"
  else
    cp "$was" "$bak" || { [ -f "$bak" ] && [ ! -L "$bak" ] && rm -f "$bak"; return 1; }
  fi
}

_perma_block_unsaved() {  # _perma_block_unsaved <target-file>
  echo "  WARN — $1 exists but could not be backed up before merging into it. Left COMPLETELY UNTOUCHED. Investigate the permission/read issue, a full disk, or what stands at $1.perma-bak (a folder there can be in the way), then re-run install.sh."
}

_perma_block_unwritten() {  # _perma_block_unwritten <target-file>
  echo "  WARN — the new text of $1 could not be written (a folder that you cannot write to, or a full disk). $1 was left as it is. Fix that, then re-run install.sh."
}

# Put $my in place of the target, by one rename. Through a link the file that it points to is replaced, so
# the link stays a link and that file keeps its mode (review S-13: an owner who keeps CLAUDE.md as a link
# into a dotfiles folder lost the link, and the dotfiles copy stopped getting the block). Where that rename
# cannot be made (a folder that cannot be written, a system that refuses it), the text is written through
# the link, as before W24. That is not atomic; the backup taken before every in-place change covers it.
# A rename gives the name a new file, so another hard link to the old one keeps the old text.
_perma_block_put() {  # _perma_block_put <target-file> <the file it leads to>
  local dst="$1" real="$2"
  if [ ! -L "$dst" ]; then
    if [ -e "$dst" ] && [ ! -w "$dst" ]; then
      mv "$my" "$dst" && return 0   # write-protected: at a terminal, mv asks the owner first
    elif [ ! -d "$dst" ]; then
      mv -f "$my" "$dst" 2>/dev/null && return 0
    fi
    echo "  WARN — $dst could not be replaced, and was left as it is. Check that you can write to it, then re-run install.sh."
    return 1
  fi
  if [ "${my%/*}" = "${real%/*}" ] && [ ! -L "$real" ] && [ ! -d "$real" ] && { [ ! -e "$real" ] || [ -w "$real" ]; } \
     && mv -f "$my" "$real" 2>/dev/null; then
    return 0
  fi
  cat "$my" > "$dst" && return 0
  echo "  WARN — $dst is a link, and the file it points to could not be written. Check that the file's folder exists and that you can write to it, then re-run install.sh."
  # The file now has no Permanence block at all, so install.sh's final summary names it too.
  [ -n "${PERMA_ATTENTION_FILE:-}" ] && echo "$dst" >> "$PERMA_ATTENTION_FILE" 2>/dev/null
  return 1
}

_perma_block_merge() {  # _perma_block_merge <target-file> <block-source-file>
  local dst="$1" src="$2" my was tries=0 rc
  if [ ! -f "$src" ]; then
    echo "  WARN — block source file $src is missing; $dst was NOT touched. This usually means a stale/partial Permanence checkout — re-run runtime/update.sh or re-clone."
    return 1
  fi
  # Before anything opens it: a named pipe holds every reader and writer for ever, and /dev/null takes the text and
  # keeps nothing. -e follows a link, so a link to a file that is not there yet goes on (W27).
  if [ -e "$dst" ] && [ ! -f "$dst" ] && [ ! -d "$dst" ]; then
    echo "  WARN — $dst is neither a file nor a folder (a named pipe or a device, say, or a link to one), so the Permanence block cannot go into it. It was left as it is. Replace it with a plain file, or remove it, then re-run install.sh."
    [ -n "${PERMA_ATTENTION_FILE:-}" ] && echo "$dst" >> "$PERMA_ATTENTION_FILE" 2>/dev/null   # no block at all here
    return 1
  fi
  mkdir -p "$(dirname "$dst")"
  # Again when another program wrote the file meanwhile. An install of an earlier release empties the file
  # behind a link before it writes it: a copy taken in that moment holds a part of the owner's text.
  while [ "$tries" -lt 10 ]; do
    tries=$((tries + 1)) my="" was=""
    _perma_block_try "$dst" "$src"; rc=$?
    [ -n "$my" ] && _perma_block_drop "$my"
    [ -n "$was" ] && [ "$was" != "$dst" ] && _perma_block_drop "$was"
    [ "$rc" -eq 3 ] || return "$rc"
  done
  echo "  WARN — $dst was changed by another program each time the block was being merged into it. Left as that program wrote it. Re-run install.sh when the other program is done."
  return 1
}

# One try. Returns 0 (merged), 1 (not merged, after saying why) or 3 (the file changed meanwhile, and this
# try left it alone). Sets the caller's $my (the new text) and $was (what the target held, or "" for no file).
_perma_block_try() {  # _perma_block_try <target-file> <block-source-file>
  local dst="$1" src="$2" real begins ends begin_line end_line
  real="$(_perma_block_real "$dst")"
  if [ -f "$dst" ]; then
    # The owner's text is in this copy, so only the owner may read it until it has the file's own mode.
    was="$(_perma_block_private "$real" 077 || _perma_block_private "$dst" 077)"
    if [ -z "$was" ] || ! { cp -p "$dst" "$was" || cp "$dst" "$was"; } 2>/dev/null; then
      [ -n "$was" ] && _perma_block_drop "$was"
      was="$dst"   # no copy can be made: the steps below then stop at what they cannot read or write
    fi
  fi
  # An end marker with no begin is a mismatched pair too: with the block put above it, the file would hold
  # one begin and two ends, and every later merge would refuse it (review S-16).
  if [ -n "$was" ] && grep -q -e '<!-- perma:begin' -e '<!-- perma:end -->' "$was" 2>/dev/null; then
    begins=$(grep -c '<!-- perma:begin' "$was")
    ends=$(grep -c '<!-- perma:end -->' "$was")
    begin_line=$(grep -n '<!-- perma:begin' "$was" | head -1 | cut -d: -f1)
    end_line=$(grep -n '<!-- perma:end -->' "$was" | head -1 | cut -d: -f1)
    _perma_block_moved "$dst" && return 3
    # Require EXACTLY one begin and one end, not just equal counts — the splice below reacts to
    # every begin/end line it sees (a single boolean `skip` flag, not a counter), so two or more
    # pairs (even cleanly-separated, well-formed ones) duplicate the injected block, and
    # overlapping/nested pairs do too. Refuse anything but the single-pair case rather than trying
    # to validate nesting. Found by adversarial testing (Two-Pass review, 2026-09-14, Pass 2
    # Finding 10) — a mismatched-count-only check let a malformed overlapping pair through.
    if [ "$begins" -ne 1 ] || [ "$ends" -ne 1 ] || [ -z "$end_line" ] || [ "$end_line" -le "$begin_line" ]; then
      echo "  WARN — $dst has $begins perma:begin marker(s) and $ends perma:end marker(s); expected exactly one matched pair. Left COMPLETELY UNTOUCHED — writing here could delete real content or duplicate the injected block. Fix or remove the marker(s) by hand, then re-run install.sh."
      # A deliberate soft warning, never a wire failure (see claude-code/wire's header) — but
      # still real and easy to miss scrolling past a long install log, so surface it in
      # install.sh's own final summary too. PERMA_ATTENTION_FILE is exported by install.sh and
      # inherited by every binding's wire subprocess; harmless no-op if unset (e.g. this function
      # called standalone, outside install.sh).
      [ -n "${PERMA_ATTENTION_FILE:-}" ] && echo "$dst" >> "$PERMA_ATTENTION_FILE" 2>/dev/null
      return 1
    fi
    _perma_block_backup "$dst"
    if [ $? -eq 1 ]; then
      _perma_block_unsaved "$dst"
      return 1
    fi
    # The block's path reaches awk through the environment, not `-v`: awk reads backslashes in a
    # `-v` value as escapes, so a Windows path (D:\a\_temp\...) named a file that does not exist,
    # and the splice wrote an empty block with no markers (v1.13.1, found by CI on Windows).
    _perma_block_new "$dst" && PERMA_BLOCK_SRC="$src" awk '
      BEGIN {s = ENVIRON["PERMA_BLOCK_SRC"]}
      /<!-- perma:begin/ {while ((getline line < s) > 0) print line; close(s); skip=1; next}
      /<!-- perma:end -->/ {skip=0; next}
      !skip {print}' "$was" > "$my" 2>/dev/null || { _perma_block_unwritten "$dst"; return 1; }
  else
    # No marker of either kind: this only ever prepends content. If $dst doesn't exist yet (a fresh
    # install), there's nothing to lose. If it DOES exist, back it up first and fail closed on a
    # read failure instead of silently treating it as empty — `cat "$dst" 2>/dev/null || true`
    # used to swallow ANY read failure (a permission oddity, a transient I/O glitch, a same-second
    # race with a concurrent writer) as "the file was empty," discarding real content with no
    # backup and no recovery. Found by adversarial testing, not by reading the code (the comment
    # this replaced asserted "nothing here can lose data" and that assumption was false) — Two-Pass
    # review, 2026-09-14, Pass 2 CRITICAL finding.
    if [ -n "$was" ]; then
      _perma_block_moved "$dst" && return 3
      if ! _perma_block_backup "$dst" 2>/dev/null; then
        _perma_block_unsaved "$dst"
        return 1
      fi
      if ! _perma_block_new "$dst" || ! { cat "$src"; echo; cat "$was"; } > "$my" 2>/dev/null; then
        echo "  WARN — $dst exists but could not be read while merging into it. Left COMPLETELY UNTOUCHED (backup already saved to $dst.perma-bak). Investigate the read failure, then re-run install.sh."
        return 1
      fi
    else
      { _perma_block_new "$dst" && { cat "$src"; echo; } > "$my"; } 2>/dev/null || { _perma_block_unwritten "$dst"; return 1; }
    fi
  fi
  _perma_block_moved "$dst" && return 3
  _perma_block_put "$dst" "$real"
}
