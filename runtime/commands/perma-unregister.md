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
link, or that holds a git repository of its own, git keeps only a pointer, not the notes. So step 2
goes on only when Permanence's git holds every file in the folder, or ignores it by a rule of its own.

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
   `[ "$(cd ~/permanence/<stream> && pwd -P)" = "$(cd ~/permanence && pwd -P)/<stream>" ] || echo "<stream> is not the real path of a folder in Permanence: a symbolic link is on the way, or the name has a space or ends in /, or no folder has exactly this name"`
   Look which of these it is, and say so. Behind a link the notes are really in another folder. Git
   holds only the link, so a delete could remove notes that no revert brings back.

   *Proof that Permanence's git accounts for every file:*
   `(cd ~/permanence && { [ "$(git -C <stream> rev-parse --show-toplevel --show-prefix)" = "$(git rev-parse --show-toplevel && echo <stream>/)" ] || echo "git finds another repository, another name, or nothing at <stream>"; git ls-files -o --exclude-standard -- <stream>; find -H <stream> \( -name .git -prune -o ! -type d \) -exec git --literal-pathspecs ls-files -v -c -o --error-unmatch -- {} + | sed '/^[H?] /d'; } 2>&1 | sed '/^Did you forget/d;20q')`
   It asks whether the stream is in Permanence's own repository, under exactly this name, and then asks
   for each file by name. Git must hold the file, or ignore it by a rule of its own. Anything else is
   printed, 20 lines at most: a new file; a `.git`, so a repository inside the stream; a note that
   another repository holds, or that git knows only as part of a pointer; or a path after `S` or `h`, a
   file git was told not to look at. A delete could remove those notes for good.

   Do not work around a stop: "When step 2 stops" below says what to do for each cause.

3. **Show what will be removed, then confirm — don't proceed without an explicit yes.** Tell the
   owner:
   - The stream's folder, `~/permanence/<stream>/`, and roughly how much is in it (file count,
     or the LOG's date range — enough to make the loss concrete, not just a path).
   - Every `_meta/REGISTRY.md` row that points at this stream (a stream can have more than one).

   Ask plainly: *"Delete the `<stream>` folder? Its history stays in git; reverting the commit
   brings back its tracked files."* Stop here on anything but a clear yes.

4. **Delete the folder outright**:
   `[ "$(cd ~/permanence/<stream>/.. && pwd -P)/$(basename <stream>)" = "$(cd ~/permanence && pwd -P)/<stream>" ] && rm -rf -- ~/permanence/<stream> || echo "not deleted: <stream>"`
   It deletes only when the folder above the stream is really in Permanence, so it never goes through
   a link. If it prints anything, stop: do not do steps 5 to 7. Keep `rm` without a `/` at the end:
   with one, `rm` on macOS follows a link and deletes the folder it points to.

   Not `git rm -r`: that only removes git-tracked files; it leaves the stream's gitignored files (an old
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

## When step 2 stops

What to do depends on the cause:

- **Uncommitted work, or a new file:** the owner commits it or undoes it. Then run this command again.
- **A name that ends in `/`, or is spelled differently from the folder:** run this command again with the
  folder's exact name.
- **A path after `S` or `h`:** clear that mark, in `~/permanence`, with
  `git update-index --no-skip-worktree <file>` for `S`, or
  `git update-index --no-assume-unchanged <file>` for `h`. Commit what then shows, and run this command
  again.
- **A link, another repository, a pointer, a name with a space, or a folder that is already gone:** this
  command cannot delete it safely. The owner takes the notes out by hand; then the registry row and
  git's entry can go, as follows.

Tell the owner:

1. Move the whole stream folder out of `~/permanence`, any `.git` in it included. If the stream is itself
   a link, remove only the link. If a folder above it is the link, the notes are outside Permanence
   already: move them or leave them. Never delete only a `.git`: git would still hold a pointer and
   not the notes.
2. Say when that is done, and that the registry row should go.

Then, on a clear yes, and with no other uncommitted edit in `_meta/REGISTRY.md`:

1. Do step 5.
2. Look whether git still lists the stream: `git -C ~/permanence ls-files -- "<stream>"`
3. If it printed something, commit both:
   `git -C ~/permanence commit -m "unregister <stream> — removed by request" -- "<stream>" _meta/REGISTRY.md`
4. If it printed nothing, commit the registry alone:
   `git -C ~/permanence commit -m "unregister <stream> — removed by request" -- _meta/REGISTRY.md`

Tell the owner the commit hash, and that a revert brings back the row and what git held, not the notes
they moved.

## Guardrails

- **Confirm before deleting, always.** This is the one command in this system that deletes a
  stream's committed files from the working folder; every other command only appends or edits
  state. The history stays in git only for a stream that passed all of step 2's checks, and only for
  its tracked files: gitignored files go for good.
- **Step 2 needs proof, not the absence of a known problem.** It passes when Permanence's git accounts
  for every file: held, or ignored.
- **`rm -rf`, not `git rm`.** The whole point is removing the stream's gitignored files too, which
  `git rm` cannot touch.

If `~/permanence` is missing, or the resolved stream doesn't exist, say so plainly rather than
inventing content.
