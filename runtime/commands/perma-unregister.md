---
description: Remove a registered Permanence stream — deletes its folder (including gitignored files in it) and its _meta/REGISTRY.md row in one step, so nothing is left orphaned. Destructive; always confirms first. Use when the owner says "unregister this project", "remove the <name> stream", or "delete the <name> project from Permanence".
---

# /perma-unregister — completely remove a Permanence stream

Argument: `$ARGUMENTS` — a stream name or its registered real-world path (same name-or-path
duality as `/perma-startup`/`/perma-shutdown`). Empty → resolve the current working directory
the same way `/perma-shutdown` does.

**Destructive.** This deletes a stream's folder from `~/permanence`. Its history stays in git, so
`git revert` on the commit this makes brings the folder back — but only what was git-tracked,
never anything gitignored that happened to be sitting there uncommitted. For a stream that is a
link, or that holds a git repository of its own, git keeps only a pointer, not the notes: step 2
stops on both.

## Steps

1. **Resolve the stream** — same rule as `/perma-startup`: if `$ARGUMENTS` looks like a path or
   is empty (resolve the cwd via `resolve-stream.sh`), map it through `_meta/REGISTRY.md`;
   otherwise treat it as a stream name directly (exact match — use `/perma-list` first if
   unsure). Not found → say so plainly and stop.

2. **Check that git can bring the stream back.** Run all three checks. If any of them prints
   anything, errors included, stop before step 3 and tell the owner which one and why.

   *Uncommitted work:*
   `git -C ~/permanence status --short -- <stream>/ _meta/REGISTRY.md`
   Uncommitted content in the stream would be deleted silently; an uncommitted edit to the registry
   would go into this command's commit, and reverting that commit would undo it.

   *A link:*
   `[ "$(cd ~/permanence/<stream> && pwd -P)" = "$(cd ~/permanence && pwd -P)/<stream>" ] || echo "<stream> is a symbolic link, or sits inside one"`
   The notes are really in another folder. Git holds only the link, so a delete could remove notes
   that no revert brings back.

   *A git repository of its own:*
   `find ~/permanence/<stream> -name .git`
   Each path printed belongs to a repository inside the stream. Permanence's git holds at most a
   pointer to it, so a delete would remove its notes and could remove its whole history.

   For a link or a repository, do not work around the stop. The owner decides what happens to those
   notes, and moves them or removes the link by hand.

3. **Show what will be removed, then confirm — don't proceed without an explicit yes.** Tell the
   owner:
   - The stream's folder, `~/permanence/<stream>/`, and roughly how much is in it (file count,
     or the LOG's date range — enough to make the loss concrete, not just a path).
   - Every `_meta/REGISTRY.md` row that points at this stream (a stream can have more than one).

   Ask plainly: *"Delete the `<stream>` folder? Its history stays in git; reverting the commit
   brings back its tracked files."* Stop here on anything but a clear yes.

4. **Delete the folder outright** — `rm -rf -- ~/permanence/<stream>`, not `git rm -r`, and with
   no `/` at the end: with one, `rm` on macOS follows a link and deletes the folder it points to.
   A plain `git rm -r` only removes git-tracked files; it leaves the stream's gitignored files (an old
   `CONTENTS.md`, for example) behind as an orphaned, near-empty folder — the exact bug this command
   exists to stop recurring. `rm -rf` clears the whole folder, tracked and gitignored content alike.

5. **Remove every matching row** from `_meta/REGISTRY.md` (all of them from step 3, not just the
   first).

6. **Stage and commit as one commit, naming the same paths both times.**
   - Stage: `git -C ~/permanence add -A -- <stream>/ _meta/REGISTRY.md` (this picks up both the
     folder's now-deleted tracked files and the `REGISTRY.md` edit in one pass).
   - Commit:
     `git -C ~/permanence commit -m "unregister <stream> — removed by request" -- <stream>/ _meta/REGISTRY.md`

   Never a bare `git add -A`, and never a commit without paths: other streams may hold uncommitted
   or already-staged edits. A commit without paths takes everything staged, and reverting it would
   undo those edits too.

7. **Confirm.** Tell the owner it's gone, the commit hash, and that reverting that commit
   restores the git-tracked files (gitignored files do not come back: they were never committed).

## Guardrails

- **Confirm before deleting, always.** This is the one command in this system that deletes a
  stream's committed files from the working folder; every other command only appends or edits
  state. The history stays in git only for a stream that passed all of step 2's checks.
- **`rm -rf`, not `git rm`.** The whole point is removing the stream's gitignored files too, which
  `git rm` cannot touch.

If `~/permanence` is missing, or the resolved stream doesn't exist, say so plainly rather than
inventing content.
