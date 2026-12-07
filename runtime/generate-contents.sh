#!/bin/bash
# Regenerate Permanence's CONTENTS.md inventories.
#   generate-contents.sh            -> regenerate all stream inventories + the full-Permanence one
#   generate-contents.sh <stream>   -> regenerate one stream (path relative to ~/permanence) + the full one
# CONTENTS.md files are derived output: gitignored, rebuilt freely (also via .githooks/post-commit).
#
# PLAIN, NO LINKS — on purpose. VS Code's markdown preview sanitizes file:// links (renders them
# non-clickable), the chat panel mangles them, and relative links mis-resolve across workspaces.
# Clickable links never worked reliably. Navigation lives in the VS Code Explorer instead
# (add ~/permanence as a folder). These files are a *readable dated inventory*: what's in a stream and
# when each thing was last touched (newest first). You read them; you click files in the Explorer.

PERMA="${PERMA_DIR:-$HOME/permanence}"
cd "$PERMA" || exit 1
TS="$(date '+%Y-%m-%d %H:%M')"

# stat's flags differ entirely between BSD (macOS) and GNU (most Linux): `-f` means "format string" on
# BSD but "filesystem status" on GNU. Trying BSD first and falling back did not work on GNU: the BSD
# call printed a filesystem block instead of failing, and that block was used as the date (review
# S-21). So the flavour is chosen once, by whether `stat -c` works (GNU and BusyBox; BSD has no -c).
if stat -c '%Y' / >/dev/null 2>&1; then
  _perma_mtime_epoch() { stat -c '%Y' "$1" 2>/dev/null; }                          # <file> -> epoch seconds
  _perma_mtime_date()  { stat -c '%y' "$1" 2>/dev/null | cut -d' ' -f1; }           # <file> -> YYYY-MM-DD
else
  _perma_mtime_epoch() { stat -f '%m' "$1" 2>/dev/null; }
  _perma_mtime_date()  { stat -f '%Sm' -t '%Y-%m-%d' "$1" 2>/dev/null; }
fi

stream_index() {  # $1 = stream dir (relative to Permanence root) — list newest-first by mtime
  local dir="$1"
  {
    printf '# Contents — %s\n\n' "$dir"
    printf '> Generated %s by runtime/generate-contents.sh — derived, gitignored, do not edit.\n' "$TS"
    printf '> Dated inventory (newest first). **Navigate by clicking files in the VS Code Explorer** (add `~/permanence` as a folder); this file is the at-a-glance "what is here + when".\n\n'
    find "$dir" \( -name .git -o -name .consolidation -o -name node_modules \) -prune -o \
      -type f ! -name 'CONTENTS.md' ! -name '.DS_Store' ! -name '.perma-lock' -print 2>/dev/null \
      | while IFS= read -r f; do
          rel="${f#"$dir"/}"; [ "$rel" = "$f" ] && rel="$f"
          printf '%s\t%s\t%s\n' "$(_perma_mtime_epoch "$f")" "$(_perma_mtime_date "$f")" "$rel"
        done | sort -rn | while IFS=$'\t' read -r _ d rel; do
          printf -- '- %s — %s\n' "$rel" "$d"
        done
  } > "$dir/CONTENTS.md"
}

full_index() {  # whole Permanence, grouped by folder, alphabetical
  {
    printf '# Contents — full Permanence\n\n'
    printf '> Generated %s by runtime/generate-contents.sh — derived, gitignored, do not edit.\n' "$TS"
    printf '> Dated inventory. **Navigate via the VS Code Explorer** (add `~/permanence` as a folder).\n\n'
    printf '## Root\n'
    find . -maxdepth 1 -type f ! -name 'CONTENTS.md' ! -name '.DS_Store' ! -name '.perma-lock' -print | sed 's|^\./||' | sort \
      | while IFS= read -r f; do printf -- '- %s — %s\n' "$f" "$(_perma_mtime_date "$f")"; done
    # Piped into a while-read, not `for d in $(...)`: the old unquoted command substitution
    # word-split on any space in a stream directory name, truncating it before it ever reached
    # `find "$d"`. Same fix pattern already used for the Root listing two lines above.
    find . \( -name .git -o -name .consolidation \) -prune -o -maxdepth 2 -mindepth 1 -type d -print | sed 's|^\./||' | sort \
      | while IFS= read -r d; do
          case "$d" in (.git*|.consolidation*|runtime/*) continue;; esac
          [ -z "$(find "$d" -maxdepth 1 -type f ! -name 'CONTENTS.md' ! -name '.DS_Store' | head -1)" ] && continue
          printf '\n## %s\n' "$d"
          find "$d" -maxdepth 1 -type f ! -name 'CONTENTS.md' ! -name '.DS_Store' -print | sort \
            | while IFS= read -r f; do printf -- '- %s — %s\n' "$f" "$(_perma_mtime_date "$f")"; done
        done
  } > "CONTENTS.md"
}

if [ -n "$1" ] && [ "$1" != "--quiet" ]; then
  [ -d "$1" ] && stream_index "$1"
else
  # Every stream from the one list (runtime/list-streams.sh), perma-meta's folder (_meta) included.
  PERMA_DIR="$PERMA" bash "$PERMA/runtime/list-streams.sh" | cut -f2 | while IFS= read -r s; do
    [ -d "$s" ] && stream_index "$s"
  done
fi
full_index
[ "$1" = "--quiet" ] || [ "$2" = "--quiet" ] || echo "CONTENTS.md regenerated (plain inventory; streams + full)."
exit 0
