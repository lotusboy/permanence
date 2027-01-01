#!/usr/bin/env bash
# update.sh — the mechanical engine behind /perma-upgrade: tag-aware dry-run diff + conflict
# detection, then (only with --apply) refresh Permanence's MACHINERY from the template repo.
# Leaves your personal streams + registry + notes untouched, unless a stream is in one of the
# machinery folders (see below).
#
# ONE-TIME SETUP: put your template git URL in ~/permanence/runtime/.update-source (already
# pre-filled if you cloned the public template) — or export PERMA_UPDATE_SOURCE.
#
# Usage:
#   update.sh              # dry-run (default): show what would change; no file of yours changes
#   update.sh --apply      # fetch + apply the non-conflicted machinery changes, commit, bump VERSION
#
# What a dry run writes: nothing in your files and no commit of yours, but these things in your
# Permanence's own git repository, as --apply does too:
#   - the remote named _machinery: added, or pointed at your update source;
#   - that remote's push address, set to a dead value so your notes can never be pushed there;
#   - what the fetch brings: the template's commits, the ref of the branch it fetched
#     (_machinery/main, by default), and the template's tags. A tag of yours with the same name as one
#     of them is replaced.
#
# What --apply can change, besides that:
#   - the machinery paths: runtime/, .githooks/, templates/, docs/, design/, SPEC.md, README.md,
#     QUICKSTART.md and CHANGELOG.md. A stream in one of these folders (docs or design/website, say)
#     is treated as machinery too, so keep a stream in another folder;
#   - _meta/VERSION and _meta/UPGRADE-HELD (see below);
#   - .gitignore, where install.sh adds the lines the machinery needs;
#   - what runtime/install.sh sets up: --apply runs it, and it wires the hooks, the commands and the
#     nightly job on this machine, outside this folder too (~/.claude, for one).
# This script itself never touches your other folders, _meta/REGISTRY.md, or gitignored runtime state
# (logs, search index).
#
# A clean apply is committed to your Permanence's own
# git history (so it's revertable) and updates _meta/VERSION. An apply that holds files back for review
# leaves _meta/VERSION as it is and writes _meta/UPGRADE-HELD, its record of what it delivered and what
# it held, in the same commit; the record goes when nothing is held any more.
#
# Conflict detection: a machinery file is flagged, not overwritten, if YOUR history has touched it
# since the version recorded in _meta/VERSION — i.e. you customized it. /perma-upgrade negotiates
# those; this script only ever applies the clean paths.
#
# Migration notes (CHANGELOG.md sections that may need stream-content changes, not just machinery)
# are deliberately NOT parsed here — reading and proposing those against your actual streams needs
# judgment, which is /perma-upgrade's job, not this script's.
set -uo pipefail
# Every git call below runs through this function: git -C "$PERMA" <subcommand> .... The script reads
# what git prints, and git prints by the owner's settings. So the settings found to change a reading are
# fixed here (W8), for the three kinds of call whose reading they change: the log, the list of tags, and
# the list of changed files. One of git's own defaults broke that list too: core.quotePath puts a name
# that is not ASCII in quotes. (That list is read with -z since W9, so git quotes no name in it now.)
# Only those three, because git hands what -c sets on to every hook it runs, and an owner's hook must read
# the repository as it always did (review of W8, F1). None of the three runs a hook. commit, checkout,
# restore, add, rm, fetch and a diff of the working tree can. A new call that reads names, a log or a list
# needs its own look here.
git() {
  case "${3:-} ${4:-}" in
    "log "* | "tag "* | "diff --no-renames")
      command git -c log.showSignature=false -c log.showRoot=true -c grep.patternType=basic \
        -c i18n.logOutputEncoding=UTF-8 -c core.quotePath=false -c column.tag=never "$@" ;;
    *) command git "$@" ;;
  esac
}
PERMA="${PERMA_DIR:-$HOME/permanence}"
BRANCH="${PERMA_UPDATE_BRANCH:-main}"
SRC="${PERMA_UPDATE_SOURCE:-$(tr -d '[:space:]' < "$PERMA/runtime/.update-source" 2>/dev/null)}"
MODE="dry-run"
[ "${1:-}" = "--apply" ] && MODE="apply"

[ -n "$SRC" ] || { echo "No update source set. Put your template git URL in $PERMA/runtime/.update-source (or export PERMA_UPDATE_SOURCE)."; exit 1; }
git -C "$PERMA" rev-parse --git-dir >/dev/null 2>&1 || { echo "$PERMA is not a git repo."; exit 1; }

# docs/ joined in v1.7.1: shipped commands and scripts point at docs/ (docs/TOOL-SUPPORT.md, for
# one), and without it an upgraded install never received them.
PATHS=(runtime .githooks templates docs SPEC.md README.md QUICKSTART.md CHANGELOG.md design)   # machinery + the template's own planning docs
# Refuse over uncommitted changes to the MACHINERY only. An open edit in one of the owner's streams
# (a working board, a log) is the normal state of a Permanence in use and is none of this script's
# business: it stages and commits only the paths above. Anything already STAGED, anywhere, still
# stops it, because the commit below would sweep it in.
if [ "$MODE" = "apply" ]; then
  if ! git -C "$PERMA" diff --cached --quiet; then
    echo "Your Permanence has staged changes — commit or unstage them first, then re-run --apply (the upgrade's own commit would otherwise include them)."
    exit 1
  fi
  if ! git -C "$PERMA" diff --quiet -- "${PATHS[@]}"; then
    echo "Your Permanence has uncommitted changes to its machinery — commit or stash them first, then re-run --apply (so the machinery update lands cleanly):"
    git -C "$PERMA" diff --name-only -- "${PATHS[@]}" | sed 's/^/  /'
    exit 1
  fi
fi
# 2>/dev/null must come before the < redirect: bash reports a missing input file's "No such file
# or directory" to whatever stderr is in effect at the moment the < redirect is processed, in
# left-to-right order — with 2>/dev/null written after it (the original order here), that report
# already escaped to the real terminal/log before the suppression took effect. Verified
# empirically, not just reasoned about. Found by adversarial review, 2026-09-28
# (.claude/axis/runs/2026-09-28-v1.5.0-update-sh-review) — pre-existing since before v1.5.0, out of that
# PR's own diff, fixed here anyway since it's the same file and the same review pass.
CURRENT=$(tr -d '[:space:]' 2>/dev/null < "$PERMA/_meta/VERSION" || echo "")
[ -n "$CURRENT" ] || CURRENT="unknown"

listed() {  # listed <path> <a list's paths>...: true when the path is one of them, whatever its name holds
  local want="$1" p
  shift
  for p in "$@"; do [ "$p" = "$want" ] && return 0; done
  return 1
}

# A failure must stop the run and say so; it must never be followed by a success line (review
# 2026-12-04, S-3 and S-5). Before v1.17.5 a failed checkout was hidden by `|| true`: install.sh ran,
# _meta/VERSION named the new release, and every file that never arrived was then listed as "yours"
# for good. A failed commit was not tested at all: the run printed "✅ ... committed" and exited 0.
stop_before_install() {  # stop_before_install <what failed> <git's message>
  printf '%s\n' "$2" >&2
  echo "❌ Upgrade stopped: git could not $1 (git's message is above)." >&2
  echo "   install.sh did not run, _meta/VERSION was not changed, and nothing was committed." >&2
  # git may have written some files before it failed. This run started with nothing staged and no
  # uncommitted machinery edit (the guard at the top), so every machinery file that now differs
  # from HEAD, staged or not, was changed by this run: put them back, so the next run starts clean.
  # --no-renames: git otherwise leaves the old name of a renamed file out of the list.
  local f written files=()
  while IFS= read -r -d '' f; do files+=("$f"); done < <( {
    git -C "$PERMA" diff -z --no-renames --name-only HEAD -- "${PATHS[@]}" "$HELD_RECORD"
    git -C "$PERMA" diff -z --no-renames --cached --name-only -- "${PATHS[@]}" "$HELD_RECORD"
  } 2>/dev/null | sort -zu)
  # File by file. A working copy that matches the index was written by git (or removed by git rm):
  # take it back to HEAD, or delete it when HEAD has no such file (git added it). One that does not
  # match was never written: only the index changed, so unstaging is all it needs, and the file on
  # disk (yours, or the old copy) is left alone. A file of yours that already held the release's text
  # (SAME_FILES, below) matches the index too, so it is asked about first, and only unstaged. When git
  # failed while writing that very file, it is already gone, and nothing here brings it back.
  local undone=0 stuck=()
  [ "${#files[@]}" -gt 0 ] && for f in "${files[@]}"; do
    written=0
    git -C "$PERMA" diff --quiet -- "$f" 2>/dev/null && written=1
    if git -C "$PERMA" restore --source=HEAD --staged -- "$f" 2>/dev/null; then
      listed "$f" "${SAME_FILES[@]:-}" && continue
      if [ "$written" = 0 ]; then :
      elif git -C "$PERMA" cat-file -e "HEAD:$f" 2>/dev/null; then
        git -C "$PERMA" restore --source=HEAD --worktree -- "$f" 2>/dev/null || { stuck+=("$f"); continue; }
      else
        rm -f -- "$PERMA/$f" || { stuck+=("$f"); continue; }
      fi
      undone=$((undone + 1))
    else
      stuck+=("$f")
    fi
  done
  [ "$undone" -gt 0 ] && echo "   The $undone file(s) git had already changed were put back as they were." >&2
  if [ "${#stuck[@]}" -gt 0 ]; then
    echo "   ${#stuck[@]} file(s) git changed could not be put back; git -C \"$PERMA\" status shows them:" >&2
    printf '     %s\n' "${stuck[@]}" >&2
  fi
  echo "   Fix the cause (often a stale $PERMA/.git/index.lock left by a git process that was stopped), then run --apply again." >&2
  exit 1
}
commit_or_stop() {  # commit_or_stop <message>
  local err
  if ! err=$(git -C "$PERMA" commit -q -m "$1" 2>&1); then
    printf '%s\n' "$err" >&2
    echo "❌ Upgrade not committed: git commit failed (git's message is above)." >&2
    echo "   The upgrade's changes are staged in $PERMA, not committed. Fix the cause, then commit them:" >&2
    echo "   git -C \"$PERMA\" commit -m \"$1\"" >&2
    echo "   and run --apply again to check that nothing is left." >&2
    exit 1
  fi
}

# install.sh's own status (review S-16). It used to go unread: an install that printed
# "done, WITH FAILURES" was followed here by a plain "✅". The upgrade's commit still goes ahead (the
# release's files are in place and belong together); the failure is reported after it, and this
# script then exits 1.
INSTALL_RC=0
run_install() {
  bash "$PERMA/runtime/install.sh" || INSTALL_RC=$?
}
report_install() {  # returns 1 after explaining, when install.sh reported a failure
  [ "$INSTALL_RC" -eq 0 ] && return 0
  echo ""
  echo "⚠️  install.sh reported a failure (exit $INSTALL_RC): see its lines marked FAILED above. The upgrade itself"
  echo "   is committed. Fix the cause, then re-run $PERMA/runtime/install.sh (safe to re-run any time)."
  return 1
}

stop_uncommitted() {  # stop_uncommitted <what failed> <the message>
  local paths=("${PATHS[@]}" _meta/VERSION) new_version=""
  # .gitignore, when install.sh may have added lines to it and no edit of yours was open in it.
  [ "${IGNORE_WAS_CLEAN:-0}" = 1 ] && paths+=(.gitignore)
  # _meta/VERSION, when this run wrote it and git does not know the file: add -u passes over it.
  [ -z "$(git -C "$PERMA" ls-files -- _meta/VERSION)" ] \
    && [ "$(cat "$PERMA/_meta/VERSION" 2>/dev/null)" = "${LATEST_TAG:-$TARGET}" ] && new_version=1
  printf '%s\n' "$2" >&2
  echo "❌ Upgrade not committed: $1 failed (the message is above)." >&2
  if [ -z "$new_version" ] && git -C "$PERMA" diff --quiet HEAD -- "${paths[@]}"; then
    # Only the record was to be written. The earlier one stays in force: it still says what is in place.
    echo "   There is nothing of this upgrade's to commit. Fix the cause, then run --apply again." >&2
    exit 1
  fi
  echo "   What this upgrade changed is in place in $PERMA but not committed. Fix the cause." >&2
  # Never a command that takes files git does not know (add -A), or changes nobody staged (commit -a):
  # those can be yours. One path at a time: see the loop over PATHS near the end.
  echo "   Then stage the machinery paths and _meta/VERSION (an error about a path you do not have does no harm):" >&2
  echo "   for p in ${paths[*]}; do git -C \"$PERMA\" add -u -- \"\$p\"; done" >&2
  [ -n "$new_version" ] && echo "   git -C \"$PERMA\" add -f -- _meta/VERSION" >&2
  # Everything staged, never a list of paths: the removal of the earlier record is staged too, and an
  # owner who left it out kept that record in force beside the new files (review of W7, F15).
  echo "   Then commit everything that is staged (all of it is this upgrade's):" >&2
  echo "   git -C \"$PERMA\" commit -m \"perma-upgrade: the release's files, committed by hand\"" >&2
  echo "   and run --apply again to check that nothing is left." >&2
  exit 1
}
add_or_stop() {  # add_or_stop <git add arguments>...
  local err
  err=$(git -C "$PERMA" add "$@" 2>&1) || stop_uncommitted "git add" "$err"
}

HELD_RECORD="_meta/UPGRADE-HELD"   # what an upgrade that held files back leaves (see RECORD, below)
drop_record() {  # take the record out of the next commit; false, with git's message, when that fails
  git -C "$PERMA" rm -q -f --ignore-unmatch -- "$HELD_RECORD" 2>&1
}

echo "fetching from $SRC ($BRANCH) ..."
# Explicit if/else, not `get-url && set-url || add`: that chain falls through to `add` (which then
# fails — "remote already exists") whenever the remote exists but set-url itself fails for an
# external reason (a git config lock, a malformed URL) — not just when the remote is genuinely absent.
if git -C "$PERMA" remote get-url _machinery >/dev/null 2>&1; then
  git -C "$PERMA" remote set-url _machinery "$SRC"
else
  git -C "$PERMA" remote add _machinery "$SRC"
fi
# _machinery is for FETCHING releases only. This repository holds the owner's private notes, and an
# owner who also has write access to the template (its author, or a fork's owner) could publish
# every stream with one mistaken `git push _machinery`. So its push address is a dead value. It is
# set on every run, and it never affects fetching. An owner who really wants to push there can
# set the address back by hand.
git -C "$PERMA" remote set-url --push _machinery DISABLED-private-notes-never-push 2>/dev/null || true
# --force on the tags: _machinery is single-purpose (only ever used to check for updates), so its
# tags are always authoritative here — nothing in this install relies on a *local* tag under one of
# these names (_meta/VERSION is the real version record). Without --force, a fetch fails outright,
# with a generic "check the URL/access" message, if a local tag of the same name ever points at a
# different commit than upstream's — which reads as a network/auth problem but is neither: it can
# happen after any source-side history rewrite (rebase, filter-repo, a force-pushed tag), or just an
# old install that tagged something locally before ever pulling upstream's tags.
git -C "$PERMA" fetch -q --force --tags _machinery "$BRANCH" || { echo "Fetch failed — check the URL/branch and your access to the repo."; exit 1; }

# The next two reads decide what is delivered and which version is recorded. When git cannot give the
# list, an empty answer would read as "no release" or "nothing changed", so the run stops (W9).
stop_unread() {  # stop_unread <what failed>: git's own message is already printed
  echo "❌ Upgrade stopped: git could not $1 (git's message is above)." >&2
  echo "   _meta/VERSION was not changed. Fix the cause, then run this again." >&2
  exit 1
}
TAGS=$(git -C "$PERMA" tag --merged FETCH_HEAD --sort=-v:refname) || stop_unread "list the releases"
LATEST_TAG="${TAGS%%$'\n'*}"
# With no tag, the target is the fetched commit's id, never the name FETCH_HEAD: that name is recorded
# as the version below, and on the next run it would mean whatever had just been fetched, so the
# recorded version and the target would be one commit (review 2026-12-04, S-23).
TARGET="${LATEST_TAG:-$(git -C "$PERMA" rev-parse FETCH_HEAD)}"
echo "installed: $CURRENT  →  latest: ${LATEST_TAG:-"(untagged, using $BRANCH HEAD, ${TARGET:0:12})"}"

# --no-renames: a rename line has TWO tab-separated paths ("R100<TAB>old<TAB>new"), which the
# loop below took as one path containing a tab. Checkout of that path failed
# silently (`|| true`), so upstream's templates/*.md -> *.template.md rename never landed and nothing
# said so. Without rename detection it arrives as D old + A new, and each half is handled normally.
# -z: without it git puts a name that holds a double quote, a backslash, a tab or a line break in quotes,
# and the quoted name is no file's name. Each status and each path is then an item of its own, and git's
# exit status is sent as the last item, where a status would stand. No such item means it failed too.
CHANGED=()   # one "<status><TAB><path>" each
read_rc=1
while IFS= read -r -d '' status; do
  case "$status" in rc=*) read_rc="${status#rc=}"; break ;; esac
  IFS= read -r -d '' path
  CHANGED+=("$status"$'\t'"$path")
done < <(git -C "$PERMA" diff --no-renames -z --name-status HEAD "$TARGET" -- "${PATHS[@]}"; printf 'rc=%s\0' "$?")
[ "$read_rc" = 0 ] || stop_unread "list the files this release changes"

# Deliberately no early-exit on CURRENT == LATEST_TAG alone — that string comparison is exactly
# what let the tracked-path bug this file's own history records go undetected: _meta/VERSION can
# claim the target while real content for a newly-tracked path still hasn't landed. Confirm
# against the actual diff instead, every time; it's a cheap local git operation once already
# fetched, not worth trusting a cached string to skip.
if [ "${#CHANGED[@]}" -eq 0 ]; then
  echo ""
  # Every tracked file already matches the release, but the recorded version may still be behind.
  # That is the state after a release whose changes all landed in the pass that updated update.sh
  # itself: that pass commits them, restarts this script, and the restart finds nothing left to
  # do. Before v1.10.0 it stopped here without recording the version, so every later run printed
  # "installed: <old> -> latest: <new>" beside "Already up to date", for good. The content check
  # just above is the evidence, so recording the version here claims nothing that is not true.
  if [ -n "${LATEST_TAG:-}" ] && [ "$CURRENT" != "$LATEST_TAG" ]; then
    if [ "$MODE" = "apply" ]; then
      # The files are new even though this pass fetched none of them: the pass that did has not
      # run install.sh yet (it restarts before reaching it), so commands, agents and hooks are
      # still the old ones until it runs here.
      echo "re-running install.sh (re-wires hooks + commands) ..."
      IGNORE_WAS_CLEAN=0
      git -C "$PERMA" diff --quiet -- .gitignore 2>/dev/null && IGNORE_WAS_CLEAN=1
      run_install
      if [ "$IGNORE_WAS_CLEAN" = 1 ] && ! git -C "$PERMA" diff --quiet -- .gitignore 2>/dev/null; then
        add_or_stop -- .gitignore
      fi
      printf '%s' "$LATEST_TAG" > "$PERMA/_meta/VERSION"
      add_or_stop -- _meta/VERSION
      err=$(drop_record) || stop_uncommitted "removing $HELD_RECORD" "$err"
      if ! git -C "$PERMA" diff --cached --quiet; then
        commit_or_stop "perma-upgrade: machinery already matches $LATEST_TAG; version recorded ($SRC)"
      fi
      if [ "$INSTALL_RC" -eq 0 ]; then
        echo "✅ Machinery matches $LATEST_TAG; version recorded. Start a fresh session so the new hooks load."
      else
        echo "Machinery matches $LATEST_TAG and the version is recorded, but install.sh failed — see below."
      fi
      report_install || exit 1
    else
      echo "Machinery already matches $LATEST_TAG, but the recorded version is $CURRENT. Re-run with --apply to record it."
    fi
    exit 0
  fi
  echo "Already up to date."
  exit 0
fi

echo ""
echo "Changed machinery files (HEAD..$TARGET):"
printf '  %s\n' "${CHANGED[@]}"

# Individual changed files — everything below works file-by-file from here on, not by the
# top-level PATHS entry a file happens to live under. The old design skipped an entire directory
# (e.g. all of runtime/, every one of its ~20 scripts) from being applied just because ONE file in
# it conflicted; per-file tracking means only the actually-conflicting files are held back.
#
# Deletions (status D — the template no longer ships this path) are tracked separately from the
# CHANGED_FILES conflict detection below, but a customized path that the template deletes or
# renames away IS routed into CONFLICTS (see the check inside the loop) rather than applied blind
# — the same "you changed it, so it needs review" rule every other bucket in this file already
# follows. Only a deletion of a path you never touched applies automatically.
# "You changed it" means you changed its CONTENT (v1.13.2). Comparing blobs, not `git diff`, means a
# file whose only local difference is the executable bit does not count as a customisation. Before
# v1.13.2, an upgrade run by v1.13.0's update.sh or earlier marked runtime/lib/*.sh executable on its
# first pass; the restarted script then held those files back as "customized locally", and the
# version never advanced. Nobody customises a file by changing its mode alone.
# Callers verify <ref-a> exists first: if both lookups failed, the two empty results would compare
# equal and read as "not changed".
content_differs() {  # content_differs <ref-a> <ref-b> <path>: true when the path's content differs
  [ "$(git -C "$PERMA" rev-parse -q --verify "$1:$3" 2>/dev/null)" != "$(git -C "$PERMA" rev-parse -q --verify "$2:$3" 2>/dev/null)" ]
}

# What the last upgrade delivered, when it held files back. The recorded version then stays where it
# was, so it cannot say what is in place here. Without this record, the next release that touched a
# delivered file held it as "customized locally" (review 2026-12-24, S-2). Comparing with the text of
# every later release is no answer: a text you went back to, or wrote yourself, can equal one of them
# (review of W7, F1). One tab-separated line each, committed with the upgrade it describes:
#   recorded  <version>          the recorded version it was made under
#   delivered <version>          the release it delivered: what every path not named below is based on
#   held      <version> <path>   held back for review: your copy is still based on this version
#   removed   <version> <path>   an upgrade removed it, with this version
# A file of its own, not lines in _meta/VERSION: an older update.sh reads that whole file as one
# version. With no record, or one that is not trusted, the recorded version decides, as it always did.
# That mostly asks you about more files, but not always, so distrust is not simply the safe side. It asks
# about fewer in two cases: a file you put back to the recorded version's copy reads as untouched, and is
# updated or removed unlisted; and a file that a held upgrade added and you removed reads as new, and
# comes back unlisted. The record is trusted only as this script left it, and only while it says what is
# in place:
#   - the commit that last touched it is this script's own, by its subject. That alone proves little (you
#     can write one), so it only ever adds a reason to distrust: what you removed is judged by the
#     commits that touched the file, below, and "Take theirs" may be amended into that commit;
#   - it was made under the present recorded version, and names a release this clone has;
#   - no older update.sh, which does not know the record, delivered files since. Its commits say "left
#     for review", or "refreshed (update.sh itself changed"; this script's are worded otherwise.
# Any run that puts files in place takes the record out in the same step, before it commits anything. So
# a run that stops half-way leaves no record, and the last step writes a new one. The second pass after a
# change of this script gets the earlier record's commit from the first (_PERMA_UPDATE_RECORD_COMMIT).
RECORD_COMMIT="${_PERMA_UPDATE_RECORD_COMMIT-$(git -C "$PERMA" log -1 --format=%H HEAD -- "$HELD_RECORD")}"
RECORD=""
case "$(git -C "$PERMA" log -1 --format=%s "${RECORD_COMMIT:-HEAD}")" in
  "perma-upgrade: "*" file(s) held for review ("*)
    [ -n "$RECORD_COMMIT" ] && RECORD=$(git -C "$PERMA" cat-file blob "$RECORD_COMMIT:$HELD_RECORD" 2>/dev/null) ;;
esac
in_record() {  # in_record <kind> [<path>]: print the version on that line; false when there is none
  local kind version path
  while IFS=$'\t' read -r kind version path; do
    [ "$kind" = "$1" ] && [ "$path" = "${2:-}" ] && { printf '%s' "$version"; return 0; }
  done <<< "$RECORD"
  return 1
}
is_version() {  # is_version <ref>: true when it names a commit this clone has
  git -C "$PERMA" rev-parse -q --verify "$1^{commit}" >/dev/null 2>&1
}
DELIVERED=$(in_record delivered)
if [ "$(in_record recorded)" != "$CURRENT" ] || ! is_version "$CURRENT" || ! is_version "$DELIVERED" \
   || [ -n "$(git -C "$PERMA" log -1 --format=%H --grep='^perma-upgrade: partial .* left for review' \
         --grep='^perma-upgrade: machinery refreshed (update.sh itself changed' "$RECORD_COMMIT..HEAD")" ]; then
  RECORD=""
  DELIVERED=""
fi
based_on() {  # based_on <path>: print the version last delivered here for the path
  local version
  # A held file that now has the delivered release's content is no longer held: you took theirs.
  if version=$(in_record held "$1") && content_differs "$DELIVERED" HEAD "$1"; then
    printf '%s' "$version"
  else
    printf '%s' "${DELIVERED:-$CURRENT}"
  fi
}
touched_since_removal() {  # touched_since_removal <path>: for a path on a removed line
  # From the commit that first recorded the removal, not from the one that last touched the record: a
  # later commit on the record must not hide what you did to the file in between.
  local line since
  line=$(printf 'removed\t%s\t%s' "$(in_record removed "$1")" "$1")
  since=$(git -C "$PERMA" log --format=%H -S"$line" "$RECORD_COMMIT" -- "$HELD_RECORD" | tail -1)
  # --full-history: git otherwise leaves out what a merge undid.
  [ -z "$since" ] || [ -n "$(git -C "$PERMA" log -1 --full-history --format=%H "$since..HEAD" -- "$1")" ]
}
owner_changed() {  # owner_changed <path>: true when your copy is not the one last delivered here
  content_differs "$(based_on "$1")" HEAD "$1" && return 0
  # Your copy is the one delivered. One case is left, and only with a record: neither has the path. If
  # an upgrade removed it, it is your change only when you have touched it since. If none did, it is
  # your removal when the recorded version had it; otherwise the path is simply new.
  [ -n "$DELIVERED" ] || return 1
  git -C "$PERMA" cat-file -e "HEAD:$1" 2>/dev/null && return 1
  if in_record removed "$1" >/dev/null; then
    touched_since_removal "$1"
  else
    git -C "$PERMA" cat-file -e "$CURRENT:$1" 2>/dev/null
  fi
}
write_record() {  # after an upgrade that held files back; reads the record before it
  local kind version path text err
  text=$(
    printf 'recorded\t%s\ndelivered\t%s\n' "$CURRENT" "$TARGET"
    for path in "${CONFLICTS[@]}"; do
      printf 'held\t%s\t%s\n' "$(based_on "$path")" "$path"
    done
    # shortcut: a file removed in the pass that also updates this script is not listed, so if a later
    # release brings it back it is held for review once; list it when a release does that.
    for path in "${DELETED_FILES[@]:-}"; do
      [ -n "$path" ] && printf 'removed\t%s\t%s\n' "$TARGET" "$path"
    done
    while IFS=$'\t' read -r kind version path; do
      [ "$kind" = "removed" ] || continue
      git -C "$PERMA" cat-file -e "$TARGET:$path" 2>/dev/null && continue
      touched_since_removal "$path" || printf 'removed\t%s\t%s\n' "$version" "$path"
    done <<< "$RECORD"
  )
  err=$( { printf '%s\n' "$text" > "$PERMA/$HELD_RECORD"; } 2>&1) || stop_uncommitted "writing $HELD_RECORD" "$err"
  add_or_stop -f -- "$HELD_RECORD"   # -f: your .gitignore may cover _meta/
}

CHANGED_FILES=()
DELETED_FILES=()
KEPT_FILES=()
CONFLICTS=()
for entry in "${CHANGED[@]}"; do
  status="${entry%%$'\t'*}"
  path="${entry#*$'\t'}"
  if [ "$status" = "D" ]; then
    # HEAD..TARGET shows a path as "D" whenever HEAD has it and TARGET does not — which is true both
    # when the template removed it AND when you added it yourself. Only the first is a deletion. A
    # path counts as template-deleted only if your copy is the one last delivered (owner_changed,
    # above), or if the template shipped the path at your recorded version ($CURRENT). Anything else is
    # yours, and is kept. (HEAD always has the path here, so with no usable $CURRENT it reads as changed.)
    # Found 23 September 2026: a v1.2.1 -> v1.4.0 dry run would have deleted 8 files the owner had
    # added (a personal role file, a set of scripts) although the template deleted nothing in that range.
    if ! owner_changed "$path"; then
      DELETED_FILES+=("$path")
    elif [ "$CURRENT" != "unknown" ] && git -C "$PERMA" cat-file -e "$CURRENT:$path" 2>/dev/null; then
      # The template shipped this path at your recorded version and no longer does — a genuine
      # deletion (or rename-away) candidate. But YOU changed this path, so applying that
      # unconditionally would silently destroy your edit — no flag, no warning — exactly the
      # case a modified-but-not-deleted file is already protected from below. Route it to
      # CONFLICTS instead. Found by adversarial review, 2026-09-28
      # (.claude/axis/runs/2026-09-28-v1.5.0-update-sh-review), live-reproduced twice: a template deletion
      # and a template rename-away of a file the owner had customised were both previously applied
      # silently.
      CONFLICTS+=("$path")
    else
      KEPT_FILES+=("$path")
    fi
  else
    CHANGED_FILES+=("$path")
  fi
done

if [ "${#KEPT_FILES[@]}" -gt 0 ]; then
  echo ""
  echo "🛡  ${#KEPT_FILES[@]} file(s) you added are not in the template and will be KEPT, not deleted:"
  printf '  %s\n' "${KEPT_FILES[@]}"
fi

# --- conflict detection: three buckets, decided per file ---
# "You changed it" is owner_changed, above: against the version last delivered here for the file.
# "The template changed it" is against your recorded version.
#   you changed it, the template changed it   -> CONFLICTS  (negotiated in /perma-upgrade)
#   you changed it, the template did NOT      -> YOURS      (left exactly as it is; nothing to decide)
#   the template changed it, you did NOT      -> applied
# Before v1.5.0 the middle case was flagged as a conflict: every customised file was reported as
# "needs review" on every run, even when already up to date, so real conflicts hid among permanent
# false ones. It must NOT simply fall through to "applied" either — that would overwrite your
# customisation with a template version that has not changed. Hence its own bucket.
# CONFLICTS is declared and possibly already populated above (customized deletions/renames) —
# not re-initialized here, so those entries survive.
YOURS_FILES=()
if [ "$CURRENT" != "unknown" ] && git -C "$PERMA" rev-parse -q --verify "$CURRENT" >/dev/null 2>&1; then
  for path in "${CHANGED_FILES[@]:-}"; do
    [ -n "$path" ] || continue
    # A whole top-level folder that does not exist here was never delivered, not removed by you:
    # an install made before upgrades tracked that folder (docs/, until v1.7.1) has no way to have
    # received it. Its files are plain additions. Without this they read as "you removed it" and
    # were left out for ever, with the version still advancing.
    top="${path%%/*}"
    if [ "$top" != "$path" ] && [ ! -e "$PERMA/$top" ]; then
      continue
    fi
    # Already the release's content (an earlier pass delivered it): nothing to decide. Applying it
    # changes no content and gives the file the release's mode.
    content_differs HEAD "$TARGET" "$path" || continue
    if owner_changed "$path"; then
      if ! content_differs "$CURRENT" "$TARGET" "$path"; then
        YOURS_FILES+=("$path")
      else
        CONFLICTS+=("$path")
      fi
    fi
  done
else
  # No usable recorded version, so there is no way to tell "you customized this" from "the
  # template changed this" — treat every changed file as needing review rather than applying
  # anything blind. SPEC.md's guarantee is "negotiated per file, never silently overwritten";
  # failing open here (apply everything, since nothing LOOKS conflicted) would break that
  # guarantee the moment VERSION goes missing or points at a commit this clone doesn't have.
  if [ "$CURRENT" = "unknown" ]; then
    echo "  (note: no recorded version — treating all ${#CHANGED_FILES[@]} changed file(s) as needing review, not applying any blind)"
  else
    echo "  (note: recorded version $CURRENT isn't a known ref here — treating all ${#CHANGED_FILES[@]} changed file(s) as needing review, not applying any blind)"
  fi
  CONFLICTS=("${CHANGED_FILES[@]:-}")
fi

# A file of yours, never committed, at a path this release adds (review 2026-12-04, S-2). The checks
# above compare commits only, so it read as "not changed" and the checkout below replaced it: its
# content was lost for good, and the dry run listed the path as a plain addition. Now it is flagged
# for review, unless it already holds exactly the release's content. That fact is kept (SAME_FILES):
# after the checkout, nothing tells such a file from one git wrote, and a run that stops must not delete it.
# It is still in the checkout's list: git removes it and writes the same text. If that very write fails,
# the file is gone, and its text is left only in the release (review of W9, F3).
#
# To write a path, git also removes what is in its way, without a word: a file or a link where the path
# needs a folder, and everything inside a folder where it needs a file (review 2026-12-24, S-3). So that
# is asked first, of a path HEAD holds too: HEAD can hold a folder there, with files of yours inside.
in_the_way() {  # in_the_way <path>: print what writing it would remove; false when there is nothing
  local p="$1" f
  while [ "$p" != "${p%/*}" ]; do
    p="${p%/*}"
    if [ -L "$PERMA/$p" ] || { [ -e "$PERMA/$p" ] && [ ! -d "$PERMA/$p" ]; }; then
      printf '%s' "$p"
      return 0
    fi
  done
  [ -d "$PERMA/$1" ] && [ ! -L "$PERMA/$1" ] || return 1
  # A folder: a file in it is yours unless this release removes it. One such file is enough, and so is a
  # folder git cannot list. The folder is what is printed, never one file in it: whoever moved only that
  # file would lose the others to the checkout (review of W9, F1). The "/" says it is a folder.
  while IFS= read -r -d '' f; do
    listed "$f" "${DELETED_FILES[@]:-}" && continue
    printf '%s/' "$1"
    return 0
  done < <(git -C "$PERMA" ls-files -z --cached --others -- "$1" 2>/dev/null || printf '%s\0' "$1")
  return 1
}
BLOCKED=()
SAME_FILES=()
CLASHES=()
for path in "${CHANGED_FILES[@]:-}"; do
  [ -n "$path" ] || continue
  # A path in YOURS_FILES is not written, so nothing is in its way.
  if ! listed "$path" "${YOURS_FILES[@]:-}" && blocker=$(in_the_way "$path"); then
    BLOCKED+=("$path  (in the way: $blocker)")
    listed "$path" "${CONFLICTS[@]:-}" || CONFLICTS+=("$path")
    continue
  fi
  git -C "$PERMA" cat-file -e "HEAD:$path" 2>/dev/null && continue      # tracked: handled above
  [ -e "$PERMA/$path" ] || [ -L "$PERMA/$path" ] || continue             # nothing of yours there
  if [ -f "$PERMA/$path" ] && [ ! -L "$PERMA/$path" ] \
     && [ "$(git -C "$PERMA" hash-object -- "$path" 2>/dev/null)" = "$(git -C "$PERMA" rev-parse -q --verify "$TARGET:$path" 2>/dev/null)" ]; then
    SAME_FILES+=("$path")                                                # already the release's copy
    continue
  fi
  CLASHES+=("$path")
  printf '%s\n' "${CONFLICTS[@]:-}" | grep -qxF -- "$path" || CONFLICTS+=("$path")
done
if [ "${#BLOCKED[@]}" -gt 0 ]; then
  echo ""
  echo "⚠️  ${#BLOCKED[@]} file(s) of this release cannot be written without removing what is in the way. They are flagged for review below, and what is in the way is left alone; move it before you take the release's copy:"
  printf '  %s\n' "${BLOCKED[@]}"
fi
if [ "${#CLASHES[@]}" -gt 0 ]; then
  echo ""
  echo "⚠️  ${#CLASHES[@]} file(s) of yours, never committed, sit at a path this release adds. They are flagged for review below, not overwritten:"
  printf '  %s\n' "${CLASHES[@]}"
fi

if [ "${#YOURS_FILES[@]}" -gt 0 ]; then
  echo ""
  # "left exactly as they are" is accurate for the ordinary case (path unchanged); if you renamed
  # or removed this path yourself since $CURRENT (the template never touched it either way), this
  # script made no change to it — nothing lost, your content survives wherever you put it, but the
  # path below may no longer exist here. Wording loosened after adversarial review, 2026-09-28
  # (.claude/axis/runs/2026-09-28-v1.5.0-update-sh-review) found the old blanket phrasing was inaccurate
  # for that case.
  echo "🛡  ${#YOURS_FILES[@]} file(s) you customised that the template did not change — this script made no change to them (if you've since renamed or removed one yourself, that's untouched too — it just may not exist at the path below anymore):"
  printf '  %s\n' "${YOURS_FILES[@]}"
fi

if [ "${#CONFLICTS[@]}" -gt 0 ]; then
  echo ""
  echo "⚠️  ${#CONFLICTS[@]} file(s) need review before being applied (customized locally, or the customization check itself was unavailable):"
  printf '  %s\n' "${CONFLICTS[@]}"
fi

# --- apply: only files the template changed and you did not; conflicts wait for /perma-upgrade, YOURS stay put ---
APPLY_FILES=()
for f in "${CHANGED_FILES[@]:-}"; do
  [ -n "$f" ] || continue
  conflicted=false
  for c in "${CONFLICTS[@]:-}" "${YOURS_FILES[@]:-}"; do
    [ -n "$c" ] && [ "$c" = "$f" ] && { conflicted=true; break; }
  done
  $conflicted || APPLY_FILES+=("$f")
done

# A dry run with files listed, but none to apply, to remove or to review. So --apply has at most the version left to
# record, and that is what the last line says (W27). Who made the listed files differ is not known here: you, or an
# upgrade by an old update.sh that left a file of the release behind, old or missing. So the lines above the last one
# say how to get to the release's state for one that is not your doing. It stands before the two notes below: in these states the
# release changes neither CHANGELOG.md nor this script. A full commit id passes as a known ref in the check further up
# although this clone does not have the commit, so is_version asks again.
if [ "$MODE" = "dry-run" ] && is_version "$CURRENT" \
   && [ $((${#APPLY_FILES[@]} + ${#DELETED_FILES[@]} + ${#CONFLICTS[@]})) -eq 0 ]; then
  echo ""
  echo "If you did not add, change or remove one of these files yourself, an earlier upgrade can have left it behind, old or missing. To have it as the release has it:"
  echo "  marked D (the release does not hold it):  git -C \"$PERMA\" rm -- \"<file>\""
  echo "  any other mark:  git -C \"$PERMA\" checkout ${LATEST_TAG:-$TARGET} -- \"<file>\""
  echo "Then commit it, and run \"$PERMA/runtime/install.sh\"."
  echo ""
  if [ "$CURRENT" = "${LATEST_TAG:-$TARGET}" ]; then
    echo "Already up to date — --apply has no file left to bring in, and leaves the files listed above as they are."
  else
    echo "--apply has no file left to bring in, and leaves the files listed above as they are, but the recorded version is $CURRENT. Re-run with --apply to record ${LATEST_TAG:-$TARGET}."
  fi
  exit 0
fi

if git -C "$PERMA" diff --name-only HEAD "$TARGET" -- CHANGELOG.md 2>/dev/null | grep -q .; then
  echo ""
  echo "📋 CHANGELOG.md changed in this range — check it for a Migration notes section before applying."
fi

if [ "$MODE" = "dry-run" ]; then
  if printf '%s\n' "${CHANGED_FILES[@]:-}" | grep -qx "runtime/update.sh"; then
    echo ""
    echo "ℹ️  runtime/update.sh itself is in this range — --apply may take one extra internal step"
    echo "   (re-checking with the updated script) before everything above is fully delivered."
  fi
  echo ""
  echo "Dry run only — no file of yours changed; the release was fetched into this repository (the _machinery remote, its commits and its tags). Re-run with --apply to fetch and commit the non-conflicted machinery changes."
  exit 0
fi

# Only chmod the files THIS run actually checks out — the previous unscoped
# `chmod +x "$PERMA/runtime/"*.sh "$PERMA/.githooks/"*` set the same executable bit on every
# runtime/.githooks file whether this run touched it or not (KEPT, YOURS, untouched alike),
# leaving the working tree dirty after every --apply and blocking the very next --apply (which
# refuses to run over uncommitted changes) — exactly the "resolve a conflict, then re-run"
# workflow this release is built around. Found by adversarial review, 2026-09-28
# (.claude/axis/runs/2026-09-28-v1.5.0-update-sh-review), live-reproduced.
#
# The executable bit comes from the release itself, not from the file's name (v1.13.1). The old
# pattern `runtime/*.sh` also matched `runtime/lib/*.sh` (in a case pattern, * crosses /), so a
# sourced library the template ships as 100644 was committed as 100755. Every later release that
# changed it was then held back as "customized locally". Found by adversarial review, 2026-11-16.
chmod_applied_scripts() {  # chmod_applied_scripts <path>...
  local f
  for f in "$@"; do
    [ -n "$f" ] && [ -f "$PERMA/$f" ] || continue
    if [ "$(git -C "$PERMA" ls-tree "$TARGET" -- "$f" 2>/dev/null | cut -c1-6)" = "100755" ]; then
      chmod +x "$PERMA/$f"
    fi
  done
}

# Guard the expansion itself, not just its contents: bash 3.2 (still macOS's /bin/bash) raises
# "unbound variable" under set -u on "${arr[@]}" when arr is a DECLARED-BUT-EMPTY array — not a
# hypothetical, reproduced on this machine. Checking length first sidesteps the bug entirely for
# every array below, rather than relying on the `:-` fallback (which itself needs the `-n` guards
# above to skip the one spurious empty-string element it introduces).
if [ "${#APPLY_FILES[@]}" -gt 0 ]; then
  err=$(git -C "$PERMA" checkout -q "$TARGET" -- "${APPLY_FILES[@]}" 2>&1) \
    || stop_before_install "write the new machinery files" "$err"
fi
# Deletions always apply, unconditionally — see the note where DELETED_FILES is built above.
if [ "${#DELETED_FILES[@]}" -gt 0 ]; then
  err=$(git -C "$PERMA" rm -q -- "${DELETED_FILES[@]}" 2>&1) \
    || stop_before_install "remove the files this release deletes" "$err"
fi
# These files are no longer what the earlier record says, so it goes before anything is committed.
if [ $((${#APPLY_FILES[@]} + ${#DELETED_FILES[@]})) -gt 0 ]; then
  err=$(drop_record) || stop_before_install "take out $HELD_RECORD, the earlier upgrade's record" "$err"
fi

# If update.sh itself just landed, everything computed above (PATHS, CHANGED_FILES, CONFLICTS)
# came from the OLD script and no longer reflects the truth — a release that adds a whole new
# tracked path (not just changes an existing one) means the OLD PATHS array never even looked
# for it, so this run's view of "what changed" is incomplete by construction, not just stale.
# Left alone, the block below would still write VERSION = LATEST_TAG (nothing in the CURRENT
# CONFLICTS list blocks it) — falsely claiming full currency while the untracked-until-now paths
# are silently never delivered: the next run sees CURRENT == LATEST_TAG and stops at "Already up
# to date" before ever looking again. Reproduced directly (not reasoned about): a scratch install
# genuinely reached that false "up to date" state with a real new top-level path missing.
# Fix: commit only what THIS run found (never VERSION — that would be the false claim), then
# re-exec the just-updated script so it re-checks from a clean slate against its own current path
# list. Depth-guarded, though this should resolve in exactly one hop: after the commit below,
# update.sh's checked-out content already matches TARGET, so the re-exec's own diff won't see
# itself as changed a second time.
self_updated=false
for f in "${APPLY_FILES[@]:-}"; do
  [ "$f" = "runtime/update.sh" ] && self_updated=true && break
done
if $self_updated; then
  chmod_applied_scripts "${APPLY_FILES[@]:-}"
  add_or_stop -- "${APPLY_FILES[@]}"
  if ! git -C "$PERMA" diff --cached --quiet; then
    commit_or_stop "perma-upgrade: machinery refreshed, first pass (update.sh itself changed — continuing with the updated script) ($SRC)"
  fi
  DEPTH="${_PERMA_UPDATE_REEXEC_DEPTH:-0}"
  if [ "$DEPTH" -ge 3 ]; then
    echo "update.sh kept changing across $DEPTH re-runs without settling — stopping rather than looping forever. Run /perma-upgrade again by hand to continue." >&2
    exit 1
  fi
  echo ""
  echo "runtime/update.sh itself just changed — re-checking with the updated script to see what it now tracks ..."
  export _PERMA_UPDATE_REEXEC_DEPTH=$((DEPTH + 1))
  export _PERMA_UPDATE_RECORD_COMMIT="${RECORD:+$RECORD_COMMIT}"
  exec bash "$PERMA/runtime/update.sh" --apply
fi

chmod_applied_scripts "${APPLY_FILES[@]:-}"
echo "re-running install.sh (re-wires hooks + commands) ..."
# install.sh may append ignore lines to the owner's .gitignore. They belong in this upgrade's commit,
# but only when the file had no edits of the owner's waiting in it beforehand.
IGNORE_WAS_CLEAN=0
git -C "$PERMA" diff --quiet -- .gitignore 2>/dev/null && IGNORE_WAS_CLEAN=1
run_install
if [ "$IGNORE_WAS_CLEAN" = 1 ] && ! git -C "$PERMA" diff --quiet -- .gitignore 2>/dev/null; then
  add_or_stop -- .gitignore
fi
mkdir -p "$PERMA/_meta"

# Only advance the recorded version when EVERY changed file in this range actually landed. A
# partial apply (some files held back as conflicts) is real progress, but it is not "you're now
# at LATEST_TAG" — bumping VERSION anyway would make the next run's up-to-date short-circuit
# (above) report "Already up to date" forever, hiding the still-outstanding files for good.
if [ "${#CONFLICTS[@]}" -eq 0 ]; then
  printf '%s' "${LATEST_TAG:-$TARGET}" > "$PERMA/_meta/VERSION"
  add_or_stop -- _meta/VERSION
  err=$(drop_record) || stop_uncommitted "removing $HELD_RECORD" "$err"
fi
if [ "${#APPLY_FILES[@]}" -gt 0 ]; then
  add_or_stop -- "${APPLY_FILES[@]}"
fi

# install.sh (just called above) chmod's every runtime/.githooks/bindings script unconditionally
# as its own regular-install behavior — real, useful there, but it can leave mode-only noise on
# machinery paths this run didn't otherwise touch. Tracked machinery was clean when this script
# started (the uncommitted-changes guard at the top), so any change to a tracked file now was
# caused by this run; stage it, so it lands in this same commit instead of blocking the very next
# --apply. Found by adversarial review, 2026-09-28
# (.claude/axis/runs/2026-09-28-v1.5.0-update-sh-review), live-reproduced.
#
# Tracked files only (`add -u`), never untracked ones (review 2026-12-04, S-7). Before v1.17.6 this
# was `git add -A`, which committed whatever untracked files of yours sat under these paths (a
# half-written note in design/, the per-install settings in runtime/) as "machinery refreshed".
# The release's new files are already staged by the checkout above.
#
# One path per call: a path holding no tracked file makes `git add -u` fail, and with a list it then
# stages nothing for any path. Such a path has nothing to stage, so it is skipped.
for p in "${PATHS[@]}"; do
  if [ -n "$(git -C "$PERMA" ls-files -- "$p" 2>/dev/null | head -1)" ]; then
    add_or_stop -u -- "$p"
  fi
done

NOTHING_APPLIED=0
git -C "$PERMA" diff --cached --quiet -- . ":(exclude)$HELD_RECORD" && NOTHING_APPLIED=1
# What is held, and what every other file is now based on, in this same commit (see RECORD, above).
if [ "${#CONFLICTS[@]}" -gt 0 ] && is_version "$CURRENT"; then
  write_record
fi

if [ "$NOTHING_APPLIED" = 1 ]; then
  git -C "$PERMA" diff --cached --quiet || commit_or_stop "perma-upgrade: nothing applied, ${#CONFLICTS[@]} file(s) held for review ($SRC)"
  if [ "${#CONFLICTS[@]}" -gt 0 ]; then
    echo "Nothing applied — every changed file is flagged for review above; none applied blind."
  else
    echo "Already up to date — no machinery changes."
  fi
elif [ "${#CONFLICTS[@]}" -eq 0 ]; then
  commit_or_stop "perma-upgrade: machinery refreshed to ${LATEST_TAG:-$TARGET} ($SRC)"
  if [ "$INSTALL_RC" -eq 0 ]; then
    echo "✅ Machinery updated to ${LATEST_TAG:-$TARGET} and committed; your streams are untouched. Start a fresh session so the new hooks load."
  else
    echo "Machinery updated to ${LATEST_TAG:-$TARGET} and committed, but install.sh failed — see below."
  fi
else
  commit_or_stop "perma-upgrade: partial machinery update, ${#CONFLICTS[@]} file(s) held for review ($SRC)"
  if [ "$INSTALL_RC" -eq 0 ]; then
    echo "✅ ${#APPLY_FILES[@]} non-conflicting file(s) updated and committed; recorded version stays $CURRENT until the ${#CONFLICTS[@]} flagged file(s) below are resolved."
  else
    echo "${#APPLY_FILES[@]} non-conflicting file(s) updated and committed, but install.sh failed — see below. Recorded version stays $CURRENT until the ${#CONFLICTS[@]} flagged file(s) below are resolved."
  fi
fi
if [ "${#CONFLICTS[@]}" -gt 0 ]; then
  echo ""
  echo "⚠️  ${#CONFLICTS[@]} file(s) left for review (see above) — resolve them with /perma-upgrade, then re-run to finish and advance the version."
fi
report_install || exit 1
