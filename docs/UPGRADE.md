# Upgrading Permanence

Two separate things, easy to conflate:

- **Installing for the first time** — see [QUICKSTART.md](../QUICKSTART.md). You get the latest release
  the moment you clone.
- **Pulling a new release into an install you already have** — this page.

## The command

```
/perma-upgrade
```

Run it from a session with `~/permanence` set up. It:

1. Checks your installed version (`_meta/VERSION`) against the latest tag in the configured source
   (`runtime/.update-source` — pre-filled if you cloned the public template).
2. Shows you what machinery would change — file by file — before touching anything.
3. Flags any machinery file you've customized that the new release also changed, and asks what you want
   to do about each one (take the new version, keep yours, or merge by hand). Nothing is silently
   overwritten, with one exception: a file of yours whose text is exactly the copy in the release last
   delivered counts as that release's copy, and later releases update or remove it like any other.
4. Reads `CHANGELOG.md` for anything in the version range that might affect your own streams — a
   **Migration notes** section — and proposes concrete edits if any apply. These are proposed for you to
   accept, never applied automatically.
5. Applies whatever you accept, in one or a few clearly-labeled, revertable commits, and updates
   `_meta/VERSION`.

That's the whole thing — one command, one guided conversation, ending with either a clean upgrade or,
if you cancel partway through, no file of yours changed. What the look at the release fetched stays in the
repository's git data: the `_machinery` remote, and the template's commits and tags (a tag of yours with
the same name as one of them is replaced).

## What a conflict looks like

If you've edited a machinery file directly (say, you customized `runtime/commands/perma-shutdown.md`) and
a new release also changes that file, `/perma-upgrade` won't pick a winner for you. It shows you what you
started from, what you have now, and what the release wants — then asks. This is the only place an
upgrade needs your judgment; everything else is mechanical.

While a file is held back, `_meta/VERSION` stays at the old release, and `_meta/UPGRADE-HELD` says which
release the other files are at and which files are held. The next upgrade reads it to tell your changes
from its own. Leave it alone; it goes when nothing is held any more. If it is lost or edited, the next
upgrade compares with the old release only. It then asks about more files than it needs to, but it does
not ask about two kinds: a file you put back to the old release's copy is updated or removed, and a file
that the held upgrade added and you then deleted comes back.

## Why `/perma-upgrade` double-checks itself after applying

Occasionally a release adds a whole new tracked file or folder, not just a change to an existing
one. `update.sh` decides what's changed using the copy of itself already sitting on your machine
— which can't know about a brand new path until *after* it's finished updating itself. Left
alone, that could report success while quietly leaving the new path undelivered.

For any release from `v1.4.0` on, you don't need to do anything about this — `/perma-upgrade`
re-runs `update.sh` once more after every apply and applies again if that finds more to do. It's a
standing safety check, not something you'll normally notice.

**The one exception is upgrading to `v1.4.0` itself**, if you're coming from an older install: that
specific upgrade runs your *current* `update.sh`, which predates this fix and can't know to
re-check itself. You'll still land correctly — nothing is silently lost — but you'll see a small,
one-time conflict prompt for the newly-added files, the same as any other customization prompt.
The right answer there is simply "take theirs"; they're new files, not something you edited.

## Migrating from an old `~/brain` install

If you're on a pre-rename install (the folder is `~/brain`, commands are `/brain-*`), that's a one-time
move, done by hand. There used to be a script for it, `runtime/migrate-from-brain.sh`. It was removed
because no install still needed it, and because it could stop half-way and leave an install half-moved
(review 2026-12-04, S-17).

Commit or stash anything uncommitted in `~/brain` first. Then:

1. **Stop the old scheduled jobs** (macOS). For each of `brain-consolidate`, `brain-cogdebt` and
   `brain-shutdown-nudge`, run `launchctl bootout "gui/$(id -u)/com.$(id -un).<name>"`, then delete
   `~/Library/LaunchAgents/com.$(id -un).<name>.plist`.
2. **Move the folder:** `mv ~/brain ~/permanence`. If `~/.config/brain` exists, move it to
   `~/.config/perma`.
3. **Refresh the machinery** from a fresh clone of this repo at its latest release: copy its `runtime/`,
   `.githooks/`, `templates/`, `SPEC.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md` and
   `_meta/VERSION` over the ones in `~/permanence`. Keep a copy of the old ones first if you changed any.
4. **Remove the old wiring:** delete `~/.claude/commands/brain-*.md`; remove the block from
   `<!-- brain:begin` to `<!-- brain:end -->` in `~/.claude/CLAUDE.md`; and in
   `~/.claude/settings.json`, remove `~/brain` from `additionalDirectories` and every hook whose command
   starts with `~/brain/`. Back each file up before editing it.
5. **Finish the install:** `bash ~/permanence/runtime/install.sh`, then start a fresh session. From then
   on `/perma-upgrade` works normally. Your git history is untouched.

## What an upgrade touches, and what stops it

An upgrade refreshes the machinery: `runtime/`, `.githooks/`, `templates/`, `docs/`, `design/`,
and `SPEC.md`, `README.md`, `QUICKSTART.md`, `CHANGELOG.md`. It never touches `_personal/`. In `_meta/`
it writes only the version it has reached (`_meta/VERSION`) and, while it holds a file back, a note of
what it delivered (`_meta/UPGRADE-HELD`, above). (`docs/` joined that list in v1.7.1. An install with no `docs/` folder at all receives
the whole folder on its next upgrade.)

**It never touches a stream, with one exception.** Everything under the top-level folders `runtime/`,
`templates/`, `docs/` and `design/` is treated as machinery, a stream such as `design/website` included.
A stream such as `home/docs` is not. If you have a stream in one of those four folders, move your own files to a
folder with another name, leave the template's pages where they are, change the stream's row in
`_meta/REGISTRY.md`, and commit.

**It also runs the installer again** (`runtime/install.sh`), which sets up the commands, the hooks and the
nightly job on this machine, outside this folder too (`~/.claude`, for one).

Two things stop `--apply` before it changes anything. Each prints one plain line saying which:

- **An uncommitted change to a machinery file.** Commit or stash it, then run the upgrade again. An
  open edit in a stream outside those four folders does not stop it: a working board or a log in mid-edit is the
  normal state of a Permanence in use.
- **Anything staged** (`git add` done, not yet committed), anywhere. The upgrade makes its own
  commit, which would otherwise include your staged files.

**Your install can fetch from the template but cannot push to it.** The upgrade keeps a link named
`_machinery` to the template, for fetching releases. Your Permanence holds private notes, so from
v1.10.0 every upgrade sets that link's push address to a dead value. A mistaken
`git push _machinery` then fails instead of publishing your streams. Fetching is not affected.

Your `.gitignore` is yours and is never replaced. When the machinery starts producing a file that
should not be tracked, the installer adds the one line for it at the end of your `.gitignore`, and
that line goes into the upgrade's commit.

One case to know about: these two rules arrived in v1.7.1. An install older than that is upgraded by
the older script it already has, which wants a fully clean tree, streams included.

## If something goes wrong

Every apply lands as a normal git commit in your own `~/permanence` history — `git log` shows exactly what
changed in that folder, and `git revert` undoes that. It does not undo what the installer set up outside it: the
commands, the hooks and the nightly job (above).
