# Changelog

Releases of Permanence **machinery** — `runtime/`, `.githooks/`, `templates/`, the
docs, and the forward-looking `design/` docs for work substantial enough to need one.
Your own streams, `_meta/REGISTRY.md`, and notes are never part of a release; they're
yours, not the template's.

Tagged `vMAJOR.MINOR.PATCH`. `/perma-upgrade` diffs your installed version (recorded
in `_meta/VERSION`) against the latest tag here and walks you through what changed.

A release entry gets a **Migration notes** section only when it changes something
that existing streams may need to adapt to (a `SPEC.md` convention, a canonical file's
expected shape). No section = nothing for your streams to do; `/perma-upgrade` just
refreshes machinery as usual. Migration notes are read and *proposed* against your
streams, never applied without your say-so (SPEC.md invariant 5).

## [1.17.34] — an upgrade check says when there is nothing left to do

**Fixed: an upgrade check says when there is nothing left to do.** If you keep files of your own among the machinery
(`runtime/.role`, say), or changed one of its files, the check always ended with "Re-run with --apply", also when you had
the latest release. Now it lists the files that differ and ends with "Already up to date". When only the recorded version
is behind, it says that `--apply` records it. An upgrade from v1.3.0 or earlier can have left some of the release's files
old or missing. Those are in that list too, and `/perma-upgrade` can now put such a file right.

**Fixed: three rare cases in the installer.** (1) With a named pipe at `CLAUDE.md.perma-bak`, or as your `CLAUDE.md`
(or `AGENTS.md`, `GEMINI.md`) itself, an install could wait for ever or replace the pipe; with a link to `/dev/null`
there, it went on with no backup or wrote nothing. Now it leaves your files as they are and prints a WARN. (2) The WARN
that a file could not be backed up names a full disk too. (3) Without `runtime/lib/block-merge.sh`, the install says
FAILED, names the way to get the file back, and ends with exit 1; it used to end as if all was well.

Unless you see such a WARN or FAILED line, or the check lists a file that is not your own doing, there is nothing for you
to do.

## [1.17.33] — the consolidation review reaches your Permanence from any folder

**Fixed: each command of `/perma-consolidate-review` reaches your Permanence.** When the review's merge met a conflict,
the command that takes it back named no folder. Run from a project's folder, it missed your Permanence, and the
half-made merge stayed open there. The commands that merge and clean up also used a run id that a new shell does not
have. Now each names the folder, the run and the branch itself, so a conflict leaves your files as they were.

**Fixed: two rare cases in the installer.** (1) On a disk where `cp -p` fails, because a file's mode cannot be copied,
v1.17.32 refused to refresh the Permanence block in your `CLAUDE.md` (or `AGENTS.md`, `GEMINI.md`) once a backup of it
was there. Now the block is refreshed, and the new backup is one that only you can read. (2) With a folder at
`CLAUDE.md.perma-bak/CLAUDE.md`, each install left one more copy in that folder. Now it leaves none: you get the WARN
that your file could not be backed up, and the block is not refreshed until you move that folder away.

Some texts say what is true now; for one, `docs/UPGRADE.md` says that `git revert` does not undo what the installer set
up outside your Permanence folder. Unless you see that WARN, there is nothing for you to do.

## [1.17.32] — two installs at once do no harm, and the documents say what is there

**Fixed: two installs at the same moment do no harm.** When two sessions installed or upgraded at once, a
`CLAUDE.md` (or `AGENTS.md`, `GEMINI.md`) could lose your text, get two Permanence blocks, or grow until the disk was
full, and a tool could read a half-written settings file. Now a second install says that it waits, waits for the first
for up to 90 seconds, and then stops with a line that says what to do. An install that was killed blocks nobody. These
files and the three settings files are put in place whole, through a link too. There is one new file in your home
folder, `~/.perma-install.lock`: it is empty, and it stays there. An installer of an older release that runs at the
same moment can still leave two blocks in such a file; your text is kept, and each later install then prints a WARN
that names the file. Then delete one of the two blocks and run `install.sh` again. If you gave a settings file an
ACL or extended attributes, set them again after an install that changed the file. Otherwise there is nothing for you
to do.

**Fixed: the documents say what is there.** `docs/TOOLS.md` now lists all 12 commands (`/perma-find` and
`/perma-dp-check` were missing), and says what the pre-commit guard checks. `SPEC.md` names the pre-push guard too.
`QUICKSTART.md` says that on Windows only the installer is tested. Pointers to texts that are not here are gone, one of
them in `/perma-consolidate`, which still only names a candidate and never rewrites history. The design pages on
Cursor and on the project team say that both were removed.

`docs/UPGRADE.md` now states two things that it left out. An upgrade treats everything under the top-level folders
`runtime/`, `templates/`, `docs/` and `design/` as machinery, a stream there included. And it runs the installer again,
which also writes outside `~/permanence` (`~/.claude`, for one).

**Migration notes.**

1. **A stream in `runtime/`, `templates/`, `docs/` or `design/`** (`design/website`, say; `home/docs` is not one): move
   your own files to a folder with another name, leave the template's pages where they are, change the stream's row in
   `_meta/REGISTRY.md`, and commit. If no stream of yours is there, there is nothing to do.

## [1.17.31] — the reminder to compact comes earlier, and the README says first what a new reader needs

**Changed: the README is shorter, and says first what a new reader needs.** Before the install commands it now
says which AI tools Permanence works with, what you do yourself on the others, and what must be on your machine.
Wrong and outdated lines are corrected, and detail that other documents hold is now a link to them.

It also says plainly what it left out before: Permanence itself does not phone home, but unless your AI tool's model
runs on your own machine, what the tool reads from your notes, notes about people included, goes to the company that
runs it. That was always so; nothing in how Permanence works has changed. Check that your employer or client allows it.

**Changed: the reminder to compact comes earlier, at 250k tokens in place of 400k.** Claude Code now compacts
a conversation by itself at about 367k tokens, on a current model with a 1M window and no size saved. The
context meter's reminder came at 400k there, so it came too late. Now the default is 60% of the window or 250k
tokens, whichever comes first. On a 200k model nothing changes: it is still 120k. A model that the meter does
not know is now reminded at 250k too.

A number in `runtime/.context-warn` still decides for a model that the meter knows, and `off` still silences
the meter for every model. If you let Claude Code compact at 1M, you are now reminded earlier than before; to be
reminded later, put a number there, such as 40 for 400k. If you have not saved a size, keep the number at 30 or
lower on a 1M model. The meter speaks only when you send a prompt, so one turn can go past a number that is just
under 367k, and Claude Code then compacts with no reminder.

**Changed: GitHub's test check runs its test files side by side.** The check "Tests (ubuntu-latest)" ran the
whole suite twice, one test after another, and every pull request and release waited 8 to 13 minutes for it. Now
it runs one test file for each processor at the same time, the largest first. It still runs every test twice, the
second time in a copy with no `example/`, and it names the file that failed. This is for work on Permanence
itself. If you use Permanence, you have nothing to do.

The new tests are in `.team/tests/`, a folder that an upgrade does not deliver.

## [1.17.30] — an install keeps your edited skills, and moves removed commands out of the way

**Fixed: an install could lose your edit of a skill in Devin or Antigravity.** Permanence's commands are
installed there as skills. Each install copied every `SKILL.md` to `SKILL.md.perma-bak` first, so the second
install after an edit wrote over the only copy of it. Now an edited `SKILL.md` is kept once, under a name
that no file has yet, and one line names it. When it cannot be kept, it is not replaced, and the install
says that it failed. A skill that you did not edit gets no backup, also when a release changed it: a copy of
each skill as installed stands in `skills-perma-installed/`, beside the tool's `skills/` folder.

**Fixed: a command that is no longer shipped left its folder in Devin and Antigravity, or lost your edit.**
A folder with an old backup in it stayed. A `SKILL.md` was deleted, also when you had edited it. Now the
whole folder is moved to `skills-perma-removed/`, beside the `skills/` folder, and one line says where. Nothing
in it is deleted. A folder that is a symbolic link stays, and one line says so. When a folder cannot be moved, it
stays as it is, the install reports a failure, and the line says what you can do by hand. See the migration
note below.

Both tools now run one shared step, `runtime/lib/install-skills.py`. When that file is missing, the install
says so, touches no skill and reports a failure.

**Fixed: a stray `<!-- perma:end -->` marker in `CLAUDE.md`, `AGENTS.md` or `GEMINI.md` was found one
install too late.** With no `perma:begin` marker in the file, the first install added its block, and every
later one refused the file. Now the first install leaves the file as it was and says why.

**Fixed: a backup of an edited Claude Code command could be written over.** The name of a second backup held the
time to the second, so two edits installed within one second could leave one backup. And two installs running at
the same moment could both choose the first backup's name; the edit was then lost. Now an install takes a name
only by making the file, and goes on to another name when it is taken.

The new tests are in `runtime/tests/test_skill_backup.py`, `test_block_merge.py` and `test_command_backup.py`.

**Migration notes.**

1. **Old `SKILL.md.perma-bak` files in Devin and Antigravity:** each skill that Permanence installed before
   may have one. They stay, because one of them could hold an edit of yours. List them:
   `find -L ~/.config/devin/skills ~/.gemini/config/skills -name SKILL.md.perma-bak 2>/dev/null`
   No output means that there are none.
   Compare each with the `SKILL.md` beside it, and delete those you do not need. An edit that an earlier
   install already wrote over does not come back.
2. **One more copy, once:** the first install of this version has no record of what was installed before. So it
   may keep one copy of each command that changed since your last install, also when you did not edit it.
3. **Folders of commands that are no longer shipped:** the first install moves them, with the old backups in
   them, to `~/.config/devin/skills-perma-removed/` and `~/.gemini/config/skills-perma-removed/`. Look there for
   an edit of yours, then delete what you do not need.

## [1.17.29] — a guard that does not check says so, and old backups are pruned again

**Fixed: a push to the public template could go unchecked when its address was written another way.**
The private-words guard (`.githooks/pre-push`) compared the whole address. So an address with a port, with
`www.` or a doubled slash, or with an SSH host alias from your own ssh settings was not taken for the
template, and the push went through with no message. So did every push when `runtime/.update-source` began
with a comment. Now the guard compares the last two parts of the address, the owner and the repository's
name. It also skips blank lines and comments in that file; `/perma-upgrade` does not, so keep the address
the only line there. When your words
file holds a pattern, a push that is not checked goes on as before, and one line says that it was not
checked; it leaves out a user name, a password or a token that the template's address holds. See the
migration note below.

**Fixed: a new branch could take private commits to the public template unread.** For a branch that the
template does not have, the guard left out every commit in `refs/remotes/<remote>`, as already public. That
is not so when the remote also has a private address, or had one before. Now the guard asks the template
itself which commits it has, and checks all the others. That takes about a second for a new branch or tag.
It waits at most 20 seconds for the answer, and at most 60 more to fetch what your clone lacks. After that
it checks every commit, and says so when it stops the push. `git replace`, grafts and git's settings for
showing a commit no longer hide text from it, and when git cannot show a commit, the push stops. A file with
a `-diff` attribute is still binary: its name is read, its lines are not. A listed word
that stands after a byte that is not UTF-8, as in a file saved in an old encoding, is now found too. A
listed word that is itself saved in an old encoding is not.

**Fixed: a private-words list that could not be read let a push to the template through.** Now the push
goes on only when no list is there or the whole list was read as UTF-8 text. Anything else stops it, with one
line that names the list: its permissions, a locked folder above it, a link to nothing, or another encoding,
which used to cut the list short. With no list at all, nothing changes.

**Fixed: the people-rule guard did not read `NOTES.MD` or `notes.markdown`.** It read only names that end
in `.md`, in small letters. Now it reads `.md` and `.markdown` in any letter case. It also read nothing, or
no subfolder, when one of git's pathspec settings was in the environment, as `git --literal-pathspecs commit`
sets it. Now those settings change nothing for it.

**Fixed: one uncommitted file kept every old backup.** `make-backup.sh` keeps the newest three backups of
Permanence, but it deleted nothing while any file was changed or untracked, such as a settings file like
`runtime/.role`. The reason it gave was that an older backup may hold the missing file. A backup holds
committed history only, so that is true in one case: work whose commit was undone later, by `git reset`,
`git stash pop` or a deleted branch. Now it keeps the newest three each time, after the new one is verified,
and still warns about what is not committed. It also never deletes the file that it has just written; before,
it did so when three others had a later date, for example after a clock was moved back. `/perma-consolidate-review` now waits only for changes to
tracked files before it merges. See the migration note below.

**Added: `/perma-help` names what the Cursor binding left behind.** The binding was removed in 1.17.19. Its
entries in `~/.cursor/hooks.json` and its `perma-*` folders in `~/.cursor/skills/` stay on a machine that
used it. One line now says which are there, and that you may remove them. A `perma-*` folder of your own is
not named.

**Changed: `SPEC.md` and `nightly-consolidate.sh` say how the nightly run's limits were tested.** In one
headless run of Claude Code 2.1.330 on 2026-12-28, a shell redirect through a script the run may use was
denied. They also say the limit: the run loads your own allow rules too, and a rule there can allow more.

The tests for these cases are in `runtime/tests/`: `test_pre_push_guard.py`, `test_pre_commit_guard.py`,
`test_make_backup.py`, `test_consolidate_review_log_commit.py` and `test_perma_help_old_event_hooks.py`.
`test_update_untagged_source.py` now also holds that a dry run points an existing `_machinery` remote at a
changed update source.

**Migration notes.**

1. **Old backups in `~/Backups`:** if some of your files were not committed when you made backups, more
   than three may be there. The next run of `runtime/make-backup.sh` deletes all but the newest three
   `perma-*.bundle.age` files, its own among them. List them: `ls -1t ~/Backups/perma-*.bundle.age`
   An older one can hold work that the newest does not: work whose commit was undone later (`git reset`,
   `git stash pop`, a deleted branch). Move any older one you want to keep to another folder first.
2. **A private repository with the template's owner and name:** if you use the private-words file and push
   your notes to a repository whose address ends in the same owner and name as the template's, the guard now
   checks that push, and stops it when it finds a listed word. It does not matter where the repository is:
   on another host, on a disk, or in a folder of this machine. Give that repository another name, or push with `PERMA_PUSH_PRIVATE_OK=1`. Otherwise there is nothing to do.

## [1.17.28] — a session finds its project the same way everywhere

**Fixed: a session could be told its project by one hook and not by the other.** Claude Code gives both
session hooks the folder the session works in now and the folder it was started in. When the first is not
registered, or lies inside `~/permanence`, `session-start.sh` looked up the second, and `session-load.sh`
did not. So the hook that makes a session read its project's notes on your first prompt printed nothing.
Now both read one rule, in the new file `runtime/lib/project-folder.sh`, and name the same project. They
also agree when the hook is sent no working folder and the session runs in a linked one, and for a folder
whose name ends in a space or holds a line break: before, `session-load.sh` could take it for the folder
of the same name without them, and load that one's project. If the shared file is missing, both look up the working folder alone, and `session-start.sh` says so in one line. On a machine
without `python3` the two can still differ.

**Fixed: a row in `_meta/REGISTRY.md` with an empty stream cell hid the row of the folder above it.** Such
a row is now passed over, so a subfolder with an empty stream cell now belongs to its parent's project. To
keep it out, write `perma-meta` in its stream cell. That holds for a session launched in the subfolder. A
session launched in the parent's folder keeps the parent's project when it moves into the subfolder. See
the migration note below.

**Fixed: `update.sh` said less about itself than it does.** Its header now lists every path it can change,
`docs/` and `design/` among them, and what a dry run writes to your repository: the `_machinery` remote,
its push address, and the commits, the branch's ref and the tags that it fetches. A dry run's last line no
longer says that nothing changed, and `docs/UPGRADE.md` and `/perma-upgrade` say what stays when you cancel.
The header of `resolve-stream.sh` names what uses it today.
`runtime/tests/test_project_folder_identity.py`, `runtime/tests/test_registry_rows.py` and
`runtime/tests/test_update_dry_run_text.py` hold these cases.

**Migration notes.**

1. **Rows in `_meta/REGISTRY.md` with an empty stream cell:** a session in such a folder now loads the
   project of the nearest registered folder above it, if there is one. List those rows:
   ``grep -nE '^[[:space:]]*[|][`[:space:]]*/[^|]*([|][`[:space:]]*([|]|$)|$)' ~/permanence/_meta/REGISTRY.md``
   If it lists none, there is nothing to do. If a listed folder is not part of the project above it, write
   `perma-meta` in its empty cell: a session launched there then loads no project. If it is part of that
   project, leave the row or delete it.

## [1.17.27] — an upgrade leaves no backup of a command you never edited

**Fixed: an upgrade left a backup of commands you never edited.** The install compared your copy of each
command in `~/.claude/commands` with the new version. So after a release that changed a command, a copy
nobody had touched was saved as `<name>.md.perma-bak` too, with the line "the installed copy differed from
this version". Now the install keeps a record of each command as it installed it, in
`~/.claude/commands-perma-installed`, and a copy that matches its record is replaced without a backup. A
copy you edited, or a file of your own with a command's name, is still kept before it is replaced. So is
a copy where your own text took the place of the last line, the "installed-from" one: before, that text
was lost when nothing else differed. When the backup of an edited command cannot be made, for example
on a full disk, the install now leaves that command as it is, says so and reports a failure; before, it
replaced your copy and said that it was kept. The first install with this change has no records yet, so
it can still leave one backup of each command that the same release changes. Backups already there are
left alone. `runtime/tests/test_command_backup.py` holds these cases.

## [1.17.26] — the unattended nightly run is not given the role you chose

**Fixed: the unattended nightly run could be given the role you chose.** `nightly-consolidate.sh` starts
its headless run from inside your Permanence folder, and session hooks are wired for every session. With
a role set (in `runtime/.role`, or in `PERMA_ROLE` where the job starts), the session-start hook told a
session in that folder to read the role file and follow it for the whole session, and named a `WIP.md`
board or said to offer you one. It did so when a registry row covers the Permanence folder: a
`perma-meta` row, or the row of a stream that has a folder. A row for a folder above it covers it too
(the longest row wins), such as the `perma-meta` row for the home folder in the template's example. In
the nightly run nobody is there, and the run is meant to work alone. Now the script gives its run
`PERMA_ROLE=none`, whatever `runtime/.role` or `PERMA_ROLE` says, so the hook prints no role line and no
`WIP.md` line for it, nor its line about a role file that does not exist. Your own sessions get the role,
and that line, as before. Not confirmed: that a headless run starts the session-start hook at all; where
it does not, nothing changes. `runtime/tests/test_nightly_no_role.py` holds these cases.

## [1.17.25] — the docs, comments and commands say what the code does now

**Fixed: texts that said what the code no longer does.** No script behaves differently. One printed line
changes: the heading "Finding and talking" in `/perma-help` is now "Finding", because `/perma-list` is the
only command under it. `README.md` and `docs/TOOLS.md` now say that in a separate working clone of the
template the two git hooks run only after `git config core.hooksPath .githooks`, run once in that clone;
`install.sh` already sets it in `~/permanence`. `QUICKSTART.md` names the two hooks that exist, the
people-rule guard and the pre-push guard. `SPEC.md` lists six per-install settings files, now with
`runtime/.stale-loops`. `/perma-consolidate` no longer says the brief reads `runtime/timeline.sh`, and
`docs/TOOLS.md` has a row for that script. The summary of `/perma-shutdown` no longer says "emitted to
another stream". `/perma-consolidate-review` sets the run id before it writes it into the lock file:
before, the lock's second line held no run id (the lock itself worked: the two scripts that check it
read only its first line, the time). Comments are corrected in `install.sh`, `nightly-consolidate.sh`
and the Claude Code `wire` script, and added in the Devin and Antigravity `wire` scripts; one test's
docstring is corrected. `runtime/tests/test_consolidate_review_log_commit.py` holds the lock case.

## [1.17.24] — the project you registered last is found when the registry does not end with a line break

**Fixed: the project you registered last could read as not registered.** Each row of
`_meta/REGISTRY.md` is one line. When the file did not end with a line break, the three scripts that
read it (`resolve-stream.sh`, `resolve-path.sh` and `list-streams.sh --check`) stopped before its last
line, and the last row is usually the one just added. A session opened in that project then said the
workspace was not registered and offered to register it again; `/perma-startup` by name found no project
folder for the stream; and `/perma-help` gave no warning when that stream had no `PROJECT.md`. Now every
row is read, whatever ends the file. Nothing changes for a registry that ends with a line break.
`runtime/tests/test_registry_rows.py` and `runtime/tests/test_list_streams.py` hold these cases.

## [1.17.23] — an upgrade no longer deletes a file of yours that is in the way, and stops when git cannot give it a list

**Fixed: an upgrade could delete a file of yours, or record a release it had not delivered.** To write a
new file, git removes what is in its way, and `update.sh` did not look for that. If a release added
`runtime/newdir/tool.sh` and you had a file or a link named `runtime/newdir`, `--apply` removed yours
without a word. A file of yours in a folder that a release turns into a file would go the same way. Now
the new file is held for review, the output names what is in the way, and yours stays. And when an
upgrade stopped partway, it deleted a file of yours that was the same as the release's new file; now it
leaves that file alone, unless git failed while writing that very file. Two more faults were in how `update.sh` reads git's lists. A wrong value in
`diff.orderFile` or `tag.sort`, for example, makes git fail to list the changed files or the releases.
`update.sh` took that for "nothing changed" or "no release". It could then record a version whose files
never arrived, or deliver work that was not released yet. Now it stops and shows git's message. And a
file of yours, committed in a machinery folder, with a double quote, a backslash, a tab or a line break
in its name no longer stops `--apply`. `runtime/tests/test_update_untracked_files.py` and
`runtime/tests/test_update_git_settings.py` hold these cases.

The upgrade that brings you this fix still runs your old `update.sh`. If it stops on a file of yours with
such a name, rename that file, or move it out of the machinery folders, and commit; then upgrade. You need
to do that only once, and you can give the file its old name back afterwards.

## [1.17.22] — an upgrade no longer depends on your git settings, and a file name with a letter such as "é" no longer stops it

**Fixed: four git settings, and a letter such as "é" in a file name, no longer break an upgrade.**
`update.sh` reads what git prints, and some settings change that. With signed commits and
`log.showSignature` on, files you never touched were still called "customized locally". With `column.ui`
or `column.tag` set to `always`, the latest release was read wrongly. With `grep.patternType` set to
`extended`, `update.sh` could go by an out-of-date record of the last upgrade. Two faults needed no
setting. A file of your own with a letter such as "é" in its name, committed in a machinery folder such
as `design/`, was taken for one the template had deleted, and `--apply` stopped there. And when an
upgrade stopped after a release had renamed a file, the old copy was not put back. A name with a double
quote, a backslash, a tab or a line break still stops `--apply`: rename that file first.
Also, when an upgrade puts files in place but cannot commit them, it now prints the exact commands that
finish the job. Before, following its advice could leave the earlier upgrade's record in force, and the
next upgrade could then overwrite a file you had put back, without listing it.
`runtime/tests/test_update_git_settings.py` and `runtime/tests/test_update_partial_upgrade.py` hold these
cases.

The upgrade that brings you this fix still runs your old `update.sh`:

- If it stops on a file of yours with such a name, move that file out of the machinery folders, commit,
  upgrade, then move it back.
- If you have one of these settings, turn it off for that one upgrade.
- If you had `column.ui` or `column.tag` set to `always` before, look at `_meta/VERSION`. An earlier
  upgrade may have printed a success line, delivered nothing, and recorded two or more versions in a row,
  such as `v1.17.21  v1.17.20`, which is no release. Put back the version the file held before that
  (`git log -p -- _meta/VERSION` shows it), commit it, and run `--apply`.

## [1.17.21] — an upgrade that held a file back no longer calls untouched files customised; a pull request's CI skips the macOS install check

**Changed: a pull request's CI no longer runs the install check on macOS.** GitHub's macOS runners are
often short. Of 40 CI runs in December 2026, 17 had at least one macOS install job cancelled after 15
minutes because no runner was found. 11 of those were on pull requests, and 7 of the 11 were run again.
If you open a pull request here, `install-matrix` now runs on Ubuntu and Windows only. The macOS install
is still proved before every release: the push to `main` runs all three, and the release tag waits for
all of them. Nothing changes in an install.
`runtime/tests/test_ci_macos_install_leg.py` checks this from the workflow file's text; it is skipped
where `.github/workflows/ci.yml` or `.team/` is absent.

**Fixed: after an upgrade that held one of your files back, the next upgrade called files you never
touched "customized locally".** While a file you customised is held back, the recorded version stays at
the old release. `update.sh` compared every file with that old release only. So each file the upgrade had
just delivered looked like your change, and the next release that touched it held it back too. A file the
upgrade had added was listed as yours, and stayed when a release removed it. An upgrade that holds a file
back now also writes down what it did, in `_meta/UPGRADE-HELD`: the release it delivered, each file it
held with the version that file is based on, and the files it removed. The next upgrade goes by that. A
file you changed or removed since is listed for review, or kept, as before. That now includes a file such
an upgrade added and you then removed, as long as the releases still ship it: if one release drops the
file and a later one brings it back, it still returns without a question. The other files are updated, or removed
when the release removes them. Choosing "Take theirs" ends the hold for that file. The upgrade that ends
with nothing held deletes `_meta/UPGRADE-HELD` and records the new version.

If an earlier upgrade already held a file back, your install has no such record yet. You see the false
entries one last time: choose "Take theirs" for each listed file you never changed, and they do not
return. If `runtime/update.sh` is one of them, take it first, then run `/perma-upgrade` again. It is
one of them only when the earlier upgrade had brought you a newer copy of it. Found by the review of
2026-12-24 (S-2).

## [1.17.20] — /perma-unregister no longer deletes notes git does not hold; .team/ is added

**Fixed: `/perma-unregister` could delete notes that git does not hold.** For a stream folder that is a
symbolic link, or that holds a git repository of its own, git keeps only a pointer. The command's check
passed, it said "its history stays in git", and the delete then removed the notes for good. On macOS it
followed the link and deleted the folder outside Permanence. Step 2 now also checks for a link (the
stream folder itself, or a folder above it), and asks Permanence's git for every file in the stream by
name. If there is a link, or a file git does not hold, it stops before asking for a yes, and says which
and why. A gitignored file stops it too, because no revert could bring that file back; until now such
files went with the folder. That includes a `CONTENTS.md` left over from before 1.17.19. Only
`.DS_Store` still goes without a stop. The delete never goes through a link. The command file says what
to do after each stop: for a gitignored file, move it out or delete it, then run the command again; for a
link or another repository, take the notes out by hand, and it then removes the registry row and git's
entry. Found by the review of 2026-12-24 (S-1).

**Added: `.team/`, for work on Permanence itself.** The folder holds what the project team (the
bakehouse plugin for Claude Code) reads when a change is made to this repository: the binding, the
gate list, a test runner, the measure step and the tracker. No script in `runtime/` reads it,
`install.sh` does not look at it, and `/perma-upgrade` does not deliver it, so an existing install
never receives it. A fresh install made from a later release will hold the folder; it does nothing
there and can be deleted. `.team/README.md` says what each file is.

## [1.17.19] — /perma-orchestrate, the Cursor binding and CONTENTS.md are removed

**Removed: `/perma-orchestrate`.** It looked for ideas converging across streams and proposed them into
`_meta/emergent.md`. On the maintainer's machine it had not been used for about four months. Removed:
the command, the example ledger in `example/`, and its mentions in the README, QUICKSTART, SPEC,
`docs/TOOLS.md`, `perma-help` and the session-start message. See the migration note below.

**Removed: the Cursor binding.** It wired Permanence's hooks and commands into Cursor. The maintainer
does not use Cursor, and no other user is known. Removed: `runtime/bindings/cursor/`, its CI checks
and test entries, and its parts of the README, SPEC and `docs/TOOL-SUPPORT.md`. Cursor now falls under
the manual pointer, like any other tool. `design/cursor-binding.md` keeps what the work found. See the
migration note below.

**Removed: `CONTENTS.md` and `/perma-contents`.** A git hook rebuilt a `CONTENTS.md` file list in
every stream after each commit. Nothing read those files, and `/perma-contents` had not been used for
four months on the maintainer's machine. Removed: `runtime/generate-contents.sh`,
`/perma-contents`, the `post-commit` hook that ran it, and their mentions in the README, SPEC,
`docs/TOOLS.md`, `perma-help`, the session-start messages and `/perma-unregister`. `.gitignore` still
ignores `CONTENTS.md`, because existing installs hold some. See the migration note below.

**Migration notes.**

1. **`CONTENTS.md` files:** nothing makes or reads them any more, and you may delete the generated
   ones. Delete only files with the generated marker: a `CONTENTS.md` you wrote yourself was never
   committed either (`.gitignore` ignores the name everywhere), so git could not bring it back. List
   the generated ones first:
   `find ~/permanence -name CONTENTS.md -not -path '*/.git/*' -exec grep -l 'by runtime/generate-contents.sh' {} +`
   Then delete exactly those:
   `find ~/permanence -name CONTENTS.md -not -path '*/.git/*' -exec grep -l 'by runtime/generate-contents.sh' {} + | while IFS= read -r f; do rm -- "$f"; done`
2. **Cursor:** if you used Permanence in Cursor, its hooks now point at scripts that are gone. Remove
   the entries whose command contains `runtime/bindings/cursor/` from `~/.cursor/hooks.json`, and the
   `perma-*` folders under `~/.cursor/skills/`. If neither exists, there is nothing to do.
3. **`/perma-orchestrate`:** your own `_meta/emergent.md`, if you have one, is left as it is. Nothing
   writes to it any more; keep it or delete it.
4. **Removed commands in Claude Code, Antigravity and Devin** are cleaned up by the upgrade's
   install step: Claude Code's copies are moved aside as `*.perma-removed`, and the other tools'
   skill files are removed.

## [1.17.18] — programme groups are removed

**Removed: programme groups (`/perma-register-group`).** A group let several repos report into one
shared plan-and-status folder, refreshed by `/perma-shutdown`. It was not being used: on the
maintainer's machine the one group that could run had not updated its folder since 11 October, through
5 shutdowns, and another group was stood down the day it was made. Removed: `/perma-register-group`,
the group step in `/perma-shutdown` (its later steps move up one number), the group questions in
`/perma-unregister`, `templates/programme-task-doc.md`, the example `_meta/GROUPS.md`, and the
"Reporting outward" part of `perma-help`. SPEC's invariant 8 is kept as a "removed" line, so the
numbers of the others do not change. See the migration note below.

**Migration notes.**

1. **`_meta/GROUPS.md` is no longer read.** If you have one, you may delete it; `/perma-help` names it
   while it is there. Nothing else changes in Permanence.
2. **Your programme folders and task docs are yours, and are left as they are.** They live in your own
   repos (for example `docs/programme/`), or in a stream's `repo/programme/` folder. `/perma-shutdown`
   no longer runs a group's task doc. To keep a programme folder up to date, follow its task doc by
   hand, or delete the folder if nobody reads it.

## [1.17.17] — the nightly run loses three grants, and the last review fixes

**Fixed: from a source with no tags, an upgrade recorded the text `FETCH_HEAD` as your version.** On
the next run that name meant whatever had just been fetched, so your recorded version and the new
template were the same commit, and every later template change looked like your own edit. Now the
commit id is recorded. A source with tags, such as the public template, was not affected. Not fixed:
an install whose recorded version is a tag its source does not have still holds every changed file
for review. Found by the 2026-12-04 whole-repo review (S-23).

**Fixed: two kinds of registry row failed with no sign.** A path or stream written in backticks in
`_meta/REGISTRY.md`, as Markdown invites, matched nothing, or came back with its backticks. Backticks
are now ignored in both columns, by every reader of the registry. A row naming a stream that has no
folder made the session hooks tell Claude to read files that do not exist; now they say the folder is
missing and how to fix it. Not fixed: a row whose letter case differs from the working folder still
matches nothing. Found by the 2026-12-04 whole-repo review (S-24).

**Changed: the context meter warns for a model it does not know.** It used to print nothing for a
model not in its table, so a new model family ended the warning with no sign. Now it warns from 400k
tokens, the default's ceiling, and says it does not know that model's window. From the 2026-12-04
whole-repo review (S-32).

**Fixed: the unattended nightly run could create folders anywhere.** It was allowed
`mkdir -p ~/permanence/.consolidation`, and a grant matches by prefix, so it also allowed
`mkdir -p ~/permanence/.consolidation /any/other/folder`. The nightly script already makes that folder
before the run starts, so the grant is removed.

**Fixed: the unattended nightly run no longer has `date` or `ls`.** Both were granted, and with a
shell redirect either could write a file (`date +'<any text>' > <any file>`). Whether Claude Code's
permission check lets such a redirect through was not tested; the grants are gone either way. The
nightly script now makes the report's run id and passes it to `/perma-consolidate`, which skips its
own `ls` check when given one, because the script has already checked the folder. A run you start
yourself works as before.

## [1.17.16] — the events system is removed, Linux works, and fixes from the 4 Dec review

**Changed: QUICKSTART no longer offers an install folder other than `~/permanence`.** It said to
override the folder with `PERMA_DIR` "if you genuinely need it elsewhere". Nothing passes `PERMA_DIR` to
the hooks or the nightly job, so such an install was reported as wired, and then its hooks and nightly
job found nothing and did nothing, with no message. Supporting another folder fully is a larger job
(the installed commands also name `~/permanence`), and no install needs it, so QUICKSTART now says
the folder must be `~/permanence`. `PERMA_DIR` stays, for the tests and CI. Found by the 2026-12-04
whole-repo review (`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-8).

**Fixed: the unattended nightly run could write any file through its `git log` grant.** The nightly
consolidation was allowed to run `git log`, and `git log --output=<file>` writes any file the account
can write, with text the caller chooses. The run reads notes that can hold pasted text from others, so
an instruction planted there could have used it. It now reads the commit timeline through a new
`runtime/timeline.sh`, which takes only a count, and is granted that script instead of any `git`
command. `/perma-consolidate` calls the script too, and SPEC's sentence on the grant says so. Found by
the 2026-12-04 whole-repo review (`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`,
S-15). Whether Claude Code's permission rule actually let `--output` through was not tested; the fix
closes the gap either way.

**Fixed: an install could break the last rule of a `.gitignore` with no final newline.** `install.sh`
adds three ignore rules to the end of your `.gitignore` when they are missing. If the last line had no
final newline, the new rule joined onto it: `_personal/secrets.env` became
`_personal/secrets.env__pycache__/`, so that file was no longer ignored. Now a final newline is added
first. Found by the 2026-12-04 whole-repo review (S-22).

**Removed: the events system (`/perma-emit`).** It let one session send a note to another through a
shared outbox file and two hooks. Claude Code sessions now message each other directly, and the events
system was barely used: 5 notes between sessions from 30 August to 7 December on the maintainer's machine, none
after 18 November. Removed: `/perma-emit`, `emit-event.sh`, `events-listen.sh`, `stop-listen.sh`, the
install text for their hooks, and the `perma-help` lines. The nightly run no longer sends its failure
alerts as events; each alert already had a matching line in the nightly log, which `/perma-brief`
reports. The rules for messages between sessions (send a pointer, not the content; never copy a message
into a repo; a message is not the owner's approval) are now in the PM role. The 2026-12-04 review's fix
to the listeners (S-25) goes with them. `perma-help` now warns if `~/.claude/settings.json` or
`settings.local.json` still names the removed scripts. See the migration note below.

**Fixed: `shutdown-nudge.sh --install <time>` did not check the time.** `5pm` failed partway through
writing the scheduler file, which left it half written. `24:00`, `7:5` and `17:60` were scheduled as if
they were valid. Now the time must be `HH:MM` (24-hour), the same test `install.sh` uses for
`.consolidate-time`. A bad time schedules nothing, says what is expected, and exits 2. Found by the
2026-12-04 whole-repo review (S-27).

**Fixed: an edit you made to an installed command was lost on the second install.** Every install
copied each installed command to `<name>.perma-bak` before replacing it. The first run saved your edit
there; the second run replaced that backup with the first run's fresh copy. Now a command is backed up
only when the installed copy differs from the version about to be installed, and an existing backup is
never overwritten: a second one gets a timestamp. Runs with nothing changed make no backups. Found by
the 2026-12-04 whole-repo review (S-28).

**Removed: `runtime/migrate-from-brain.sh`.** It moved a pre-rename `~/brain` install to `~/permanence`.
No install still needed it, and it could stop half-way: its check for uncommitted changes ran after it
had unloaded the old jobs and moved the folder, and the "re-run" it advised then found nothing to
migrate. `docs/UPGRADE.md` now gives the same steps to do by hand. Found by the 2026-12-04 whole-repo
review (S-17).

**Fixed: three gaps on Linux.** QUICKSTART says Permanence works on Linux; the 2026-12-04 whole-repo
review found three places where it did not:

- **The nightly consolidation never ran (S-9).** It used two macOS-only tools: an idle-time probe, so it
  waited its full 180 minutes and failed every day, and `caffeinate`. Both now apply on macOS only; on
  Linux the run starts at its scheduled time.
- **A crontab that could not be read was replaced (S-29).** Scheduling treated "could not read it" like
  "no crontab yet", so it would have replaced every job in it with Permanence's one line. Now an
  unreadable crontab is left as it is, with a FAILED line; removing a job does the same.
- **`CONTENTS.md` dates were wrong under GNU `stat` (S-21).** `generate-contents.sh` tried the macOS
  form first, which GNU `stat` reads as "filesystem status", and used that output as the date. The
  form is now chosen once.

**Changed: QUICKSTART says Windows is untested.** Two known Windows gaps (S-20, S-30) stay recorded
for later.

**Migration notes.**

1. **If you switched on event delivery, remove its two hooks.** Look in `~/.claude/settings.json` (and
   `~/.claude/settings.local.json`) for hook entries whose command ends in `runtime/events-listen.sh`
   (under `UserPromptSubmit`) or `runtime/stop-listen.sh` (under `Stop`). Delete those entries. Until
   you do, each one fails on every prompt or every stop, because its script is gone. If neither file
   names them, there is nothing to do. `/perma-help` names the file if either still has them.
2. **Old files you may delete.** `_meta/events.jsonl` and `_meta/.events-seen/` are no longer read. They
   are ignored by git, so keeping them does no harm.

## [1.17.15] — `/perma-consolidate-review` commits its LOG entry on main, and only that file

**Fixed: `/perma-consolidate-review` was unclear about where its LOG entry is committed.** Phase 5 step 1
said to commit the root `LOG.md` entry "on the working branch". By then the audit branch is merged and
deleted, so the only branch left is `main`, and the step gave no paths: a commit with no paths takes
anything another session staged after the merge. Now the step names `main` and gives the stage and
commit commands for `LOG.md` alone. The same gap `/perma-shutdown` and the register commands had.

## [1.17.14] — the install reports an unscheduled nightly job; commands commit only what they wrote

**Fixed: `/perma-register` and `/perma-register-group` could commit someone else's staged work.** Step 6
of each said to commit with no paths, and a commit with no paths takes everything already staged. So
another session's staged edit in Permanence, or the repo owner's own staged work in a group's target
repo, went into the register commit. Now step 6 of each gives the commands, and each commit names the
same paths it stages. Found by the review of the `/perma-shutdown` fix, which had the same gap.

**Fixed: the install said the nightly job was scheduled when it was not, and always reported success.**
`schedule_task` returned success on every path: when it skipped a scratch HOME on purpose, when the job
belonged to another Permanence, and when the scheduler itself refused the job (`launchctl bootstrap`,
`crontab` or `schtasks` failing). So `install.sh` always printed "nightly consolidate: daily at 05:30"
and `done.`, and it always exited 0, so `update.sh` printed "✅" after an install that had printed
"done, WITH FAILURES". Found by the 2026-12-04 whole-repo review
(`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-16).

Now:

- `schedule_task` returns 0 when the job is scheduled, 2 when it was skipped on purpose, and 1 when the
  scheduler refused it. A refusal now prints `FAILED`, not `WARN`.
- `install.sh` prints "daily at …" only when the job was scheduled. Otherwise it prints "NOT scheduled",
  with "skipped" or "FAILED". A refusal counts as an install failure; a deliberate skip does not.
- `install.sh` exits 1 when it ends "done, WITH FAILURES".
- `update.sh` still commits the upgrade, then says that `install.sh` reported a failure, and exits 1.

**Fixed: `/perma-shutdown` could commit another session's staged edit.** Step 5 said to stage only this
stream's files, then commit, with no paths on the commit. A commit with no paths takes everything
already staged, so an edit another session had staged elsewhere in Permanence went into
`shutdown(<stream>)`. Now step 5 gives both commands, and the commit names the same paths it stages.
The same gap `/perma-unregister` had, found by the review of PR #61.

## [1.17.13] — `/perma-unregister` commits only the stream it removes

**Fixed: `/perma-unregister` swept other streams' uncommitted edits into its commit.** Step 6 staged with
a bare `git add -A`. So any uncommitted edit in another stream was committed under
`unregister <stream>`. Reverting that commit, the documented way to bring the stream back, would then
also undo those other edits. Nothing was lost (the edits stayed in the commit), but they were tangled
up with the removal. Found by the 2026-12-04 whole-repo review
(`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-19).

Now step 6 stages only the removed stream's folder and `_meta/REGISTRY.md`, plus `_meta/GROUPS.md` if
you said yes to that separately, and commits with those same paths. A commit with no paths takes
everything already staged, so naming the paths keeps out an edit another stream had staged earlier.
Step 2 now also stops if `_meta/REGISTRY.md` or `_meta/GROUPS.md` has an uncommitted edit, such as a
registration not yet committed, because that edit would go into this commit too.

**Corrected wording:** the command said it deletes the stream "and its history", and asked
"Delete `<stream>` and its history?". History is not deleted: it stays in git, which is why reverting
the commit works. The confirmation question now says so.

## [1.17.12] — a link that cannot be written is named at the end of the install

**Fixed: one warning from 1.17.11 was easy to miss.** When `CLAUDE.md`, `AGENTS.md` or `GEMINI.md` is a
link into a folder that does not exist, the install leaves the link as it is and prints a warning. The
file then has no Permanence block at all. That warning printed only once, in the middle of the install
log. Now the install's final summary names it too, in the same "NEEDS ATTENTION" line as a malformed
`perma:begin`/`perma:end` marker. Found by the review of PR #59.

## [1.17.11] — a linked CLAUDE.md, AGENTS.md or GEMINI.md stays a link

**Fixed: an install replaced a linked standing-instruction file with a plain file.** If you keep
`~/.claude/CLAUDE.md` (or Devin's `AGENTS.md`, Antigravity's `GEMINI.md`, or a global `AGENTS.md`) as a
link into a dotfiles folder, each install or upgrade replaced the link with a plain file. The file the
link pointed to stopped getting the Permanence block, and nothing said so. The new file also took the
default mode (644), not the original's. The cause: `runtime/lib/block-merge.sh` wrote a temporary file
and renamed it over the target, and a rename replaces the link itself. Found by the 2026-12-04
whole-repo review (`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-13).

Now a link is written through: the file it points to gets the block and keeps its mode, and the link
stays. If that file does not exist yet, it is made. If its folder does not exist, the link is left as it
is, with a warning. A plain file is still renamed into place, as before.

If a link of yours was already replaced: the old link target holds your file as it was before that
install. The plain file in its place holds the same text plus the block. Put the link back by hand
after comparing them.

Not changed: a plain file renamed into place still takes the default mode. A plain `CLAUDE.md` with
mode 600 comes back as 644.

## [1.17.10] — hooks work when the install path holds a space

**Fixed: every hook failed when the path to Permanence held a space.** Each binding's `wire` script
(Claude Code, Cursor, Devin, Antigravity) wrote a hook command as the bare path to a script. A shell
splits a bare path at a space, so `~/Anna Smith/permanence/runtime/session-start.sh` ran as a command
named `~/Anna`, which does not exist. Session start, the forcing read, the context meter and the
pre-compact hook all failed, while the install still printed `done.`. A space in the path is rare on
macOS and common on Windows, where the profile folder is often a full name. Found by the 2026-12-04
whole-repo review (`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-6).

Now each hook command is the path quoted for the shell. A path with no space or other special character
is written exactly as before, so an install like that sees no change. A Windows-form path, such as
`D:\a\_temp/permanence`, does count as special: its backslashes and drive colon are now quoted too.
Under bash (Git Bash on Windows) that is also a fix, because bash drops an unquoted backslash, so the
bare form named a path that does not exist. A Git Bash path such as `/c/Users/anna/permanence` holds
no special character and is unchanged. A re-run finds a bare spaced
command an earlier version wrote and rewrites it in place to the quoted form, so no hook is added twice.

Still printed bare: the by-hand instructions a `wire` script prints when `python3` is missing, and the
optional events hooks that `install.sh` prints. Neither is written to a settings file.

## [1.17.9] — the backup's plain-text copy is yours alone, and a backup finishes

**Fixed: `make-backup.sh` left a plain copy of your whole Permanence readable by other accounts.** The
script builds an unencrypted git bundle of every stream before it encrypts it. It made that file in
`/tmp` with `mktemp` (mode 0600), but `git bundle create` replaced it with a new file in the default
mode (0644). Any other account on the machine could read it until the script ended. If the run was
killed, the file stayed. Found by the 2026-12-04 whole-repo review
(`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-14).

Now the script sets `umask 077`, so every file it makes is yours alone, and it keeps all its plain-text
temporary files in one private folder (0700) that it removes at the end. The encrypted backups in
`~/Backups` are now 0600 too.

If a backup run was ever stopped part-way, look for `/tmp/permanence.bundle.*`,
`/tmp/permanence.verify.*` and `/tmp/claude.state.*`, and delete any you find. Each is an unencrypted
copy of your Permanence or your Claude state.

**Fixed: a backup could stop part-way, with no message.** The second backup file (your Claude memory
files and settings) looks for `~/.claude/projects`, `~/.claude/skills` and
`~/.claude/settings.local.json`. If any one of them was missing, the script stopped with exit 1 and
printed nothing. By then it had written the Permanence backup, but not the second file, and it had not
pruned the old backups. Found while testing the fix above.

Now a missing path is skipped and the run finishes. A real failure, such as a folder that cannot be
read, still stops the script, and `find` prints why.

## [1.17.8] — the two git guards no longer go quiet

**Fixed: the pre-push guard let some private words through.** The guard stops a push to the public
template when the push would add a word from your private-words list. It took file names only from the
lines of the diff, so it never saw the name of a renamed file, an empty file or a binary file. It never
read an annotated tag's message, nor the author, committer or tagger, so an employer's email domain
went through. A private-words file saved with Windows line endings matched nothing, so the whole guard
was off without a message; a byte-order mark at the start of the file hid the first pattern. A
textconv driver in your git settings could hide every added line. Found by the 2026-12-04 whole-repo review
(`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-10 and S-12), and by the review of
this release's pull request (identities, the byte-order mark, textconv).

Now the guard reads the name of every file a commit adds or changes, the author and committer, and
an annotated tag's tagger and message. It ignores textconv drivers. It removes carriage returns and a
leading byte-order mark from the words file before it reads the patterns. The content of a binary file
is still not read (a short pattern would match random bytes in an image); its name is. Renaming a file so
that a private word leaves its name is still allowed. With `PERMA_DIR` set, the guard looks for the
words file under that folder, as the other Permanence scripts do.

**Fixed: the people-rule guard checked nothing under some common git settings.** The pre-commit guard
read file names from the diff's `+++ b/<path>` lines. With `diff.noprefix`, `diff.mnemonicPrefix`,
`diff.dstPrefix` or `diff.external` set, no line had that form, so every added line was dropped and
the commit went through. An added line whose text starts with two plus signs and a space also looks
like a `+++` line, and the guard skipped the rest of that file. A textconv driver, or a `-diff`
attribute that makes git treat a Markdown file as binary, also hid its lines. Found by the same review
(S-11) and the review of this release's pull request.

Now the guard sets the diff's prefixes itself, uses git's own diff, ignores textconv drivers and
reads every Markdown file as text. It reads a `+++` line as a
file name only in a file's header, before the first change.

## [1.17.7] — a new install takes the latest release, not `main`

**Fixed: an install made between releases was told it had customised files it never touched.** The
install command in QUICKSTART and README cloned `main`. `main` often holds changes that no release
includes yet, but the new install recorded the last release in `_meta/VERSION`. `/perma-upgrade`
compares your files with that release, so it read the template's newer files as your edits. At the
next release that changed one of them, it asked you to settle a conflict you never made, and held
your recorded version back until you did. Found by the 2026-12-04 whole-repo review
(`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-4).

Now the install command checks out the latest release tag before it removes `.git`, so a new
install's files are exactly the release it records. If no release tag can be found, the command
stops before removing anything. Releases are still cut when there is something to release; `main`
may run ahead of them.

If you installed from `main` between releases: `/perma-upgrade` may list files as yours that you
never edited. For each one, taking the template's copy is safe.

## [1.17.6] — an upgrade leaves your uncommitted files alone

Two defects in `update.sh --apply`, found by the 2026-12-04 whole-repo review
(`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-2 and S-7):

- **Fixed: a file of yours that was never committed could be overwritten and lost.** If you had a new,
  uncommitted file under `runtime/`, `docs/`, `design/` or `templates/`, and a release added a file at
  the same path, the upgrade replaced yours with the template's. Git had no copy, so it was gone, and
  the dry run listed the path as a plain addition. Now the dry run names such a file, and it is flagged
  for review in `/perma-upgrade` like any other conflict, unless it already holds exactly the
  release's content. `/perma-upgrade` moves your file to a place you choose before taking the
  template's copy.
- **Fixed: the upgrade commit swept in your untracked files.** It staged everything under the
  machinery paths with `git add -A`, so a half-written note in `design/` or a per-install setting such
  as `runtime/.role` was committed as "machinery refreshed". Now it stages only files git already
  tracks. Files committed this way by earlier upgrades stay in your history; nothing needs undoing.

Also: every `git add` in the upgrade is now checked. If one fails, the run stops with git's message
instead of going on to report "Already up to date".

## [1.17.5] — an upgrade that fails says so

**Fixed: `update.sh --apply` reported success after git failed.** Two defects, both found by the
2026-12-04 whole-repo review (`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-3 and S-5):

- **A failed checkout was hidden.** If git could not write the release's files (a common cause is a
  stale `.git/index.lock` left by a git process that was stopped), the error was discarded.
  `install.sh` still ran, `_meta/VERSION` named the new release, and the files that never arrived
  were then treated as files you had customised, so no later upgrade delivered them. Now the run
  stops before `install.sh` and before the version is written, shows git's message, and says what
  to do. If git wrote some files before it failed, they are put back as they were, so the next run
  starts clean; a file git never wrote is left alone. The same applies when git cannot remove the
  files a release deletes.
- **A failed commit printed "✅ … committed".** If the upgrade's commit failed (a blocking
  pre-commit hook, no git identity, a locked index), the run still printed the success line and
  exited 0, leaving the changes staged and the next run refusing over them. Now it shows git's
  message, says the changes are staged and not committed, prints the command that finishes the
  commit, and exits 1.

If you hit either case on an earlier release:

- A failed commit leaves the upgrade staged. `git -C ~/permanence status` shows it; commit it by
  hand, then run `/perma-upgrade` again.
- A hidden failed checkout shows up later as machinery files `/perma-upgrade` calls customised
  when you never edited them. `git -C ~/permanence diff "$(cat ~/permanence/_meta/VERSION)" --
  runtime .githooks` lists every file that differs from your recorded release; for one you never
  edited, `git -C ~/permanence checkout "$(cat ~/permanence/_meta/VERSION)" -- <file>` takes the
  release's copy. Commit it.

## [1.17.4] — the pre-push guard checks a force push over a branch moved elsewhere

**Fixed: the private-words guard let a force push through unchecked.** When the public branch had
been moved by something other than this clone (the host's "Update branch" button, a merge on the
host, a push from another machine) and the owner pushed with `--force` or a `+refspec` without
fetching first, `.githooks/pre-push` listed the new commits from a remote tip the clone did not
have. That listing failed, its error was discarded, and no commit was scanned, so a private word
could reach the public repository. (`--force-with-lease` without a fetch was already safe: git
refuses it.) Now the guard scans every commit the clone's copy of the remote lacks in that case,
and if the commits cannot be listed at all it stops the push and says why. Found by the
2026-12-04 whole-repo review (`.claude/axis/runs/2026-12-04-permanence-whole-repo-two-pass/`, S-1).

Also from the pull-request review:

- Once a push is known to go to the public template, every failure inside the guard now stops it.
  Before, a failure to make its temporary folder let the push through unchecked.
- A push that names the URL instead of the remote is matched to the remote with that URL, so
  commits already public (for example, ones pushed earlier with `PERMA_PUSH_PRIVATE_OK=1`) are not
  reported again as new.

## [1.17.3] — a scratch HOME no longer changes your scheduled nightly job

**Fixed: an install or upgrade run with `HOME` set to a temp folder replaced the account's real
nightly job.** launchd (macOS) and cron (Linux) keep one job list per user account, whatever `HOME`
says. On macOS, a test install or an upgrade tried out in a temp folder unloaded the real
`perma-consolidate` job and loaded one pointing at the temp copy. The guard that stops one Permanence
taking another's job could not see this: it looks for the job's file under `HOME`, and a temp `HOME`
has none. On Linux the guard reads the account's crontab and saw the real job, but where none existed
yet, a temp install added one pointing at the temp copy. Now `schedule_task` and `unschedule_task` do
nothing when `HOME` is not the account's home folder (read from the user database), and say so. A `HOME` that is a link
to the home folder counts as the home folder. Not checked on Windows, or when the home folder cannot be
found; both act as before.

If you ran a test or a trial upgrade with a temp `HOME` before this release, check that your nightly
job runs from your own Permanence. Re-running `runtime/install.sh` from your Permanence points it back
there.

## [1.17.2] — `/perma-find`: a name joined by punctuation is found

**Fixed: a name joined by a dash, an underscore, a slash or other punctuation was missed in file
contents, with no warning.** v1.17.1 joined the words of a subject, inside a file, only by whitespace
(raw or escaped). File names already allowed `_`, `.` and `-`. So `[notes](alice-smith-notes.md)` in a
note, or `/x/alice_smith/` in a path, held the name and perma-find found nothing there. Each review had
found the next missing joiner; this release replaces the list with one rule, the same for contents and
names. Two words of a subject are joined by any run of:
- whitespace (a line break and a non-breaking space included);
- any punctuation character: Unicode category P, so `-`, `_`, `/`, `.`, `'`, `—`, `–`, `·` and the rest;
- any other ASCII character that is not a letter or digit: `+`, `|`, `~`, `$`, `<`, `=`, `>`, `^`, `` ` ``;
- the escaped and file-read forms v1.17.1 added, and now JSON's escaped form of any non-ASCII
  punctuation too (`—`, `’`: `json.dumps` writes every non-ASCII character so by default).

It holds in every encoding perma-find reads, in the working tree and in git history. The change only
adds matches: every earlier guard row passes unchanged; 11 new guard rows (link, path, slash, dot, plus,
pipe, em dash, middle dot, UTF-16, Windows-1252, JSON) each fail on v1.17.1; on 3,000 fuzzed files no file lost
a match and about twice as many were found. Speed: unchanged (a 5,600-entry store with history: 12.9 s before and after).

One count can fall: in a file inside a git folder, two overlapping matches of a subject with a repeated
word were each counted before, one by the contents rule and one by the name rule ("Bo Bo" in
`Bo_Bo Bo`: 2), and are counted once now (1).
The file is still listed.

Two faults in the first build of this release were found in review and fixed before release: a long
run of backslashes (JSON inside JSON) made the match slow down exponentially, and the pre-check could
stop inside a run of multi-byte joiners ("…" twelve times) and miss the second word. Each has a test:
every joiner, 12 in a row, in each encoding, gives the same result with and without the pre-check; a
run of 40 doubly escaped line breaks finishes in 0.5 s (the test allows 30 s).

A third was found in the pull request's review and fixed: a backslash joined two words even where it
starts a JSON escape, so the escape's letter began the second word (`"Bo\tom"`, a TAB then "om", matched
"Bo Tom"). A backslash now joins only where it is not followed by `b`, `f`, `n`, `r`, `t`, or `u` and four
hex digits. `C:\Sam\Nancy` and JSON inside JSON (`\\n` between the words) still match. A Windows path
whose next folder starts with one of those letters (`sam\nancy` for "Sam Nancy") does not; v1.17.1 did
not find it either.

Over-matching grows: any joiner now joins, so a match can cross a comma ("attendees: Sam, Lee and
Ann" matches "Sam Lee"), the end of a sentence ("I met Sam. Lee said hi."), adjacent table cells
(`| Sam | Lee |`) or folders in a path: `acme/sam/lee.md` is listed under "File names that match" and as
a path rename, though neither `sam` nor `lee.md` holds the name. For a find tool an extra match is the
safe direction; read these before acting on them. "Alice.Smith" and "Alice—Smith" match too. Still not
matched: HTML entities (`&nbsp;`) and %-encoding (`%20`).

## [1.17.1] — `/perma-find`: names in JSON and file-read text are found, and terms stay out of shell history; the PM role watches agent spend

**Fixed: a name that wraps in JSON or in file-read output was missed, with no warning.** v1.17.0 joined
the words of a subject only by raw whitespace. Claude Code's transcripts are JSON lines, where a line
break is the two characters `\n`. Its file-read output starts each line with spaces, the line number
and a TAB ("→" in older versions). So a two-word name that wraps in a note was saved as
`First\n    13\tLast` wherever a file-read output of the note was saved, and perma-find found nothing
there. Words are now also joined by:
- JSON-escaped whitespace: `\n`, `\r`, `\t`, `\f`, and the `\uXXXX` form of any whitespace
  character in either case of hex (`\u0020`, `\u00a0`, `\u00A0`). JSON inside a JSON string has more
  backslashes (`\\n`); any number match.
- A line break, then the line-number prefix of the file-read output (spaces, digits, then a TAB or
  "→"). The line break, the TAB and the arrow may each be raw or JSON-escaped.

These hold in every encoding perma-find reads (UTF-8, Windows-1252, UTF-16), in the working tree and in
git history.

**Fixed: a word right after a JSON escape was missed.** A match may not touch an ASCII letter or digit.
In `\nAlice` the letter `n` touched "Alice", so a name at the start of a line in any JSON string was
not found, even as one word. The same held after `\u201c` (a curly quote mark, as `json.dump` writes
it). A JSON escape is now a word edge: it stands for one character that is not an ASCII letter.

Both fixes only add matches. Every earlier guard test passes unchanged, and each new form has a guard
row, in the working tree and in history.

**New: terms at a prompt.** Run `perma-find.sh` with no terms in a terminal, and it asks for them, one per
line; a blank line starts the search. The terms then stay out of shell history. A term typed on the
command line is saved there. With `-`, it reads terms from standard input, one per line, to its end, and
adds them to any terms on the command line (`printf '%s\n' "Alice Smith" | perma-find.sh -`). A term
read there that is not valid UTF-8 stops the run (exit 2), since it would match nothing. With no terms, no `-` and no
terminal, it prints its usage line and exits 2: it never waits on standard input unasked, so a caller
whose input stays open (ssh, a script) cannot hang it. Terms on the command line still work, and
`--people` is unchanged.

**Changed: a folder named for the subject is listed once.** Every path inside a matching folder matches
too, so the name lists repeated the folder for every entry inside it. The folder is now listed once,
with a count of the entries inside it. A path whose own name holds a term is still listed on its own
line, in "File names that match" and in the erasure tool's rename list.

**Fixed: the "Named, not searched" count.** It counted binary files too, which are searched as raw bytes
and also named. The heading now counts only the items not searched, and gives the searched ones apart:
`Named, not searched: 2; searched and also named: 2`. The "Searched:" line uses the same count.

**Tests.** The random-tree test's NFC/NFD twin was never planted, on any file system: its check for
the other Unicode form found the first twin itself. The check is now by exact bytes, so the twin is
planted where the file system keeps both forms (CI's Linux job), and the test asserts it was.

**PM role: watch an agent's spend.** An agent cannot see its own token use, so a brief's stop line was a
guess, and agents' own counts ran well under the harness's. The PM role (`runtime/roles/pm.md` §1) now reads
the size of the agent's transcript file while it runs (about 9 bytes per token), and tells the agent to
stop and write up at its stop line.

No migration notes: nothing in your streams has to change.

## [1.17.0] — `/perma-find`: where does a person appear?

**New: `/perma-find`.** It shows where a person (or any string) appears in Permanence. It is read-only.
It is for minimisation, and for finding everything before an erasure.

**What it searches.**
- Every file git lists: tracked, new and ignored. There is no exception by name, suffix or kind:
  `.DS_Store`, `*.lock`, `__pycache__/` and `*.pyc` are searched like any other file.
- The same in each nested repository: a gitlink, an untracked repository, or one inside a tracked folder.
- Every name on disk: every file, folder, link and special file, `.git` folders included, with or
  without `--history` (so branch, tag, stash and worktree names too). A link's target text too.
- With `--history`: every object in each git store. A git store is a `.git` folder, a bare repository,
  or a submodule's store in `.git/modules`, even a deinitialised one. That is every old file version,
  every old file name, every commit message and author line, the stash, the reflog and dangling
  objects. It also searches every other file in each git folder: config, refs, logs, messages.
- Without `--history`, the git folders are named as one counted line.

**Every entry on disk is accounted for.** Every entry under Permanence has its name matched, and every
file is searched or named, `.git` folders included. An entry is identified by the exact bytes of its
path, so two names that differ only in Unicode form are two entries.
- Every file goes through one step. A link is never followed. A FIFO or other special file is named
  and never opened. A binary file is searched as raw bytes and named.
- `find`, a separate program, lists the disk twice: every entry, and every file. The first list is
  checked against the names matched, the second against the files searched or named, both ways. The
  records are made where each action happens, not from a label. A WARNING line lists every difference.
- A folder that cannot be read, or can be listed but not entered, is named and its name is matched.
  A "Not readable:" line lists it.
- A pack git cannot fully read is also searched as raw bytes.
- A loose-object file git cannot read is searched as raw bytes. A store with a FIFO or another special
  file among its objects is not given to git, which would block; the store is named.
- `--people` decodes PEOPLE.md line by line (UTF-8, else Windows-1252), so one Latin-1 line does not
  garble the rest.
- `--people` reads a PEOPLE.md link at its target if that is inside Permanence. A link leading outside
  or to nothing is named, not read.
- A worktree inside Permanence is a nested repository. Its store is the main repository's.
- An object that git's folder listings refer to but that is missing is not reported.

**What counts as a match.**
- Bytes in UTF-8, Windows-1252 (Latin-1), UTF-16 LE or UTF-16 BE.
- JSON's `\uXXXX` form of a non-ASCII letter.
- Any case, letter by letter, non-ASCII letters too. It is not full case folding: "ß" does not match "SS".
- An accented letter composed or decomposed.
- Words joined by any whitespace, a line break or a non-breaking space. A lone CR is a line break too, for
  line numbers and snippets.
- A straight or a curly apostrophe.
- Whole words: a match may not touch an ASCII letter or digit. "_" is a word edge. This can over-match:
  a Latin subject next to an accented letter matches too ("Jo" matches in "Joëlle").

**What it names but does not search.**
- Links. A link is never followed. Its target text is matched like a file name. A link leading outside
  Permanence is named. A link to nothing is named with its target.
- Binary files: NUL bytes, compressed formats, git packs, bundles and zlib. Their raw bytes are
  searched; what is compressed inside is not seen.
- Files it cannot read, and git stores git cannot fully read.
- Without `--history`, the files in git folders, on one counted line (each one's name is still matched).

**For the erasure tool (perma-forget, planned).** It flags files with NUL bytes, file names that match,
and every nested repository. Each needs different handling when erasing.

`/perma-forget` (erasure) is not in this release. v1.16.0 said the two would ship together; perma-find
ships alone because it is useful on its own, for minimisation. perma-forget comes in a later release.

**Complete output.** Every list shows its count. `--all` shows every item of every list. The last line
counts the files and objects searched, the items named, and the repositories.

No migration notes: nothing in your streams has to change.

## [1.16.1] — a v1.16.0 test failed inside installs without `example/`

**Fixed: one test error in a real install.** v1.16.0's data-protection tests read the two example
streams. An install whose owner deleted `example/`, as the README advises, has none, so running the
suite in place gave one error. The tool itself was not affected. The test is now two: the template's
placeholder is always checked; the examples are checked only where `example/` exists.

**CI now runs the suite in a copy with no `example/` too**, the shape of a real install, so a test that
needs it fails in CI instead of on an owner's machine. This is the second time (after v1.13.4).

No migration notes: nothing in your streams has to change.

## [1.16.0] — data protection: check the basics

**New: `/perma-dp-check` — are the basics in place?** Eight checks of this machine, each ✅ fine,
⚠️ look at it, ❌ a real gap, or ❓ can't tell, with a fix for each non-pass. A check prints ✅ only for
what it checked where Permanence itself lives; anything else is ❓ or ⚠️.

1. disk encryption of the volume that holds Permanence (FileVault on macOS, LUKS on Linux, BitLocker on
   Windows); still encrypting is ⚠️, not ✅, on Windows and on a Mac's startup disk (for another Mac
   volume, the check reads only whether FileVault protects it);
2. not inside a cloud-synced folder it knows by name (iCloud, Dropbox, OneDrive, Google Drive, Box,
   Nextcloud, ownCloud, pCloud, MEGA, Sync.com, Syncthing, Seafile, Tresorit, Proton Drive);
3. folder permissions: only the owner can open `~/permanence`, by its mode and its access-control list;
4. no remote can receive pushes, in Permanence's repository or any repository inside it: every push
   address of every remote, and branch settings that name an address; a push address passes only when
   it is exactly the disabled value the template sets on `_machinery`;
5. no link inside Permanence leads outside it (the other checks look at `~/permanence` itself);
6. an age-encrypted backup in `~/Backups` at most 7 days old, and no unencrypted one beside it (Time
   Machine and other copies are not checked);
7. each stream's `Data protection:` record (below), for every stream that has a PROJECT.md;
8. `git filter-repo` installed, which erasing a person's data from git history needs.

It changes nothing. It is not legal advice: whether a stream's personal data belongs in Permanence at
all is for whoever owns data protection for that work.

**New, optional: a `Data protection:` line in PROJECT.md.** For example `Data protection: no third-party
personal data.` or `Data protection: client personal data; authorised YYYY-MM-DD by <role>; basis:
<contract>.` The PROJECT template carries a placeholder, and both example streams carry a line.
It counts when written as its own line, bold, quoted or as a list item; not inside a code block (in a
block quote too) or an HTML comment, and not without the colon. `/perma-dp-check` lists streams without one. `/perma-help`
shows the new command under "Data protection".

**Coming in v1.17.0:** `/perma-find` (where a person appears in Permanence) and `/perma-forget` (erase
or correct a person's data, history included), released and reviewed together.

No migration notes: nothing in your streams has to change. Run `/perma-dp-check` after upgrading to see
where you stand. It will list every stream without a record, including the two example streams if your
install still has `example/`: an upgrade does not update `example/`, so its new lines never arrive.
Delete `example/` once you have your own streams (the README says the same), or add a line to each.

## [1.15.0] — stale open loops come back in the morning brief

**New: `/perma-brief` has a "Stale loops" section.** Permanence wrote loose ends down accurately, but
nothing brought an old one back. The brief and `/perma-startup` show current state and next actions,
so a loop with no next action never appeared in either. In one real stream a supplier document sat
"not yet read" for 8 weeks, and a question had no owner for 7, until an outside question needed both.
A new script, `runtime/stale-loops.sh`, lists:

- open questions in `QUESTIONS.md` (table rows, bullets, numbered items, or a heading that is itself a
  question) and board rows in the Now, Blocked and Parked sections of `WIP.md`, when they are more than
  14 days old;
- any of those, and any LOG line, carrying a `by: YYYY-MM-DD` date that has passed;
- LOG paragraphs that say "not yet read", "still unconfirmed", "probably overtaken" or "no owner", or
  a name followed by "to confirm" ("Sam to confirm"), when their entry is more than 14 days old. A plain
  "to confirm" ("re-ran the suite to confirm nothing moved") is finished work, and a bare "unconfirmed"
  is usually a description, so neither counts. On a real install this kept 3 real loops of 13 phrase
  matches and dropped 7 that were not loops.

An item is closed by a `[CLOSED` mark in its own text (a mark in one of its sub-bullets closes only
that sub-bullet), a done task box `- [x]`, or text that opens struck through. A section is closed
when its heading starts with "Closed" or "Answered", and its sub-headings stay closed. Text in an HTML comment or a fenced code
block is never read. The brief shows at most 10, and at most 3 from one stream,
oldest first, then a count of the rest, then three choices for each: close it, give it an owner and a
date (`owner: X, by: YYYY-MM-DD`), or park it on purpose (a `by:` review date and the reason). The brief
changes no file; the owner chooses in the session that follows. `/perma-startup` gives one line for its
own stream: the count and the oldest item.

**How age is found.** A LOG line is as old as its entry's date. A question is as old as the committer
date of its oldest line: how long it has been open. A board row is as old as its newest line: how long
since anyone touched it. Both come from `git blame -w -M`, so a block of rows moved inside its file
keeps its age. The committer date changes on an amend, a rebase or a cherry-pick, so an age can come
out too young, never too old. It comes out too young when every line of an item was rewritten, when it
moved to another file, when a short row moved on its own, for uncommitted lines (0 days), and on an
install with short history. The marker phrases are matched as words, so a LOG line that quotes one, or
that says it was done in other words, is still listed: close it with a mark. On one real install, whose largest board file has nearly 900 commits, a run takes 5 to 9 seconds.

**New, optional: `owner:` and `by:` on an open item.** Nothing requires them, and no stream needs
changing. With a `by:` date the script checks the date instead of the age.

**One edit to an old LOG entry is now allowed** (SPEC.md invariant 2): adding `[CLOSED YYYY-MM-DD: …]`
to a paragraph that left a loop open, once it is closed. Without it, a matched LOG line would come back
every morning.

**Never silent by mistake.** The script prints nothing only when it is switched off. If `python3` is
missing, or the check fails, it prints one line saying the loops were not checked.

**The setting.** `runtime/.stale-loops` holds a whole number of days (1-3650) or `off`. Anything else
means 14. `/perma-help` shows the value in use.

No migration notes: nothing for your streams to do.

## [1.14.0] — the drift count reaches the context meter, and a lower line on 1M windows

**New: the drift count is a signal the meter reads.** v1.13.0's drift count was a rule only: the
agent counted its own errors and, at 5, was to recommend stopping. No hook could see the count, so
the stop depended on someone noticing. In one long session the count reached 12 at about 40% of a 1M
window, and the meter, which spoke at 60%, never fired. Now the Claude Code rule asks the agent to
write the marker `[drift N]` on a line of its own each time the count rises, and in every reply once
it is 5 or more, so the marker stays inside the meter's 8 MB read. On every prompt the context meter
finds the latest marker line in a main-thread reply since the last compaction. A marker line holds
the marker and nothing else. Formatting around it still counts: up to 3 spaces, a list mark, a
heading mark, backticks, stars or underscores, in any letter case, with or without a colon, or
written as "5/5", and with one trailing `.`, `:`, `;` or `!`. At 5 or more the meter prints its own line:
`[perma] drift count 5 since this session's start or last compaction: recommend stopping. At the next natural break, write back to the stream, if this workspace has one, then ask the owner to /compact.`
A line with any other words on it is not a marker, so an example in a sentence, a link, a table or a
bullet with other words never counts; a bullet holding only a marker does count. Nor does a marker in a `>` quote, in indented code, in a subagent's reply, in a
user message or in thinking, or inside a fenced code block. Fences are CommonMark-style, at any indent: a
closing fence is the same character as the opening one, at least as long, with nothing after it, so
a fence nested inside a longer one stays inside. To correct a wrong count, the agent writes the right
one. A compaction starts the count again from zero. The marker is read in the same backward pass as the
token count, within the same 8 MB, and needs no file, no session id and no known model. `off` in
`runtime/.context-warn` silences this line too. The other tools' instruction blocks keep the drift
rule without the marker, because no hook there reads it.

**Changed: the meter speaks earlier on a 1M window.** The default is now 60% of the window or 400k
tokens, whichever comes first: 120k on a 200k model, as before, and 400k on a 1M model (it was 600k).
A larger window never makes it speak earlier. The window is the smaller of the model's window and your
auto-compact window, as before. A number in `runtime/.context-warn` still replaces the default with
that percent of the window. `/perma-help` names the new defaults.

**Speed.** Once the meter has the last turn's count, it parses only a line that could be a compaction
boundary, or an assistant line holding the marker text. On real-shaped transcripts of 8 MB and more a
prompt takes about 40 ms, against about 20 ms before; most of that is reading the 8 MB.

**Fixed: the meter's program is read with `read`, not inside `$( )`.** bash 3.2, the one macOS ships,
scans a `$( )` body for quotes and backticks, and could fail on the program's own.

**Reviewed before release:** one adversarial pass and a narrow re-check, no ANDON. The review's P1 (a
formatted marker was ignored) and the re-check's two P2 (a bulleted example counted; a nested fence
let an example out) led to the one-line marker rule above. A stale SPEC line is corrected. A review
of the pull request found 2 P2 and 5 P3, all fixed: the docs no longer call a bare bulleted marker
safe; one trailing punctuation mark is allowed; the default no longer steps at a 500k window; a fault
in the context line can no longer drop the drift line.

**Tested:** 35 context-meter tests, 14 of them new. The two threshold tests were rewritten for the new
defaults. Each new test that expects a line fails on v1.13.4's meter.

## [1.13.4] — a v1.13.3 test no longer fails inside a real install

**Fixed: one of v1.13.3's tests failed when the suite ran inside a real install.**
`test_the_shipped_registry_gives_no_warning` read `_meta/REGISTRY.md` and took it for the template's
blank copy. Inside an install that file is the owner's own registry. Its workspaces exist on the
machine, but the test's scratch notes folder holds none of their streams, so the check rightly
warned about each one and the test failed. Permanence itself was right; only the test's input was
wrong. CI did not see it, because CI runs in the template repo. The test now writes out the
template's example row itself, and is renamed `test_the_template_example_row_gives_no_warning`.

**Tested:** the full suite passes in the template repo and in a clone of a real install with a
populated registry (112 of 112); before this fix the same clone failed this test.

## [1.13.3] — one list of streams, so every command sees the same projects

**Fixed: commands disagreed about which folders are streams (finding F20, from the v1.0 review).** The
README and SPEC say a folder is a stream exactly when it has a `PROJECT.md`. The code had three
versions of that rule. `/perma-help` counted `PROJECT.md` files two or three levels down, so it
counted `_meta` as a stream of its own. The morning brief read only `<customer>/<project>/` folders, so
it missed a stream at any other depth, such as a bare `<slug>`. `/perma-list`, `/perma-consolidate` and
`/perma-orchestrate` looked at any depth, and `generate-contents.sh` searched every folder but `.git`. So
`/perma-help`, the brief and the list could each show a different set of your projects.

**New: `runtime/list-streams.sh`, the one list.** Every stream, one per line, as its name and its
folder: every folder with a `PROJECT.md` at any depth, `perma-meta` first. `_meta` is always shown as
`perma-meta`, never under its own name, and hidden folders (`.git`, `.consolidation`) are never
searched. `/perma-help`, `generate-contents.sh` and the brief, list, consolidate and orchestrate
commands all read it now. The brief still leaves out `perma-meta`, as before. The nightly consolidate may
run it: its allow-list has the script. In an interactive session, a command asks once before it runs
the script.

- **What can change for you.** Any folder with a `PROJECT.md` is a stream, at any depth. So a project
  folder inside another stream with its own `PROJECT.md` (an archive copy, say) is now a stream of its
  own. On a fresh clone of the template, the two fictional streams in `example/` now appear in the
  brief until you delete `example/`, as the README says to. Symlinked folders are not followed, and a
  folder name with a tab or a newline is not supported.

**New: a warning for a registered stream with no `PROJECT.md`.** A row in `_meta/REGISTRY.md` links a
workspace to a stream, and session start loads that stream; but a registry row does not make a
stream, because a notes-only stream has no workspace at all. A registered stream with no `PROJECT.md`
was loaded in its own sessions and missing from every other command, with no sign of it. Now
`/perma-help` names each one, and `/perma-list` lists them last, with what to check or add.
`list-streams.sh --check` prints them. Only rows for a workspace that exists on this machine are
checked, so another laptop's rows and the template's example row give no warning.

**Tested:** 9 new tests: the list (any depth, a name with a space, `_meta` as `perma-meta`; hidden folders,
a notes folder with no `PROJECT.md`, a folder named `PROJECT.md` and a symlinked folder left out); the
count; the registry check (once per stream, trailing slashes, a symlinked stream named, a malformed row
and the example row ignored); the shipped registry gives no warning; no Permanence folder;
`/perma-help`'s count and warning; `generate-contents.sh`; the nightly allow-list; and the four
commands' text. Each fails against the code before this release.

## [1.13.2] — an upgrade from v1.13.0 or earlier finishes again

**Fixed: upgrading to v1.13.1 from v1.13.0 or earlier stopped with 2 files "left for review".** An
upgrade that brings a new `update.sh` runs its first pass with the old one. Up to v1.13.0, that old
script marked every delivered `.sh` file under `runtime/` executable, including `runtime/lib/block-merge.sh`
and `runtime/lib/role-file.sh`, which the template ships as not executable. The restarted script then
saw a local change on two files the release had also changed, held them back as "customized locally",
and left the recorded version at v1.13.0. All their content had arrived; only the executable bit
differed. v1.13.1 fixed the mark itself, but cannot protect its own delivery, because the old script
runs first.

`update.sh` now decides "you changed it" by a file's content, not its mode: a file whose only local
difference is the executable bit is not a customisation. A file that already holds the release's
content is not a conflict either; it is applied, which gives it the release's mode.

- One consequence: a mode you set by hand on a file Permanence ships is set back to the release's on
  the next upgrade that delivers that file, with no message. `install.sh` already did this for
  `runtime/*.sh`, `.githooks/` and the binding scripts on every run.

**Tested:** 1 new test that builds an install from the real v1.13.0 tree and upgrades it to this
release in one `--apply`: no file is left for review, the version is recorded, and the machinery
matches the release, modes included. It fails without the fix. 1 new test of the rescue below, from
the real v1.13.0 and v1.13.1 trees. CI's test job now fetches the release tags these tests use.

**Migration notes.**

1. **If an upgrade to v1.13.1 stopped with exactly these two files left for review:**
   `runtime/lib/block-merge.sh` and `runtime/lib/role-file.sh`. Your `_meta/VERSION` still says the
   version you upgraded from (v1.13.0 or earlier), and your own `update.sh` (v1.13.1's) runs first, so
   this release cannot finish the job for you. Your machinery is already v1.13.1's; only those two
   files' modes differ. Run these commands from your Permanence folder (`~/permanence`, or your
   `PERMA_DIR`). They commit only those three files, whatever else you have staged. Then upgrade as
   usual.

   ```sh
   cd ~/permanence
   chmod 644 runtime/lib/block-merge.sh runtime/lib/role-file.sh
   printf v1.13.1 > _meta/VERSION
   git add runtime/lib/block-merge.sh runtime/lib/role-file.sh _meta/VERSION
   git commit -q -m "runtime/lib modes back to the template's; version v1.13.1" -- runtime/lib/block-merge.sh runtime/lib/role-file.sh _meta/VERSION
   ```

   If any other file was also left for review, resolve all of them with `/perma-upgrade` instead. If
   you resolved the two files with `/perma-upgrade` and it recorded v1.13.1, you need nothing.

## [1.13.1] — a warning when your own role file still names the moved team tools

**New: the install run checks a role file of your own.** v1.12.0 moved the project team to bakehouse and
updated the shipped role, `runtime/roles/pm.md`. But `runtime/.role` can name a role file of the
owner's own, and no upgrade touches that file. A role file written before v1.12.0 can still tell every
session to use tools that are no longer there. Now the `install.sh` run that follows every upgrade
reads that file and looks for what v1.12.0 deleted from Permanence:

- the tools, in their `.sh` and `.py` forms: `decision`, `spend`, `ratify`, `save-report`,
  `predict-gate`; and `health-signal`, `ops-event.sh`, `ops-gap.sh`, `repo-hooks.sh`, `agent-roles`,
  `agent-roles-hook`, `agents-install`, `team-preflight`, `team_roles`;
- the commands `perma-change`, `perma-refactor` and `perma-health`;
- the agents `absence-check`, `count-check`, `blast-radius`, `design-author`, `design-reviewer`,
  `human-expert`, `refactor-engineer` and `refactor-reviewer` (not `architect`, a common word);
- the skills `dev-team`, `step-back` and `live-prism`; the docs `PROJECT-TEAM.md` and
  `PREDICT-GATE.md`; and a `role:<name>` dispatch.

It prints one `ATTENTION` line for each name it finds, with up to 10 line numbers, then one line saying
what to do: edit the file, point those parts at the `bakehouse:pm` skill, or switch `runtime/.role` to
`pm`.

- A name counts only as a whole word: `suspend.sh` is not `spend.sh`. A mention written as
  `bakehouse:<name>` is the new home, so it does not count. `role:` counts only with a lowercase name
  right after the colon, so "Your role: PM" does not.
- Nothing is checked for `none`, for `pm`, with no `.role` file, or when the file named does not exist
  (a session in a registered or perma-meta workspace already says so). A file over 1 MB is not read;
  one line says so.
- It never edits the file and never fails the install run.

**Fixed: a role file at a path with a space in it never loaded.** Session start deleted every space and
tab in the `runtime/.role` value (and in `PERMA_ROLE`), so `/path/My Roles/role.md` became
`/path/MyRoles/role.md`, which does not exist. Now only the spaces and tabs at the start and end are
trimmed; those inside the value are kept. Session start and the new check resolve `runtime/.role`
through one shared function, `runtime/lib/role-file.sh`, so the file a session loads and the file the
install run checks are always the same file. If that file is missing, session start says the role was
not loaded, instead of dropping it silently.

**Fixed: an upgrade made a sourced library executable, and then held back its later changes.**
`update.sh --apply` set the executable bit on every delivered file whose path matched `runtime/*.sh`.
That pattern also matches `runtime/lib/*.sh`, which the template ships as not executable. The owner's
repo then recorded the mode change as a local customisation, so the next release that changed the
file left it as "customized locally" and the version stayed behind. The executable bit now comes from
the release itself, file by file.

**Fixed: on Windows, a second install run could remove the Permanence block from `CLAUDE.md`.**
`runtime/lib/block-merge.sh` gave awk the block file's path with `-v`, and awk reads backslashes there
as escapes. With a Windows path such as `D:\a\_temp\...` in `PERMA_DIR`, awk could not open the block
file, so refreshing the block wrote nothing in its place and dropped both markers. A backup was written
first, and the rest of the file was kept. The path now reaches awk through the environment. Found by
this release's new Windows CI step.

**Tested:** 17 new tests, and one CI step. 11 of the role check: no moved names; moved names with
their line numbers; innocent words and `bakehouse:` mentions; the `.sh` and `.py` forms and the agents
v1.12.0 deleted; the 10-line cap; a file over 1 MB; `none`, `pm` and no `.role` file; a missing role
file; a path with a space; a `~/` path and the `PERMA_ROLE` override. 3 of session start: a path with a
space loads; a missing `role-file.sh` is reported, and says nothing when the role is `none`. 1 that runs
the real `install.sh` in a scratch copy: it prints the warning, still ends `done.`, and leaves the role
file byte-identical. 1 of the block refresh with a backslash in the path. 1 of the upgrade: after `--apply`, every delivered file has the release's mode,
and a later change to a library is delivered. The new CI step runs the check through `install.sh` on
Ubuntu, macOS and Windows.

**Migration notes.**

1. A line added to v1.12.0's migration notes, repeated here: an owner whose `runtime/.role` names a role file of their own should check it for the tools that
   moved to bakehouse, listed above. Permanence never edits that file. From v1.13.1, the `install.sh` run
   that follows every upgrade names each moved tool the file still mentions, with its line numbers.

## [1.13.0] — a context meter, the drift count, the compact routine and a pre-compact hook

**New: the context meter.** A session could not see how full its context was, so "time to compact"
was a guess. `runtime/context-meter.sh` is a second UserPromptSubmit hook, run on every prompt. It reads
the session's transcript from its end (at most 8 MB), finds the last main-thread assistant message (a
subagent's does not count), and adds up the input tokens that turn was sent: plain, cache read and
cache creation. It sizes that against the smaller of the model's context window (from a table checked
against Anthropic's model docs) and your auto-compact window, where Claude Code compacts. From 60% full
it puts one line into context, for example `[perma] context 64% used (640k of 1M): at the next natural
break, write back to the stream, if this workspace has one, then ask the owner to /compact.` Below the
threshold it prints nothing. It also prints nothing for a model not in its table, for a count above the
window, right after a compaction, and on any error; it never blocks a prompt. On a 20 MB transcript it
took about 70 ms on a laptop, and about 90 ms when it read the full 8 MB and found nothing.

- **The threshold is a setting.** `runtime/.context-warn` holds one whole number, the percent (1-100).
  No file means 60.
- **To switch the meter off:** `echo off > ~/permanence/runtime/.context-warn`. Delete the file to
  switch it back on at 60. (Removing the hook from `settings.json` does not last: `install.sh` adds it
  again.)
- **Context windows:** every Fable and Mythos model, Opus 5.x, Opus 4.8 and 4.7, Sonnet 5.x, and Haiku
  5.5 are 1M. Opus 4.6 and Sonnet 4.6 are 200k in Claude Code unless picked with `[1m]`, which the
  transcript does not record. The meter looks for the model's ID in `ANTHROPIC_MODEL`,
  `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`, then `model` in your settings files;
  the first that names it says whether `[1m]` was chosen. If none does, a count above 200k means 1M, and
  at or below it the line reads "of 200k, or 1M if you chose [1m]". Opus 4.5, 4.1 and 4, Sonnet 4.5 and
  4, and Haiku 4.5 are 200k. With `CLAUDE_CODE_DISABLE_1M_CONTEXT=1`, every model in the table is 200k,
  as in Claude Code itself. Any other model prints nothing.
- **The auto-compact window:** `CLAUDE_CODE_AUTO_COMPACT_WINDOW` when it is a usable size, else
  `autoCompactWindow` from the settings files in Claude Code's order (`.claude/settings.local.json` at
  the project's git root, `.claude/settings.json` in the project folder, then `~/.claude/settings.json`),
  each file's per-model `modelSettings` value first. `"auto"`, or a value it cannot read, means the
  model window. A hook cannot see `--autocompact` or managed settings.
- It is its own script, not part of `session-load.sh`: that hook runs once per session and only in a
  registered workspace, and the meter runs on every prompt in every workspace.

**New: the pre-compact hook.** `runtime/pre-compact.sh` is a PreCompact hook. Before each compaction
(by `/compact` or automatic) it appends one line to `~/.claude/compaction-log.txt` (UTC time, trigger,
session id, folder), so a session that feels like a fresh start can be checked against a record. It
also prints standing instructions for the compaction summary, which Claude Code uses: keep the task in
progress, open decisions and their owners, exact ids and counts, and the owner's instructions; list
what is not yet written to the stream files; drop tool output. `runtime/.compact-instructions` (plain
text), when it has any text, is printed instead; keep it under the 10,000 characters the docs allow,
because Claude Code cuts longer output there. It
needs no `jq` and no `python3`, and always exits 0, so it can never block a compaction.

**New: two rules in the instruction blocks.**

- **The drift count**, in every block (Claude Code's `CLAUDE.md`, the `AGENTS.md` block, Antigravity's
  `GEMINI.md`, Devin's `AGENTS.md`). A model cannot feel its own error rate rise, so it counts three
  kinds of event per session: a scratch-script error, a self-contradiction, and a fact rebuilt wrongly
  from memory. At 3 it says so and switches to tested code paths and cross-checked numbers. At 5 it
  recommends stopping. It is reported as a rate, not a crisis.
- **The compact routine**, in the Claude Code block only (`/compact` is Claude Code's). At a natural
  break: write back to the stream first, then say it is a good moment to compact. Only the owner can
  type `/compact`. After it, re-read the board (`WIP.md`, when the stream has one), and the task you
  were on with any plan or work order it follows.

**Install and upgrade.** The Claude Code binding adds the two hooks to `~/.claude/settings.json` on a
fresh install and on the `install.sh` run that follows an upgrade, each only when absent, after the
usual `settings.json.perma-bak` backup. A re-run changes nothing. A hook of your own is never edited or
removed. If you already have a PreCompact hook of your own, both run, and every install run names
yours with `ATTENTION`; if yours keeps a log too, each compaction is logged twice until one is
removed. If Permanence's replaces it, back up `settings.json` and remove your entry by
hand. Nothing is added for the other tools, which have no such hook wired.

**Fixed: a project session that moved into its own notes folder under `~/permanence` reloaded
perma-meta after a compaction;** `session-start.sh` and the two event listeners now use the project
folder's stream (`CLAUDE_PROJECT_DIR`, resolved to its physical path) when it has one, and a session launched in a perma-meta folder
stays perma-meta.

**Tested:** 39 new tests. 21 of the meter (main thread against a subagent, each model's window, the
`[1m]` choice read from the configured model, the auto-compact window from the variable and each
settings file, a count above the window, the threshold edge, the settings file, an unknown model, a
compaction, missing and garbled input, no `python3`, a 20 MB transcript's time and the 8 MB bound), 6
of the pre-compact hook (the default text, the settings file passed whole, the log line, no `jq` or
`python3` on the path), 5 of the wire (a fresh install, an upgrade from v1.12.0, a re-run, your own
PreCompact hook left alone and named, the rules in the blocks), and 7 of the launch folder as the
session's identity (a symlinked project folder among them).

## [1.12.0] — the project team moves out, to the bakehouse plugin

**The project team is no longer part of Permanence.** Everything that made up the team moved to
[bakehouse](https://github.com/lotusboy/bakehouse), a plugin for Claude Code: the agent roles and their
hooks, the nine agents, `/perma-change`, `/perma-refactor` and `/perma-health`, the three method skills
(`dev-team`, `step-back`, `live-prism`), the predicted-moves gate, the decision, spend and ratify
ledgers, `save-report`, the health signal, the ops ledger and its post-commit hook, team preflight,
`docs/PROJECT-TEAM.md` and `docs/PREDICT-GATE.md`. bakehouse keeps its records in the project's own
repository, on a branch of their own, not in a Permanence stream. Permanence is now the notes tool
only: streams, session loading, the daily and periodic commands, the PM role and events.

**The PM role keeps Permanence's half.** `runtime/roles/pm.md` holds the owner's board and notes
(`WIP.md`, `PROJECT.md`, `LOG.md`, `QUESTIONS.md`), the session open and close, the owner's plan,
per-stream setup, the view across streams, and the spending rules every session keeps (say the cost
and get a yes before agents, a separate yes for a fan-out, never retry a failed fan-out, count the
scope first). Delegation, briefs, gates and the team's records are
bakehouse's `bakehouse:pm` skill. In a stream whose repo has the team switched on, the PM follows that
skill for team work, and brings the board up to date at the start and end of a session from
`bakehouse status --json --since <time>`, run from the Bash tool (never from a hook).

**Install stops wiring the team, and an upgrade removes what an earlier version installed.** The
Claude Code binding no longer adds the three agent-roles hooks (SessionStart `--check-new`,
PreToolUse `Agent`, SubagentStop). It removes from `~/.claude/settings.json` every hook that calls
Permanence's own `runtime/agent-roles.py`, with any interpreter in front, after the usual
`settings.json.perma-bak` backup, and names each one it removed. Every other hook stays, including one
that calls an `agent-roles.py` somewhere else. The team's
agents, skills and commands that carry Permanence's `installed-from` marker are moved aside
(`.perma-removed` beside an agent or a command, `~/.claude/skills-perma-removed/` for a skill); a file
of your own is never touched. The Antigravity binding keeps all of Permanence's own wiring; it removes
the `perma-agent-roles` hook from `hooks.json` (after its backup) and the team commands' skills, and
moves the agent folders it installed, whole, to `~/.gemini/config/agents-perma-removed/`.

**Fixed: the people-rule pre-commit hook took minutes on large Markdown commits.** It started one
`grep` per pattern per added line: a commit adding 4,160 lines started about 50,000 processes and took
over 5 minutes, long enough for another session to commit first and for git to refuse the slow one.
It now scans the whole staged diff in one pass and reports the same files, lines and patterns as
before. A 4,200-line commit takes under 2 seconds.

**Tested:** the team's 189 tests left with it (177 in its own test files, 12 for its Antigravity
pieces). New: 22 tests. 4 of the Antigravity wire, 4 of the Claude Code upgrade cleanup, 5 of the
pre-commit hook (time, the same report as the old loop, the exemptions, the sort keys), 8 of the PM
role's kept rules, and 1 of these migration notes. CI now checks that no team hook, agent, skill or command is installed on any tool.

**Migration notes.**

1. **What moved, and where.** The project team, listed above, moved to bakehouse. Its README says how
   to install it: <https://github.com/lotusboy/bakehouse>.
2. **The team is switched on per project, not per machine.** bakehouse is installed at project scope in
   each repository that wants a team, and does nothing anywhere else. A stream whose repo never had a
   team needs nothing, with one exception, the next note.
3. **Two tools that worked without the team moved too.** `predict-gate.sh` (the predicted-moves gate)
   and `save-report.sh` were listed in v1.11.0 as core optional extras, usable in any repository. Both
   are bakehouse's now, and the upgrade deletes them here. If you use either, install bakehouse in that
   repository; its README says how.
4. **An install upgrading from a version with the team loses its team hooks, agents and skills** on
   the `install.sh` run that follows the upgrade (see above). `/perma-change`, `/perma-refactor` and
   `/perma-health` are gone. In a project that switches bakehouse on, they are `/bakehouse:change`,
   `/bakehouse:refactor` and `/bakehouse:health`.
5. **A stream used with the team keeps its files.** `DECISIONS.md`, `decisions/`, `spend/`,
   `ratifications/` and `repo/` stay in the stream as records. Nothing in Permanence writes them any
   more; bakehouse keeps new records in the project's repository. Proposed edit for such a stream:
   none, unless you choose to move or archive those folders.
6. **A repository hook from the team.** `repo-hooks.sh` wrote a post-commit hook into `.git/hooks/` of
   each repository you own. It calls `runtime/ops-gap.sh` only when that file exists, so after this
   upgrade it does nothing. It is harmless; delete it when you like.
7. **A role file of your own.** An owner whose `runtime/.role` names a role file of their own should check it for the tools that
   moved to bakehouse, listed above. Permanence never edits that file. From v1.13.1, the `install.sh` run
   that follows every upgrade names each moved tool the file still mentions, with its line numbers.

## [1.11.0] — three method skills: dev-team, step-back and live-prism

**New: three method skills, the template's first.** `runtime/skills/` holds `dev-team` (the playbook for
running the project team: do it yourself, one agent or several; which model; which of the three
checkers to run before a finding or a change ships), `step-back` (when a chain of work shows strain,
stop and give a bird's-eye view with one recommendation instead of another round) and `live-prism`
(when one item keeps resisting a fix, look at its input from at least three sides). The Claude Code
wire installs them into `~/.claude/skills/` with the same installed-from marker as commands and agents;
a same-named skill of your own is left alone, and an installed copy you edited is kept in
`~/.claude/skills-perma-bak/` — outside the skills folder, because any folder there holding a
`SKILL.md` would load as a second copy of the skill. The PM role points at all three, and
`docs/PROJECT-TEAM.md` points at `dev-team`. This also makes `/perma-refactor`'s existing reference to
the step-back skill resolve for every Claude Code install. The skills install for Claude Code only for now; the
Antigravity binding does not yet carry them. `live-prism` borrows Prism and Seesaw from
axis-engineering (optional) and runs without it.

**Step back, enforced.** The PM role now names the signals that mean a chain of work is straining —
an estimate overrunning twice, a fix round producing a new finding of the same kind, a third agent on
one item, two rounds in which nothing moved for the owner, a second serious review finding whose
cause lies outside the code, a second architect run in one chain — and says to stop and use the
`step-back` skill, whose helicopter view is "the step-back page". Where the owner keeps the decision
ledger, two tools enforce it:

- `decision.sh ask` refuses a question that opens a task's third fix round (or a further round after
  two) without `--stepped-back`, a one-line summary of the step-back. Round 2 needs `--rechecked`,
  what was re-checked at the source. A question that proposes a fix needs `--upstream`, what feeds
  the failing step and what was seen there; on a task it also names its `--fix-round`, which is
  counted from the ledger, so an earlier number cannot be reused. Each of those flags must hold a
  statement, not a placeholder. A question needs `--read`, a source file the asker opened itself —
  never an agent's report — except in the categories listed in `groundingExempt` (default: spend,
  process, scope), which no source file settles. A guess word must be labelled `guess:` in its own
  sentence. `--recheck` records a review of an existing fix round without opening a new one.
- `spend.sh record --kind architect` now needs `--task`, and refuses a second architect run on one
  task without `--stepped-back`. This gate is on the record: the tool runs after an agent finishes,
  so the PM role puts the step-back before the dispatch.
- **Breaking for existing callers of `spend.sh record`:** a first record now needs `--why`,
  `--predicted`, `--predicted-tokens`, `--result` and `--outcome` — what the run was for, what was
  expected and what came out — and none may be empty. The header example and `runtime/README.md`
  show a call that passes.

**The PM counts scope and says what moved.** Before any dispatch over a population of items, the PM
says how many are in scope and how many are not; a majority out of scope means stop and ask. Every
update says what has changed in the owner's live outputs since the chain began. A chain of dependent
work opens a spend wave with a ceiling. `/perma-change` work orders carry a `serves:` line — the
outcome the change moves, with a count of the in-scope items it reaches — and a change whose count is
zero or the smaller share goes to the owner before any spend.

**Five working habits added to the PM role**, each from a rule its source project kept having to
restate: log a defect the moment it is seen; when findings repeat, build one mechanism instead of
another case-by-case fix; never illustrate with invented data; say when a run starts and how long it
should take; and investigate before asking — the owner gets only questions that need their judgement.

**New agent: `human-expert`, filling the new role `expert`.** An independent, blind reading of one
question about what a source means, standing in for a human expert in the project's field; the project
names the expertise in the brief. It advises and never rules. The `dev-team` skill says when to use it.

These came from a project that has used the team daily since v1.6.0. Its domain wording was taken
out before release.

**Reviewed before release** (`.claude/axis/runs/2026-10-16-v1.11.0-skills-and-gates-review/`). The first cut's
gates refused the tools' own header examples, accepted "." as evidence, and could be dodged by
repeating a fix-round number; the PM role and the step-back skill disagreed on when to step back; and
the skills installer could report a copy as kept when the move had failed. All fixed; `03-fixes.md`
lists every finding.

**Upgrading an install that already has a hand-copied `human-expert.md`** in `~/.claude/agents/`: the
installer leaves a same-named agent of yours alone and says so. Delete your copy and re-run
`install.sh` to get the released one.

No **Migration notes** — nothing in any stream changes shape. The new `decision.sh` refusals apply only
to new questions; a ledger already written is read as before.

## [1.10.0] — two guards against publishing private notes, and an upgrade bug fixed

Permanence holds private notes and its machinery is developed in the open. Both guards are for the
gap between the two.

- **An install can no longer push to the template.** Every install keeps a git link named
  `_machinery` to the template, for fetching releases. It could also push. For anyone with write
  access to the template (its author, the owner of a fork) one mistaken `git push _machinery` would
  have published every stream. `update.sh` now sets that link's push address to a dead value on
  every run. Fetching is unaffected. Until you have upgraded to this release, you can set it by hand:
  `git -C ~/permanence remote set-url --push _machinery DISABLED-private-notes-never-push`.
- **New: a pre-push guard for private words** (`.githooks/pre-push`). You list the words that must
  never be published — customer names, product names, an employer's name — one pattern per line in
  `~/permanence/_personal/private-words.txt`. A push to the public template is refused when a commit
  it would add contains one: in an added line, a commit message, a file name, or the name of the
  branch. It shows the lines and pushes nothing. With no list file it does nothing. It acts only on
  a push to the repository named in `runtime/.update-source`, so a push of your notes to your own
  private backup is never looked at. It cannot see pull-request text, which never passes through a
  push. The list stays in your private notes: it could not be part of the template or of CI without
  publishing the very words it protects.

**Fixed: a small release could leave the version unrecorded.** When every changed file landed in
the same pass that updated `update.sh` itself, the restarted script found nothing left to do and
stopped. It did not record the new version and did not re-run `install.sh`, so each later run
showed "installed: old → latest: new" beside "Already up to date", and new commands were not
installed. It now re-runs `install.sh` and records the version, and an install already in that state
is put right by its next `--apply`. Found by testing this release's own upgrade.

**Tested:** 13 tests for the guard; CI now checks that an upgraded install fetches but cannot push,
and upgrades to a release that changes only `update.sh`.

No **Migration notes**.

## [1.9.1] — the front-page docs catch up

Docs only. Each recent release documented its own feature on its own page; the pages a new user
reads first had not been re-read as a whole.

- `README.md`: the optional extras now introduce **roles** (the PM role and how to switch it on)
  and the **project team**, each in a few lines with a link. Until now the team appeared only as
  one link in a table, and roles not at all. The docs list no longer says the team is "Claude Code
  only" (Antigravity carries it in part since v1.8.0), and it now lists `docs/PREDICT-GATE.md`.
- `QUICKSTART.md`: one optional paragraph on the role and the team.
- `docs/UPGRADE.md`: a new section, "What an upgrade touches, and what stops it" — the paths an
  upgrade refreshes (including `docs/` since v1.7.1), the two things that stop `--apply`, and how
  `.gitignore` lines are added.

No **Migration notes**.

## [1.9.0] — three small habits: marked shortcuts, "if not fixed", and the least complete change

Three ideas from [Ponytail](https://github.com/dietrichgebert/ponytail) (MIT licence). Nothing of
Ponytail is installed, and none of its files or hooks is copied. To be exact about what is the same:
the marker format `shortcut: <the limit>, <when to upgrade>`, the tag `no-trigger` and the order of
the six-step list are Ponytail's, kept as they are so that a repo marked for one tool reads correctly
in the other. The rest is written for this project.

- **Shortcuts are marked, and found again.** A shortcut taken on purpose gets a comment at its line
  in the marker format above. The `/perma-change` engineer brief now says so, and the PM role says
  so for any other brief it writes for new or changed code. `/perma-health` gains a last step that
  lists the markers it finds, with file and line, and flags one that has no upgrade condition as
  `no-trigger`. The step only reads, and changes no part's state. It searches comments in tracked
  and new files; it does not see ignored files, submodules or other branches, so it reports what it
  found, not a guarantee that there are no others.
- **Every review finding says what happens if it is not fixed.** The `design-reviewer` and
  `refactor-reviewer` agents add one sentence to each finding: who or what is affected, and when.
  A severity says how bad; this says what the owner is choosing by leaving it. It does not change
  the severity.
- **The least change that is still complete, in order.** For new or changed code, the brief carries
  a list to go down, stopping at the first line that fully meets the need: the need is already met;
  the codebase already has it; the standard library or a platform feature; an installed dependency;
  one plain line; otherwise the least code that works. It keeps the codebase's own structure, never
  leaves out a check at a trust boundary, data-protecting error handling, security or what the
  owner asked for, and finishes what the change reaches: callers, tests, fixtures. It does **not**
  apply to a byte-identical refactor step, where the engineer moves code verbatim.

Where the changes are: the PM role (`runtime/roles/pm.md`, opt-in); two team commands
(`/perma-health`, `/perma-change`); and the bodies of two agents, which load only when that agent is
dispatched. Nothing every session loads has changed, and no hook was added.

Reviewed before release: `.claude/axis/runs/2026-10-12-v1.9.0-ponytail-ideas-review/`. The first draft
contradicted the refactor engineer's verbatim rule and claimed that nothing was copied when three
tokens were identical. Both are corrected above; `03-fixes.md` there lists every finding.

No **Migration notes**.

## [1.8.1] — two fixes to the health signal, found by its first real adoption

Both were found the first time a repository other than a test fixture tried to adopt the `signal`
rules.

- **Preflight refused the part-id template that the signal script documents.** A `signal.parts`
  entry such as `{"match": "^conf/([^/]+)/", "id": "config/{1}"}` failed check 2 with "uses
  placeholder '{1}', which is not in the closed list". The closed list is for commands; `{1}` is a
  group number from the entry's own `match`. Preflight now accepts group numbers there, and only
  there. It also no longer reads `{…}` or `<…>` inside `signal.parts[].match` or
  `signal.reviewFinding` as placeholders: they are regular expressions, where `{2,}` and `(?P<n>…)`
  are ordinary.
- **The review-findings count missed most findings.** It counted a paragraph only when it named a
  part's file by its full path. Reviews mostly cite a bare name and a line (`runner.py:253`). A
  bare file name now counts when exactly one part has a file of that name. On the repository that
  reported this, the count went from 13 to 127 over the same reviews.

**Still true, and now said in the docs:** the review-findings count is a text match. A review that
describes a fault by what it does, and never names the file, is not counted, so a count of 0 does
not mean that no review found anything. It never moves a part's state.

No **Migration notes**.

## [1.8.0] — the project team on Antigravity (in part)

The experimental project team ran on Claude Code only. This release carries it to Antigravity.
Everything was checked against Antigravity CLI 1.2.2 by running it.

**What the Antigravity binding now installs.**

- **The eight agents**, translated into Antigravity's agent files in `~/.gemini/config/agents/`. Tool
  names are mapped; a model name becomes a tier (`opus` to `pro`, `sonnet` and `haiku` to `flash`). An
  agent folder of your own with one of those names is left exactly as it is and reported.
- **A role hook** on Antigravity's subagent tool (`runtime/bindings/antigravity/agent-roles-hook.py`).
  A dispatch by `role:<job>:<role>` is resolved by the same rules and the same tables as on Claude
  Code, and replaced by the agent that fills the role. With no binding, the shipped table changes no
  dispatch made by plain agent name, as on Claude Code. The hook fails open.
- **The three team commands**, `/perma-health`, `/perma-refactor` and `/perma-change`, each with a
  short note at the top on how to read its dispatch steps on Antigravity.

**What is missing there**, because Antigravity gives a hook no way to do it: forcing a model per
dispatch (the model is fixed in each agent's file instead), capping what a role's agent spawns, and
sending a reviewer back for a missing run record. `docs/PROJECT-TEAM.md`, "On Antigravity", has the
table.

**What has been run on Antigravity:** a `role:` dispatch through the hook to a shipped agent, which
did its work and reported back; and `/perma-health` from start to finish. `/perma-refactor` and
`/perma-change` have **not** been run there end to end.

**A command's `harness:` line can now name several tools**, separated by commas. Devin and Cursor
still skip the team commands.

**Fixed:** the example binding in `docs/PROJECT-TEAM.md` pointed its gates at `Makefile#check`, which
preflight refuses (a pointer must name a JSON or YAML file). It now uses the command `make check`.

No **Migration notes** — nothing in any stream changes shape.

## [1.7.1] — a tidy-up: one map of everything, and upgrades that deliver the docs

No new features. v1.6.0 more than doubled the machinery, and the map of it had not kept up.

**Docs.**

- New `docs/TOOLS.md`: every command and every script on one page, what each is for, and whether it
  is core or part of the experimental project team. Six of the seventeen commands were not in the
  README at all.
- `SPEC.md` §1 now names every file a stream can gain (`WIP.md`, the three ledgers, `repo/` and what
  is in it). Four of them were in no specification.
- The predicted-moves gate's 80 lines moved out of `README.md` into `docs/PREDICT-GATE.md`,
  unchanged. It is one optional tool and had become a third of the front page.
- The two design agents no longer point at a conventions file as if every project had one.
- **`runtime/roles/pm.md` now says how to use the tools that shipped beside it.** v1.6.0 shipped the
  decision ledger, the spend ledger, `save-report.sh`, the predicted-moves gate and `ratify.sh`, and the
  role file never mentioned them, so a PM had the tools and no instruction to use them. A new section 8,
  "The records the PM keeps", gives one rule per tool; each applies only where the owner uses that tool.
  The role also gains what a subagent brief must carry, and "plan before building".

**Fixes to upgrading.**

- **Upgrades now deliver `docs/`.** `update.sh` never tracked it, so an upgraded install did not
  receive `docs/PROJECT-TEAM.md` or `docs/TOOL-SUPPORT.md`, which shipped commands point at. An
  install that has no `docs/` folder at all receives the whole folder on this upgrade: a top-level
  folder that is missing entirely is now read as "never delivered", not as "you removed it".
- **`update.sh --apply` no longer refuses because a stream has an open edit.** It refused on any
  uncommitted change anywhere, so an open working board or log blocked every upgrade. It now refuses
  only on uncommitted changes to the machinery, and on anything already staged. This takes effect
  from the upgrade after this one: the upgrade *to* v1.7.1 is run by the `update.sh` you already
  have, which still wants a clean tree.
- **`install.sh` adds the ignore lines the machinery needs** (`__pycache__/`, `*.pyc`,
  `runtime/.agent-roles-seen`, `.pytest_cache/`) to your `.gitignore` when they are missing. The
  file is yours and no upgrade replaces it, so after v1.6.0 those files showed as untracked.
- **Cursor and Devin are detected in `~/.local/bin`** as well as on `PATH`. From a shell without
  that folder on `PATH`, `install.sh` used to skip both.

No **Migration notes** — nothing in any stream changes shape.

## [1.7.0] — a health signal that works on any repository

**New: `runtime/health-signal.py`.** Until now `/perma-health` and `/perma-refactor` needed the
repository to bring its own command for the health register. This script is that command for any
repository, driven by rules in the binding's `signal`: the ref to measure, what counts as a fix
commit, which folders are code, and how a file path maps to a part. It uses the Python standard
library only, reads the repository with read-only git commands at one ref, and writes one file, a
JSON register in your stream. It can therefore run on a repository another party owns, where no
script could be added.

It measures three things per part. Fix pressure decides the part's state, exactly as before. Size
(files, lines, longest file) and review findings (paragraphs in dated review folders that carry a
finding mark and name one of the part's files) are new and are reported only. A person's `decision`
and the register's `settings` are never overwritten.

Checked against the one repository that already had its own signal script: on 217 parts, at two
dates, every part's signal, fix count, state and decision came out the same, and so did the
per-id table.

`runtime/team-preflight.py` now also checks the `signal.parts` list and fails a `signal` object
that has no part rule. `docs/PROJECT-TEAM.md` has a new section, "The signal", with the rule table.

The project team stays **experimental** and **Claude Code only**.

Not in this release: longest function and layer-rule breaks (both need a per-language rule the
binding does not have yet).

No **Migration notes** — nothing in any existing stream changes shape. A binding whose `signal` is
a command or a pointer keeps working as it is. Moving a repository to the shipped script is the
owner's choice: it means writing the `signal` rules, and converting an existing register to JSON
once so its `settings` and decisions carry over.

## [1.6.0] — an experimental project team: roles, agents, two gated jobs, and the ledgers behind them

**Read this first.** Everything under "the project team" below is **experimental** and **Claude Code
only**. It was built and used on one repository. It is opt-in per repository: it applies only where
your stream holds `<stream>/repo/binding.json`. With no binding, the shipped role table changes no
agent dispatch and asks nothing of any agent; what every Claude Code install does gain is eight agent
files in `~/.claude/agents/` and three hooks that then do nothing. The Antigravity, Devin and Cursor bindings get neither the agents nor the role enforcement.
Which other published agents could fill each role has not been surveyed. `docs/PROJECT-TEAM.md` is the
reference for all of it, including the file shapes.

**New: agent roles.** A role names a job (architect, engineer, reviewer, code review, design review,
blast radius, count check, absence check, design authoring), not an agent. `runtime/agent-roles.json`
lists, per role, an ordered list of providers — the first one installed is used — plus how it must be
dispatched: a forced `model`, a `nested_model` ceiling for agents it spawns itself, text added to its
prompt, and whether it must leave an `axis/runs/` record. Resolution reads three levels in order: the
repo binding's `roles`, your own `_personal/agent-roles.json`, then the shipped table
(`runtime/team_roles.py`). `runtime/agent-roles.py` enforces the table as three Claude Code hooks,
wired by `bindings/claude-code/wire`: PreToolUse on Agent (resolves `role:<name>`, rewrites model and
prompt, caps nested spawns), SubagentStop (sends a role's agent back once if its run record is
missing), and SessionStart `--check-new` (names newly installed agents once, and warns every session
when a provider in the table has gone missing while its plugin is still installed — the sign of an
upstream rename). The hook fails open and logs every change to `runtime/logs/agent-roles.log`. The
shipped table names no private provider; an owner- or employer-specific one goes in
`_personal/agent-roles.json`, which no upgrade touches.

**New: eight shipped agents**, in `runtime/agents/`: `absence-check`, `count-check`, `blast-radius`
(read-only checkers), `design-author`, `design-reviewer`, and `architect`, `refactor-engineer`,
`refactor-reviewer`. The Claude Code wire copies them into `~/.claude/agents/` with an installed-from
marker. If you already have your own agent with one of those names, yours is left exactly as it is
and the install says so. An installed copy you edited in place is kept as `<name>.md.perma-bak` before
it is replaced. A marked agent whose source is gone is moved to `<name>.md.perma-removed`, never
deleted. An install with no plugins has every role but code review, which falls back to the
built-in `general-purpose` agent.

**New: three team commands.** `/perma-health` rewrites a repo's health register and lists the parts
that are ready — it never starts work. `/perma-refactor <part>` restructures one part, every step
byte-identical except a meaning change the owner named in advance. `/perma-change <work-order id>`
makes a change behind a predicted-moves gate: the engineer writes every expected output move before
its first edit, and any move not predicted stops the job. All three run
`runtime/team-preflight.py` first, which checks the binding and stops before any work if it is wrong.
`/perma-startup` runs the same preflight in a read-only `startup` mode when it knows the repo folder.

**New: the per-repo binding.** `<stream>/repo/binding.json` holds what the team needs to know about
one repository — who owns it, its tracker, its gates, its branch forms. It lives in your stream, never
in the repo, so no repository ever names Permanence (SPEC §2 invariant 1). In a repo another party
owns, the health watch only drafts a proposal, and a job runs only inside a recorded approval.
**One piece is not shipped yet:** `/perma-health` and `/perma-refactor` need a command that writes the
register, and in this release that command is the repo's own. A generic one is planned.

**New: tools a session calls**, documented in `runtime/README.md`, each with tests. All are standard
library only and keep append-only ledgers in your stream:

- `decision.sh` — records every question put to the owner, the recommendation and the answer, and
  scores agreement per category. `DECISIONS.md` beside the ledger is the generated view.
- `spend.sh` — records the measured token figure per agent, groups agents into waves with a ceiling,
  warns at 80% and stops at 100%.
- `save-report.sh` — saves an agent's report byte-for-byte under a short header with its sha256.
- `predict-gate.sh` — compares a written prediction with before/after measurements and exits
  non-zero on any move nobody predicted. Opt-in pre-commit hook; never installed automatically.
- `ratify.sh` — ratifies a closed vocabulary: samples real matches per entry, two isolated readers
  judge each, and `check` works as a gate. Ships `templates/ratify-vocabulary-brief.md`.
- `ops-event.sh`, `ops-gap.sh`, `repo-hooks.sh` — the ops ledger's one writer, its drift check, and
  the post-commit hook that runs the check. The hook goes only into a repo whose binding says
  `owned: true`, into the local hooks folder git never commits, and never over a hook Permanence did
  not write.

**Changed: a programme group's folder may live in your stream** (`SPEC.md` §2 invariant 8). When a
group's report is your own working file, its folder sits at `<stream>/repo/programme/` and the row in
`_meta/GROUPS.md` holds that absolute path. `/perma-shutdown`, `/perma-register-group`,
`perma-help.sh` and `templates/programme-task-doc.md` read either form. A folder in a repo behaves
exactly as before.

**Changed: the PM role** (`runtime/roles/pm.md`) dispatches by role, asks one decision at a time, and
offers a refactor rather than starting one.

**Changed: `/perma-shutdown`** prints the age of the last local backup, and prompts for a new one at
seven days.

**Fixed: session start after compaction.** When the working folder is not registered but the session's
project folder is, `session-start.sh` now resolves the stream from the project folder.

**Fixed: the "no `WIP.md` yet" prompt is back.** When a role is set and the stream has no `WIP.md`,
session start says so, so the PM can offer one once. It was lost in v1.5.0.

**Fixed while preparing this release**, each found by running the package's own gates here rather
than taking them as read:

- Four tests exercised a one-off migration script that is deliberately not shipped; they are removed,
  and the other 140 pass.
- Five code comments cited a design document that is not published; they now point at
  `docs/PROJECT-TEAM.md`.
- The eight new shell tools had no `python3` check; each now stops with one plain line if it is missing.
- `/perma-change` could dispatch the engineer a second time for a work order the session had already
  fulfilled; such an item is now treated as in flight and goes to review.
- `/perma-refactor` reserved a tracker id in a repo another party owns before stopping; it now stops
  first, and names one condition for unblocking, not two.
- The Antigravity, Devin and Cursor bindings translate every command into a Skill, so the three team
  commands would have appeared on tools that cannot run them. A command may now carry
  `harness: <name>` in its frontmatter; a binding skips a command marked for another harness, and
  removes a copy it installed earlier.
- `runtime/README.md` pointed at a skill this repo does not ship for the ratification reading steps;
  it now points at the two brief files `ratify.sh sample` writes.

**CI** now runs the test suite (`python3 -m unittest discover -s runtime/tests`), compiles every
standalone Python file, and checks that a fresh install places the agents.

**Reviewed before release.** One adversarial pass (record: `.claude/axis/runs/2026-10-11-v1.6.0-team-layer-review/`)
found that the first cut could delete a user's own agent file, replace a same-named agent, and act on
plain agent names in repositories with no binding. All fifteen findings are fixed in this release;
`03-fixes.md` in that folder lists each one and what stayed unknown.

No **Migration notes** — nothing in any existing stream changes shape. Every new file in a stream is
created only when you use the tool that owns it.

## [1.5.0] — roles, a configurable nightly time, and upgrades that never touch what is yours

**New: roles.** An optional standing role for Claude, chosen per install. `runtime/.role` holds one line:
`none` (or no file) for no role — exactly as before; `pm` for the shipped `runtime/roles/pm.md`; or a path
to a role file you wrote yourself. Session-start points every session at it with one line, in stream and
perma-meta sessions alike. The shipped **PM role** makes Claude the owner's project manager: it holds the
thread in each stream's `WIP.md`, decides the small things, puts the big ones to the owner, and asks before
spending on subagents — naming the cost of any fan-out, and never retrying a failed one automatically.
Roles are opt-in; a new install has none, and `install.sh` prints a one-line hint. Every binding passes
session-start's output through unparsed, so Cursor, Devin and Antigravity get this with no change.

**New: the nightly run time is a setting.** `runtime/.consolidate-time` (`HH:MM`, 24-hour); no file means
05:30, as before. `install.sh` reads it and `perma-help.sh` shows it. A laptop that sleeps overnight should
pick a time it is normally open. The template ships no such file, so your time survives upgrades instead of
conflicting with `install.sh` on every release.

**Fixed: `/perma-upgrade` could delete files you added.** Deletions were worked out from your current files
against the new release, so any file you had added — one the template never shipped — looked like one the
template had removed, and deletions applied "customized or not". A v1.2.1 → v1.4.0 dry run would have
deleted eight such files although the template removed nothing in that range. A file now counts as deleted
only if the template shipped it at your recorded version; anything else is listed as **kept**.

**Fixed: template renames were silently dropped on upgrade.** A rename line carries two paths, which were
read as one path containing a tab; the checkout failed quietly, so v1.2.2's `templates/*.template.md` rename
never reached existing installs. Renames now arrive as delete-old + add-new.

**Fixed: every customised file was flagged "needs review" on every upgrade, even when up to date.** Files
are now sorted three ways against your recorded version: you and the template both changed it → needs
review; only you changed it → **kept as it is**, reported, and no longer holds the version back; only the
template changed it → applied. The middle case has its own bucket rather than falling through to "applied",
which would have overwritten your change with an unchanged template file.

**Fixed: the nightly consolidate stalled when the machine slept mid-run.** On a laptop, the scheduled run
fired during a dark wake, the machine slept again, fanned-out subagents stalled, and each was retried on the
next wake — double the spend, no report. An **awake gate** now waits until someone is actually using the
machine (keyboard/trackpad idle under 10 minutes) and skips the day after 3 hours rather than start a run
that will stall; the run itself is wrapped in `caffeinate -i`. The gate reads idle time from
`/usr/sbin/ioreg` by absolute path — launchd's `PATH` has no `/usr/sbin` — and treats an unreadable probe as
an error, never as an idle machine.

**Fixed: the headless consolidate could die on its first step.** Step 1 of `/perma-consolidate` said
"confirm this is a git repo" without naming a command; an unattended run that chose `git rev-parse` waited
on an approval nobody could give. It now names `ls -d ~/permanence/.git`, which the nightly allowlist grants.

**New: `_personal/claude/install-personal.sh`.** If present and executable, `install.sh` runs it at the end,
so an owner can keep personal Claude config (skills, hooks, agents, a personal CLAUDE.md block) versioned in
their own Permanence. `_personal/` is the owner's area and never part of the template; `SPEC.md` now says so.

`SPEC.md` gains a *Per-install settings, roles, and `_personal/`* section, and its upgrade trigger states the
three-way rule.

No **Migration notes** — nothing in any existing stream changes shape. To take up the new settings, write the
files yourself: `echo pm > ~/permanence/runtime/.role`, and on a laptop `echo 16:45 >
~/permanence/runtime/.consolidate-time` (then re-run `install.sh`).

## [1.4.0] — the binding contract: decoupling Permanence from any one AI tool's mechanics

**New in `SPEC.md` §3: the binding contract.** Permanence's support for an AI tool is now defined
as five independent questions — passive orientation, forcing read, standing instruction, command
invocation, headless invocation — rather than a tool being labelled wholesale. Two properties
that weren't previously written down anywhere:

- **Forcing subsumes passive.** A harness with only one usable injection point binds it to the
  forcing read and omits passive orientation entirely. That is a *complete* binding, not a
  degraded one.
- **The standing-instruction question is the one whose absence is silent.** Without it the model
  never learns to update streams unprompted, nothing raises an error, and the failure surfaces
  only as an empty `LOG.md` weeks later. It should be verified first, not last.

Also recorded: material-shift is not a separate question (it's what the forcing read and the
standing instruction produce together), and on-commit/on-schedule are not harness questions at
all — git fires one, the OS scheduler the other.

**Numbered tiers (Tier 1/Tier 2) are retired.** A tier is ordinal; the five questions are a set.
Two tools with opposite failure modes — one reads manually but writes automatically, one reads
automatically but silently never writes — collapsed to the same "Tier 2" label, hiding exactly
the difference that matters most. Each binding now states plainly **what the owner carries**.
`docs/TOOL-SUPPORT.md` gains a capability table; `README.md` keeps its plain-English "fully
automated on Claude Code", now phrased as what you carry rather than a tier number. Historical
CHANGELOG entries still mention tiers and are deliberately left alone — they record what those
releases actually said.

**A binding is now a directory.** `runtime/bindings/<harness>/` holds `detect` and `wire`, plus
any small translators that harness's hook contract needs; the core (`session-start.sh`,
`session-load.sh`, `runtime/commands/*.md`, the block files) emits harness-neutral text and never
varies. The intent is that `runtime/install.sh` iterates `runtime/bindings/*/`, so **adding a
harness adds a directory and changes no existing file.** *(Contract and structure only — the
iteration in `install.sh` is not implemented in this release.)*

**New: `design/harness-binding-mechanism.md`** gives that mechanism its own design, separate
from either tool binding — the `detect`/`wire` interface, the proposed `install.sh` loop, and the
decision the two tool docs were each silently assuming: Claude Code's existing wiring stays
outside this mechanism, deliberately, rather than migrating for symmetry alone — a real
regression risk (its wiring carries real hardening: backup-before-edit, a mismatched-marker
refusal, the different-Permanence-owns-this-job warning) for a benefit that's aesthetic, not
functional. `runtime/bindings/` is for what's genuinely optional; Claude Code isn't. Both tool
docs' shape sections now reference this doc instead of each re-deriving the same mechanism.

**Two corrections to `docs/TOOL-SUPPORT.md`, found while researching the above.** Both were
shipped inaccuracies: Gemini CLI was listed among tools reading `AGENTS.md` (it reads `GEMINI.md`
and does not support `AGENTS.md` — confirmed against its own configuration reference), and
Antigravity was described as reading `AGENTS.md` when its context-file convention isn't confirmed
either way. Anyone who tried Permanence on Gemini CLI expecting that path to work would have got
nothing, with no error.

**New: `design/`**, tracked by `runtime/update.sh` so a future edit reaches existing installs via
`/perma-upgrade`. First three entries are design docs for the harness-binding mechanism itself, a
Gemini CLI binding, and an Antigravity binding — proposed, unbuilt, each verified against that
tool's own docs and explicit about what remains unverified. Despite a shared `~/.gemini/` path
prefix, Gemini CLI and Antigravity need genuinely separate bindings: their hook vocabularies are
entirely different.

**Fixed a real correctness bug in `update.sh`, found by actually testing this release before
shipping it, not just by lint/link checks.** Adding `design` to the tracked paths above surfaced
it: `update.sh` decides "am I fully caught up?" using its own currently-installed file list, which
can't know a release added a brand new tracked path until *after* it's finished updating itself.
Reproduced directly against a real scratch install: `_meta/VERSION` reached `v1.4.0` — full
agreement, nothing pending — while `design/` was never delivered and never would be, since the
next `/perma-upgrade` would see `v1.4.0 → v1.4.0` and stop at "already up to date" before checking
again. Silent, permanent, and reported as success.

Fixed at two layers. **`update.sh` now notices when it has just updated itself** and re-execs the
updated script before deciding anything, rather than finishing on stale in-memory state — verified
against a live simulated future release: one `--apply` invocation, no manual re-run, reaches the
target version and delivers the new path. This protects every release from this one on.

**The "already up to date" shortcut is also gone** — it used to trust `_meta/VERSION == latest tag`
outright; now it always confirms against a real diff first. That mattered for a reason beyond this
release: without it, even `/perma-upgrade`'s own verification dry-run (added to Phase 5) would have
kept trusting the same lying string and reported nothing wrong.

**Honest limit, found by testing this exact upcoming transition, not assumed:** the bash-level fix
can't protect an install upgrading *from before this fix shipped* — that one upgrade runs the
*old*, unfixed script, which has no way to know to re-exec itself. Confirmed what actually happens
instead: `/perma-upgrade`'s verification pass correctly notices the new paths are missing (thanks
to the shortcut removal above), but then treats them as needing review, the same as a genuine
customization — a missing file and a deliberately-deleted one look structurally identical to a
per-file diff. So this specific transition surfaces one small, safe, one-time decision — "take
theirs" on 3 new files, via the existing negotiation flow — rather than either silently losing them
(the original bug) or silently completing (which isn't actually achievable here). Every release
after this one goes fully automatic, proven separately.

**The harness-binding mechanism is now real, not just designed — and Claude Code is part of it.**
`design/harness-binding-mechanism.md` originally decided Claude Code's wiring should stay a
permanent special case in `install.sh`, for real hardening-preservation reasons. That decision
was reopened and reversed on request: `install.sh` now reduces to one generic loop over
`runtime/bindings/<harness>/`, Claude Code included, no special case left. All four hardening
mechanisms (backup-before-edit, refuse-on-mismatched-marker, the cross-install scheduling guard,
honest failure reporting) moved with it, unchanged. `_perma_block_merge` was extracted into a new
sourced-only `runtime/lib/block-merge.sh` so both the migrated Claude Code binding and the
existing AGENTS.md writer (unmoved — confirmed generic, not Claude-Code-specific) share one copy.

**A real bug found live-testing this, not by reasoning:** `_perma_block_merge`'s "no existing
marker" branch silently never wrote `CLAUDE.md` on a genuinely fresh install (no prior file at
all) — the branch's own exit code was accidentally poisoned by a harmless `cat` on a nonexistent
file, which skipped the file rename via `&&`. Fixed with one `|| true`. A second, separate bug
surfaced the same way: `claude-code/detect`'s heuristic check (`~/.claude` exists, or `claude` is
on `PATH`) failed on every real CI runner, since neither is true this early in a fresh install —
`wire` itself is what creates `~/.claude`. Fixed by making `detect` unconditional, matching what
`design/harness-binding-mechanism.md` §2 already said about Claude Code: it's the one harness
every install already has, by construction, with nothing left to gate.

**New: Antigravity's binding, shipped for four of five questions.**
`runtime/bindings/antigravity/` wires the forcing read + passive orientation (one `PreInvocation`
hook carries both — no separate event exists or is needed) and the standing instruction (a
managed block in the global `~/.gemini/GEMINI.md`, via a new dedicated `gemini-md-block.md`
rather than reusing the generic AGENTS.md-tools block, whose "Tier 2, no forcing read" framing
doesn't match what Antigravity actually does). Verified live, end-to-end, not just with piped
JSON: wired for real on the machine that built it, then a real `agy --print` session's actual
reply demonstrably reflected the injected `[perma]` content. Command invocation (Skills) is
deliberately not built yet — the design doc's own research flagged it as needing one live-fire
test before its shape is committed to, and this pass didn't include that.

**CI**: a real, previously-silent gap fixed — the lint job's three checks (`bash -n`, an embedded
Python-heredoc compile check, ShellCheck) all matched `*.sh` only, so the new `detect`/`wire`
scripts (extensionless, like `.githooks/pre-commit`) were invisible to all three; confirmed by
deliberately breaking one locally and watching the old glob miss it. New coverage added to
`install-matrix`: the migrated Claude Code binding's actual content (not just file existence),
and a real failure-path test that temporarily breaks `claude-code/wire` and confirms
`INSTALL_FAILED` correctly reaches `install.sh`'s final line — using Claude Code's own real
binding as the mechanism's test case, exactly as the design doc intended once a synthetic
Gemini-CLI-shaped test case became unnecessary.

**New: Devin CLI's binding, shipped for four of five questions.** Real market numbers (Cursor $2B
ARR / 1M+ paying users, Copilot ~42% market share, Devin $492M ARR / 89% internal adoption at
Cognition itself) prompted a feasibility check on Devin specifically — its older reputation as
purely cloud-hosted turned out stale; Devin CLI runs locally with real shell access, and its hook
event names are the same ones Claude Code uses. That similarity was misleading in one important
way: a live test caught two of Devin's own bundled docs contradicting each other on whether
Claude Code's hooks get imported — one says yes, a more specific page's own import table lists
only rules/skills/commands-as-skills/MCP servers, no hooks. The live test sided with the second
page (no injected context, no `session-load.sh` marker file created). `runtime/bindings/devin/`
therefore ships its own translator hooks (`SessionStart` + `UserPromptSubmit`, wrapping
`session-start.sh`/`session-load.sh` output in Devin's own `hookSpecificOutput` JSON envelope),
not a reuse of Claude Code's. The standing instruction writes a dedicated global
`~/.config/devin/AGENTS.md` rather than relying solely on Devin's separate (real, but conditional
on Claude Code's binding also being present) pickup of `~/.claude/CLAUDE.md`. Verified live,
end-to-end: wired for real, then a real `devin -p` session's actual reply quoted the injected
`[perma]` content verbatim. Command invocation (Skills) deliberately not built yet — needs its
own live-fire test first, the same discipline Antigravity's Skills layer is held to.

**Gemini CLI's decline upgraded from a cost decision to a settled fact.** Google's own developer
blog confirms free/individual access to Gemini CLI ended 2026-06-18 — consumer, Pro, and Ultra
users are pointed at Antigravity CLI (the product already bound this session), enterprise access
is unaffected. `docs/TOOL-SUPPORT.md` and the design docs already reflected the practical
consequence (rejected server-side sign-in); this is the reason why, found afterward, not a
change in what was already documented.

**New: `design/claude-code-binding.md`**, written retrospectively so every binding — including
the original, most-hardened one that predates `design/` as a convention — is documented to the
same standard.

**New: Cursor's binding, initially shipped for four of five questions — the cleanest result of any
binding this session. (The fifth, the standing instruction, was closed out later the same day —
see below.)** A docs-based worry started this one: Cursor's own hook documentation says
`beforeSubmitPrompt` (the closest analogue to every other binding's forcing-read hook) is
read-only, and a real community bug report claims the CLI omits it and others. Live testing
reversed the worry instead of confirming it: `sessionStart`'s context injection is real, and —
proven with a prompt that never mentioned Permanence at all — the agent spontaneously read the
real `PROJECT.md`/`LOG.md` content and reported it accurately, including noticing this very
binding's own code was still untracked in git, purely because the injected instruction told it
to. One hook, firing exactly once per session, answers both passive orientation and the forcing
read — simpler than every other binding built this session, not more complex. Command invocation
is fully shipped too: commands translate into `~/.cursor/skills/<name>/SKILL.md`, confirmed
invokable by literal `/name` syntax from a completely unrelated project — a real `/perma-help`
run executed its full actual logic (checked real scheduled tasks, read real registry data), not
just echoed text. The one real gap: no working global standing-instruction file was found for
Cursor despite three separate live attempts — a tested-away gap, not an unresearched one.

**Antigravity's command layer, closed out — all five binding-contract questions now answered.**
The live-fire test its design doc had flagged as the one remaining blocker finally ran: a real
test skill fired correctly both by description-matching *and* by literal `/name` syntax — the
bundled docs undersold this, describing only the former. `wire` now translates
`runtime/commands/*.md` into `~/.gemini/config/skills/<name>/SKILL.md`, confirmed via a real
`/perma-help` invocation that executed its full actual logic. Antigravity is now the second
binding (after Claude Code) with nothing left for the owner to carry by hand.

**Devin's command layer, closed out — all five binding-contract questions now answered.** A real
test skill fired correctly two ways from a completely unrelated scratch project: literal
`/perma-devin-test` syntax and a natural-language request matching its description. `~/.claude/skills/`
never covered Permanence's own commands, but `~/.config/devin/skills/<name>/SKILL.md` does —
confirmed via `devin skills list` showing the test skill tagged `[user,model]` immediately.
`wire` now translates `runtime/commands/*.md` there, reusing the same description-extraction
logic already shared with Cursor's and Antigravity's bindings. Verified via a real `/perma-help`
invocation that executed its full actual logic. Devin is now the third binding, after Claude Code
and Antigravity, with nothing left for the owner to carry.

**Cursor's standing-instruction question settled — a real, confirmed gap, not an open one.** A
disposable test stream and scratch project were registered temporarily (backed up and restored
afterward) to run the one test the design doc had flagged as still needed: does a material fact
mentioned mid-conversation get written back to the stream unprompted, purely because
`sessionStart`'s injected content told the model to at session start? It doesn't — the agent
acknowledged the fact in its reply but never touched `PROJECT.md` or `LOG.md`, confirmed by file
checksums before and after. Four separate tests now agree: three global-file locations that don't
exist, and a real write test that came back negative.

**Same day, a second round: three more real attempts at a fix, applying Seesaw before building
anything new — is this Permanence's content, or Cursor's platform?** A much stronger, imperative
wording ("you MUST update... before you finish replying") produced the same negative, ruling out
weak wording as the cause. The `stop` hook's `followup_message` — the most structurally direct
candidate, since it forces an actual extra turn rather than hoping injected context gets noticed —
turned out not to fire at all in headless mode, confirmed with a debug-instrumented hook logging
zero invocations across a real test run, matching a community bug report found during initial
research. `postToolUse` reinforcement, wired alongside `sessionStart` and confirmed to actually
fire, produced the same negative as everything else. Seven tests, seven negatives, consistent
enough to read as a real property of how Cursor's agent decides when to act versus merely
acknowledge — not a wording or placement problem on Permanence's side. Untried and worth a real
terminal: whether `stop` fires in genuinely interactive use, which this session's sandboxed
environment has no way to test.

**Cursor's standing instruction, reversed the same day — the seven-negative conclusion above
turned out to be specific to headless mode, not Cursor generally.** The one thing this session
couldn't test itself — `stop` in genuinely interactive use — the owner tested directly, in their
own terminal. First run looped indefinitely on an ungated test script (a test-script bug, not a
platform or Permanence defect) but proved `stop` fires repeatedly in interactive mode. A properly
gated follow-up succeeded completely: a material fact stated mid-conversation, no instruction
given to record it, and the agent's turn ended, then — unprompted — a second automatic turn began
on its own and ran a real shell command that wrote an accurate LOG.md entry, then confirmed what
it wrote. `runtime/bindings/cursor/stop-hook.sh` ships this for real: gated on `loop_count == 0` so
it fires once per real user turn rather than re-triggering itself, resolves the real stream via
`resolve-stream.sh`, and asks the model to check for material shifts and write if anything came up.
`wire` now installs it alongside the existing `sessionStart` hook. Confirmed end-to-end against
this machine's real, production Permanence stream (not a disposable test stream): a genuine
unprompted write landed in the real `LOG.md`, immediately reverted since it was only a test fact.
Cursor now answers all five binding-contract questions, joining Claude Code, Antigravity, and
Devin — with one caveat carried forward, not closed: headless (`-p`) sessions still get no
standing-instruction coverage, since `stop` is confirmed to never fire there at all.

**A Two-Pass Axis Engineering review of the whole harness-binding mechanism, then every finding
fixed.** Before merging this branch, ran a real Two-Pass review (two genuinely isolated fresh
agents — Pass 1 analytical, Pass 2 adversarial and blind to Pass 1) against the full diff:
`install.sh`'s generic discovery loop, the shared `block-merge.sh` helper, and all five bindings'
`detect`/`wire` scripts. Pass 1's structural read concluded there was no critical finding; Pass 2
live-executed the code against a scratch directory and found one Pass 1 missed — `block-merge.sh`'s
"no existing marker" branch could silently destroy an existing `CLAUDE.md`/`AGENTS.md`/`GEMINI.md`
with zero backup if reading it failed at write time, despite its own comment asserting "nothing
here can lose data." Fixed, along with three more real correctness bugs (an uncaught crash on a
wrong-shaped config file, one bad command file aborting Skills translation for every other command,
unbacked-up skill/command overwrites on a name collision) and — after being asked to address the
full remaining list too — seven more real findings: missing `python3` fallbacks (both at install
time and in the runtime hooks' final output step), `install.sh` unable to tell a broken `detect`
script from an absent tool, an inconsistency where Claude Code's own command-copy failure was
silently non-fatal while the newer bindings' analogous step wasn't, orphaned Skills/commands never
getting cleaned up on rename/removal, an overlapping-marker case that slipped past the
marker-validation guard, a mismatched-marker WARN invisible in `install.sh`'s final summary, a
malformed-frontmatter edge case producing a literal `"---"` Skill description, a non-atomic
check-then-touch race in Antigravity's dedup marker, and zero CI coverage of the actual `wire`
success path for three of the five bindings (now covered via no-op tool shims in a new
`install-matrix` step). Every fix verified against a live reproduction of the exact scenario the
finding described, not just re-read. Full detail, both raw review passes, and the merge contract
that reconciled one genuine disagreement between them (a theoretical Pass 1 claim that didn't hold
up under Pass 2's live test of the same scenario):
`.claude/axis/runs/2026-09-14-harness-binding-mechanism-two-pass/`.

No **Migration notes** — nothing in any existing stream changes shape; this is all machinery.

## [1.3.0] — `/perma-unregister`: completely remove a stream in one step

**New command.** `/perma-register` never had an inverse — removing a stream meant a manual
`git rm -r`, which only takes git-tracked files with it. Each stream's own `CONTENTS.md` is
derived and gitignored (regenerated by `generate-contents.sh` / `.githooks/post-commit`), so it
survives a plain `git rm` untouched, leaving an orphaned, near-empty folder behind — reported via
this project's own events outbox by a session that hit it directly.

`/perma-unregister <name-or-path>` does the full removal properly: confirms what's about to be
lost (folder contents, every matching `_meta/REGISTRY.md` row, and whether it's a `_meta/GROUPS.md`
member — asked about separately, since group membership has its own `left`-date lifecycle under
invariant 8 and should never be touched silently), checks for uncommitted work first, then
`rm -rf`s the folder (not `git rm`, specifically so the gitignored `CONTENTS.md` goes too),
removes the registry row(s), and commits both as one change. Wired into `/perma-help` and
README's command list.

No **Migration notes** — a new command, nothing existing changes shape.

## [1.2.2] — `templates/` is no longer mistaken for a project stream

**Fixed: `templates/` was being discovered as a stream.** Stream discovery is "every directory
containing a `PROJECT.md`", and one of the shipped skeletons was named exactly that — so every
pass that walks streams counted the template directory as a project, reporting its `YYYY-MM-DD`
placeholder as permanent staleness. Confirmed affected: `/perma-consolidate`, `/perma-list`,
`/perma-orchestrate`, `/perma-brief`, and `/perma-help`'s stream count (`runtime/perma-help.sh`'s
`find -name PROJECT.md`, which matches on path depth alone and carries no reference to
`templates/` by name — worth noting since a plan drafted for this fix initially missed it,
having only grepped for the string `templates/`).

The four discovered skeletons are now `templates/*.template.md`. Renamed with `git mv`, so their
history is intact. `perma-register` already looked for these "if present", so registration was
never at risk either way; its wording and README's file table now say `*.template.md` explicitly.
`programme-task-doc.md` is unchanged — it's copied by name and was never discoverable as a stream.

Deliberately not folded in: `templates/` still ships only four of `SPEC.md`'s six canonical
stream files — no `STRATEGY.md` or stream `README.md` skeleton, so a newly registered project
is missing both by default. Same directory, same underlying `axis` review finding (tracked
internally as F27) as the fix above, but a separate defect. Left open on purpose, not fixed here.

No **Migration notes** — machinery only; no existing stream's shape changes, and nothing under
`templates/` is ever a real user's own content.

## [1.2.1] — a marketing + fact-check pass over the docs

A blind review (fresh agent, no prior context) read README/QUICKSTART/SPEC as a cold prospect
would, then fact-checked every checkable claim against the actual source rather than the docs'
own word. The positioning held up; a handful of specific claims didn't.

- **Fixed the dead link on the docs' own key evidence.** README pointed to
  `example/.consolidation/REPORT-example.md` to back up its biggest caveat ("this is
  instruction-following, not a guarantee") — the file never shipped, though `.gitignore` already
  carried a rule promising it would. It now exists, grounded in the example streams already
  there (the bathroom LOG's deliberately-planted PROJECT-behind-LOG gap, Jamie's dated inference
  in the kitchen `PEOPLE.md`, and the kitchen `QUESTIONS.md` deadline that's since passed).
- **QUICKSTART now discloses what `install.sh` actually touches**: the global `~/.claude/CLAUDE.md`
  and `~/.config/agents/AGENTS.md` blocks, and the UserPromptSubmit hook — previously undisclosed,
  despite the safety engineering around them (backup before any in-place edit, refuse on a
  mismatched marker) being worth advertising, not hiding.
- **Fixed the backup section's central claim.** README/QUICKSTART called `make-backup.sh`'s output
  an "off-machine" backup; it writes to `~/Backups` on the same disk, and the script's own last
  line tells you to upload it yourself. Also documented the undisclosed `age` dependency and that
  a second blob it writes contains `~/.claude` credentials.
- **Fixed four checkable overclaims**, each previously wrong in a way a sceptical reader would
  catch in the first ten minutes: "you'll never be nagged twice" (nothing persists that state —
  it's once per session, not once ever), "before your first message lands" (contradicted the
  doc's own later, correct explanation of the UserPromptSubmit hook), the pre-commit guard
  "nudges" (it `exit 1`s and blocks the commit), and "the only thing that talks to a network is
  the optional nightly tidy" (`/perma-upgrade` fetches too, and the nightly is scheduled by
  default, not opt-in).
- **Brought SPEC.md's Claude Code binding up to date** — it omitted `session-load.sh` entirely,
  despite README calling it "the reliable trigger." Also repointed three dangling references
  (`_meta/generative-orchestration-pass.md`, a `_personal/` folder that never shipped, and
  `README → "Writing about people"`, a section that doesn't exist under that name) — including
  the one `.githooks/pre-commit` prints to a user whose commit was just rejected, at the exact
  moment they go looking for the rule it's citing.
- **Smaller fixes**: pluralized "Optional extra" → "Optional extras" and added the shutdown
  nudge, which shipped but was undocumented outside `install.sh`'s own output; added `session-load.sh`
  and the untracked `axis/` folder to README's file table; reconciled the install-time estimate
  (5 vs. 10 minutes) and the `QUESTIONS.md` close-marker format (`[CLOSED YYYY-MM-DD]` vs.
  `[CLOSED YYYY-MM-DD: answer]`) between README and QUICKSTART/SPEC; moved QUICKSTART's
  `rm -rf example/` from step 3 (before the example's exhibits are ever used) to the end, since
  step 3 was deleting reference material steps 5-6 still point at.

No **Migration notes** — docs and comment text only; no stream shape, invariant, or script
behavior changed.

## [1.2.0] — trim the optional extras; a real fix for how upgrades handle removed files

Two of the four "optional extras" are gone, for opposite-sounding but related reasons: neither
one actually served this tool's job of helping you and the AI pick up where you left off.

- **Removed `cogdebt-scan.sh`** (the weekly cognitive-debt check). It's a code-quality monitor,
  not a memory/continuity tool.
- **Removed semantic search (`/perma-search`)**. Its premise — grep misses paraphrases — is a
  human-search problem; an AI agent doesn't need a pre-built embedding index to notice two notes
  are related, it just reads the files and reasons. A bolted-on search layer was solving a
  problem an AI-native tool mostly doesn't have.
- **Programme groups stay, reframed.** Not removed — it has real, proven use and a clear,
  correctly-scoped persona once named properly: a tech lead's own Permanence, tracking a team's
  repos from one vantage point, without anyone else needing to run Permanence. Moved out of
  "Optional extras" in the docs (it never had a real install-time toggle the way events/search
  did, so it never belonged there) and into the base command description.

Removing two shipped features properly meant fixing how upgrades handle a file the template no
longer ships, which `update.sh` had never actually done:

- **Fixed: `update.sh` silently failed to remove a file the template deleted.** It only ever
  did `git checkout $TARGET -- $path`, which does nothing when `$path` no longer exists at
  `$TARGET` — so anyone who already had `cogdebt-scan.sh` or `runtime/search/` would have kept
  an orphaned copy forever after upgrading, with `/perma-upgrade` never mentioning it. A deleted
  path is now always removed on upgrade — customized or not, no negotiation. (Considered, and
  rejected: treating a customized deleted file as a negotiated conflict like a modified one.
  Conflict detection here is purely per-file with no concept of "feature," so a multi-release
  upgrade could surface several unrelated customized files as one flat, ungrouped list to
  reason about individually — tolerable for an ordinary modified file, not worth it for a file
  the template doesn't support at all anymore.) `install.sh` also now cleans up an orphaned
  `perma-cogdebt` scheduled job left by an earlier install, since nothing can reschedule it
  anymore.
- **Fixed the same class of gap in `migrate-from-brain.sh`**, which had no conflict detection at
  all — it wipes and replaces `runtime/`, `.githooks/`, `templates/`, and the root docs
  unconditionally, and its only safety check (no *uncommitted* changes) lets a committed
  customization sail straight through. It now backs up the old versions of those exact paths,
  unconditionally, every time, before replacing them — the standard, ordinary practice of
  keeping the previous version before installing a new one over it, not feature-specific
  detection. Verified against a real reproduction (a scratch install with a customized
  `cogdebt-scan.sh`), not just reasoning.

No **Migration notes** — nothing here changes a stream's shape; the file removal and scheduled-
job cleanup happen automatically as part of the mechanical apply, not as stream content to
migrate.

## [1.1.2] — a stale local tag could break `/perma-upgrade`'s fetch outright

**Fixed: `update.sh` could fail with a misleading "check the URL/access" error.** Its fetch step
pulled tags from the update source without `--force`. If a local tag ever collided by name with a
real release tag pointing at a different commit — the update source's history was ever rewritten
(rebase, `git filter-repo`, a force-pushed tag), or an install had tagged something locally before
ever pulling upstream's tags — the fetch failed outright, and the error message pointed at
network/access, not the real cause. `_machinery` is single-purpose (only ever used to check for
updates); nothing in an install relies on a *local* tag under one of these names, so its tags are
always authoritative here. `--force` on the tags fetch makes that fetch succeed the way it always
should have. Verified against a real reproduction: a scratch install with a deliberately
conflicting local tag now upgrades cleanly instead of failing.

No migration notes — this only changes how the fetch step behaves, not any file shape.

## [1.1.1] — catching up the docs `v1.1.0` left stale

Wording only — no behaviour change, no migration notes.

`v1.1.0` shipped name-based project resolution but left several docs describing only the
old cwd-only behavior:

- **README's "The loops" section and diagram** described only the Claude Code hook-based
  path (SessionStart/UserPromptSubmit), with no mention of the by-name alternative for
  hookless harnesses (desktop apps) that `v1.1.0` actually built. Added a paragraph
  explaining what happens instead when no hooks exist, pointing at QUICKSTART/TOOL-SUPPORT
  for detail. The diagram itself is unchanged and still accurate for the path it shows.
- **The `/perma-register` explanation** didn't mention name-only creation (picking and
  creating a real folder from just a name, with no path at all).
- **The command list** in "What's in here" was missing `/perma-list`.
- **The machine-generated pointer blocks** (`runtime/claude-md-block.md`,
  `runtime/agents-md-block.md`) — injected into `CLAUDE.md`/`AGENTS.md` for harnesses
  without a SessionStart hook — still only described cwd-based resolution. This was the
  most consequential gap: these are the literal instructions Claude Desktop/Cowork and
  Tier 2 tools receive, and neither ever mentioned the by-name path built specifically for
  a harness with no meaningful working directory. Both now say to ask for the project by
  name instead when there's nothing to resolve from cwd.

## [1.1.0] — projects by name, not just by folder

Desktop AI apps (Claude Desktop, ChatGPT Desktop, etc.) have no working-folder hook and no
way for Permanence to set one — that's host-app UI state, and there's no shared mechanism
across vendors for it. Until now, `/perma-startup` and `/perma-shutdown` only worked if the
app's folder happened to be pointed at the right project, which desktop-app users have no
natural reason to remember (unlike VS Code/CLI users, whose folder is already open for the
work itself) — and `/perma-register` still required *someone* to supply a real folder path,
which is a harder blocker for a non-technical user who has never had a reason to think about
folders, but can easily come up with a project name.

- **`/perma-startup <name-or-path>` and `/perma-shutdown <name-or-path>`** now take either a
  Permanence stream/project name *or* an absolute path, resolving straight to that stream
  instead of the current working directory — whichever one you remember. A new
  `runtime/resolve-path.sh` looks up a stream's registered real-world path (if any) for the
  "cross-check the real repo" step; a stream with no registered path just skips that step
  rather than failing.
- **`/perma-register` now works from a name alone, no path required.** Given a path (or a
  path that doesn't exist yet), it behaves as before — creating the folder if needed. Given
  just a name with nothing to point at (*"start a new project called kitchen renovation"*),
  it picks the real folder itself, under `~/Permanence Projects/`, and says where — so
  someone who's never thought about folders never has to. If the name already matches a
  registered stream, it refuses to create a duplicate and points at `/perma-startup <name>`
  instead, since that's a resume, not a new project.
- **Renamed `docs/OTHER-TOOLS.md` → `docs/TOOL-SUPPORT.md`** — the old name promised
  "something other than Claude Code" but the file opens by explaining Claude Code (Tier 1)
  as the baseline, and now covers Claude Desktop too, which isn't cleanly "other than"
  either (its Code tab *is* Claude Code). The new name matches what the file actually is: a
  tool-by-tool support matrix, Claude Code included.
- **`docs/TOOL-SUPPORT.md` now covers Claude Desktop specifically**, for whoever
  configures the machine. Claude Desktop has three tabs, not one plain chat surface — the
  Code tab is Claude Code itself (already fully supported, nothing to grant); Cowork has
  real file access but needs explicit `git`/`mkdir` execution permission granted, the same
  baseline a CLI developer already has; the Chat tab has no persistent file/shell access and
  isn't supported. README's tool-support line points here.
- **The resolved stream is now the active stream for the rest of the conversation** —
  every standing "update the stream when something shifts" write targets it. Switching to a
  different project mid-session (via `/perma-startup <other-name>`) checks first whether the
  one being left has anything undiscussed-in-its-files, and asks before switching rather than
  silently dropping it.
- **New `/perma-list`** — a read-only index of every registered stream (name, what it is,
  when it last moved, its path if any), so a project can be named correctly on the first try
  instead of guessed. Listed in `/perma-help`'s "Finding and talking" section.
- **Fixed: invalid frontmatter YAML in five command files.** A `description:` value
  containing a bare `word:` (colon, then a space) elsewhere in the sentence (`Trigger
  phrases:`, `Pub/sub:`) isn't valid as an unquoted YAML plain scalar — any strict YAML reader (a code editor's
  markdown preview, for one) fails to parse it. Found while adding `perma-list.md`'s own
  frontmatter and confirmed pre-existing in `perma-emit.md` and `perma-help.md`, unrelated
  to this release otherwise. Fixed by YAML-quoting the five affected `description:` values
  (`perma-startup.md`, `perma-shutdown.md`, `perma-list.md`, `perma-emit.md`,
  `perma-help.md`) and teaching `runtime/perma-help.sh`'s plain-text extraction to unwrap
  that one layer of quoting, so `/perma-help`'s own output is unaffected either way.
- **Fixed: `/perma-register` could silently merge two unrelated projects into one stream.**
  Step 3 only checked whether the *path* being registered already existed in
  `_meta/REGISTRY.md` — it never checked whether the proposed *stream name* was already in
  use by a different path. Register project A as `home/kitchen`, then register an unrelated
  project B under the same name, and step 4 would write straight into A's existing
  `PROJECT.md`/`LOG.md`, merging their notes. Found while testing this release's name-based
  lookup, which makes a collision more likely to actually bite (picking a stream by name
  instead of always landing on the right one via cwd). Fixed: step 3 now also refuses and
  asks for a different name if the target stream folder already exists for a different path.

A project registered once is reachable either way from now on — open its folder in VS Code,
or say its name in a desktop app — no per-app setup needed.

No migration notes: purely additive, nothing about existing streams' shape changes, and
cwd-based resolution (VS Code/CLI) behaves exactly as before.

## [1.0.10] — backup is loud now, and registration matches how people actually work

Wording only — no behaviour change, no migration notes.

The local-only, no-automated-backup nature of Permanence was true from the start (see
SPEC.md invariant 7) but easy to miss in the two places people actually read first:

- **README.md** now says it plainly, right next to the `.git` re-init step: nothing
  is backed up unless `runtime/make-backup.sh` is run, there's no remote, and losing
  the machine loses everything if that's the only copy.
- **QUICKSTART.md** gives backup its own early numbered step (right after putting
  Permanence at `~/permanence`), instead of burying it as the last item in a long
  "Optional —" list near the bottom, where someone would only find it after already
  accumulating notes worth losing.

QUICKSTART.md's registration step (previously "4. Set the session's working folder —
then register" / "4b. Register your first project") assumed one specific UI — a
"folder chip in the composer" — that doesn't describe how VS Code or Claude Code CLI
users work (their working directory already is the project) and doesn't map cleanly
onto other desktop apps either. It's now split by actual audience: VS Code/CLI users
need no special step at all, and desktop-app users (Claude Desktop, ChatGPT Desktop,
etc.) are told to just say the project's explicit path when registering — leaning on
`/perma-register`'s existing explicit-path argument, which already supported this and
needed no code change. The container-folder-refusal and "deleting a session is safe"
guidance is kept, reframed as universal rather than tied to one app's UI terminology.

## [1.0.9] — the origin story starts at the actual origin

Wording only — no behaviour change, no migration notes.

The "Why 'Permanence'" section previously opened at "object permanence" as if that
were the tool's first name. It wasn't: this started life as **the brain** — the
author's own daily-driver, in use and shared with colleagues for months before any
of it was public — and only took the "object permanence" name (then Permanence)
during the 2026-08-29 rebrand. The section now says so, and names the GitHub
repo's own brief detour through `object-permanence` as exactly that: a few-day,
repo-naming-only choice that never touched the install folder or product name,
confirmed by checking `migrate-from-brain.sh`'s own header — it was always written
to migrate `brain` → `permanence` directly, never via `object-permanence`, because
nothing structural changed in that window. No new migration script needed as a
result; the existing brain-migration path already covers the real case.

## [1.0.8] — README opening, revisited

Wording only — no behaviour change, no migration notes.

Added a one-line tagline right after the title, naming what the tool is before the
problem narrative makes the case for it (matching the pattern `axis-engineering`'s
README already uses). Broadened the opening problem paragraph: it previously framed
the whole problem as the AI's amnesia; it now also names that the owner forgets too
across several fast-moving projects, and that nothing previously handed the same
picture back to *them*, not just to the AI. "Is the fix" now says "both you and the
AI" instead of burying that in a parenthetical.

## [1.0.7] — the repo is renamed to `permanence`

Wording and repo-identity only — no behaviour change, no migration notes.

`object-permanence` was itself a rename, made in a hurry to stop the repo name,
the `~/permanence` install folder, and the product name all colliding. On
reflection it solved a problem that didn't need solving that way: the repo,
the install folder, and the product are now all simply **Permanence** —
matching what `~/permanence`, `/perma-*`, and the running instance were
already called throughout every doc. The "Why 'Object Permanence'" section
becomes the origin story instead of the current name: the phrase is where the
name came from (the ADHD-community term for the failure mode this tool
exists to fix), not what the tool is called today.

The two README/QUICKSTART bullets explaining why the repo name differed from
the install path are removed — that confusion no longer exists now that
`git clone .../permanence.git` lands in a folder that's already correctly
named. `runtime/.update-source` now points at the new repo URL.

Historical records are untouched on purpose: past CHANGELOG entries and the
`.claude/axis/runs/2026-08-30-object-permanence-two-pass/` and
`.claude/axis/runs/2026-08-31-object-permanence-deep-review/` folders correctly keep
the old name — that's what the repo was actually called when those releases
shipped and those reviews ran, and rewriting them would falsify the record.

GitHub redirects the old `object-permanence` URL automatically, so existing
clones and links keep working.

## [1.0.6] — fixes from a second independent Axis Engineering review

Google Antigravity ran its own Two-Pass Axis Engineering review of this repo — the
same methodology and protocol as the `v1.0.3` review, independently applied by a
different tool — and shared seven findings. The run is documented at
`.claude/axis/runs/2026-08-31-object-permanence-deep-review/`. Each finding was
independently re-verified against the actual code before anything was changed
here; six were real and are fixed (one, on inspection, turned out to already be
fixed in `stop-listen.sh` — only `events-listen.sh` had the gap). No migration
notes — bug fixes only, no change to the data model or canonical file shapes.

- **`cogdebt-scan.sh`** crashed with an unhandled Python `ValueError` when scanning
  a repository with zero `.py` files (true for several genuinely-watchable repos,
  including this one). Now defaults cleanly to an empty report instead.
- **`nightly-consolidate.sh`**'s `--allowedTools` grant hardcoded `$HOME/permanence`
  instead of the `$PERMA` variable that actually respects `PERMA_DIR` — a custom
  install location got permission-denied on every unattended run. This was a gap
  in my own `v1.0.3` fix, which copied a pre-existing pattern without checking it.
- **`update.sh`**'s remote setup (`get-url && set-url || add`) could fall through
  to `add` — which then fails, "remote already exists" — whenever the remote
  existed but `set-url` failed for an external reason. Now an explicit `if/else`.
- **`generate-contents.sh`** word-split on any space in a stream directory name via
  an unquoted `for d in $(...)`. Now piped into a `while read` loop, matching the
  same fix already applied to `.githooks/post-commit` in `v1.0.3`.
- **CI's redaction scan** passed an unquoted file list to `grep`, with the same
  space-splitting exposure. Now null-delimited via `git ls-files -z | xargs -0`.
- **`events-listen.sh`** advanced its delivery cursor *before* confirming the
  message was actually parsed and surfaced — a crash between those two steps
  silently dropped that cross-project event forever. Now advances only after
  the parse succeeds; `stop-listen.sh` already had the correct order.

## [1.0.5] — README polish

Wording and structure only — no behaviour change, no migration notes.

- Dropped the "— a starter" subtitle.
- Added an attribution/license line under the title.
- Added a concrete before/after example right under the pitch, showing what
  opening a session looks like without this tool versus with it.
- Added a small diagram to "The loops" showing the SessionStart →
  UserPromptSubmit → read → (material shift) → write cycle.
- Added a "Why 'Object Permanence'" section — the ADHD-community origin of
  the name, and the author's own reason for building it, matching what
  axis-engineering's README already says about him.

## [1.0.4] — the product is named Object Permanence

Wording only — no behaviour change, no migration notes. Titles, the README's
opening pitch, and mentions of pulling a machinery release now say **Object
Permanence** — the actual product name, matching the repo. Everywhere else
(operational text: "your Permanence", "at `~/permanence`", "Permanence reads
your project context", trigger phrases like "good night Permanence") still
says **Permanence** on purpose — that's the data store itself, a different
thing from the product, and the shorter word is what you'd actually type or
say to it day to day.

## [1.0.3] — fixes from an Axis Engineering Two-Pass review

A Two-Pass review (`.claude/axis/runs/2026-08-30-object-permanence-two-pass/`) found 29
issues in the machinery; this release fixes everything through P2 (19 of them).
No migration notes — nothing here requires a stream to change shape, and every
fix degrades safely for an already-configured install (see the review's own
synthesis for exactly what changed and why).

**P0 — data loss / scope escapes:**
- `install.sh` and `migrate-from-brain.sh` could silently delete everything
  after a `<!-- perma:begin -->` marker in `~/.claude/CLAUDE.md` or a global
  `AGENTS.md` file if the matching end marker was missing or malformed, with
  no backup. Both now verify the marker pair before touching the file, and
  back up first.
- The unattended nightly consolidate held an unscoped `Write` tool despite
  `SPEC.md` documenting the pass as read-only. Scoped to `.consolidation/*`.
- `make-backup.sh` could report a verified success while silently omitting
  uncommitted notes, then prune the previous (actually complete) backup. It
  now checks the tree is clean first, says so loudly if not, and skips
  pruning on an incomplete run.

**P1:**
- `install.sh` could report `done.` after a real failure (an unparseable
  `settings.json`, a failed command copy) — now tracks and reports failures.
- `migrate-from-brain.sh`'s machinery refresh could delete uncommitted local
  edits with no warning — now requires a clean tree first.
- A stale `.perma-lock` (left behind by a crashed review) silently disabled
  the nightly job forever — now ages out with a loud alert past 4 hours.
- `update.sh`'s conflict detection matched by directory prefix, so one
  customized file under `runtime/` excluded the *entire* directory — ~20
  scripts — from an upgrade, and could bump `_meta/VERSION` anyway, hiding
  the gap from every future run. Now matches per file, and only advances
  `VERSION` when nothing was left conflicted. Also fixed a real bash-3.2
  (macOS's `/bin/bash`) crash on an all-conflicted upgrade.
- `_meta/REGISTRY.md` rows with a trailing slash matched nothing; rows
  missing a leading `|` were silently dropped. `resolve-stream.sh` now
  normalizes trailing slashes and validates row shape; `session-start.sh`'s
  own duplicate copy of this parser is gone — it calls the shared script.
- A space in `$HOME` (e.g. `/Users/Anna Smith`) broke every scheduled job
  silently — the generated command re-parses as a second shell command line
  when the job fires, and an unquoted path there word-splits on the space.

**P2:**
- `session-start.sh` and `session-load.sh` resolved "the current workspace"
  two different ways and could disagree under a symlink — both now read the
  same hook-provided `cwd`.
- The pre-commit people-rule guard exempted *every* `README.md`, including a
  stream's own (a canonical file that can hold real content about real
  people) — narrowed to just this repo's own top-level README. A git-quoted
  path header (non-ASCII filenames) silently skipped the whole file — now
  handled. Three benign false positives narrowed.
- `generate-contents.sh` used BSD-only `stat -f`, breaking silently on
  Linux — now tries BSD then GNU.
- The generated launchd plist embedded the scheduled command unescaped;
  `plutil -lint` rejected it. Now XML-escaped.
- `session-load.sh` never set its once-per-session marker without `python3`,
  so the auto-load text repeated on every prompt instead of just the first.
  Now has a non-Python fallback.
- A filename with a space broke `post-commit`'s search-index update via a
  bare `xargs` — now null-delimited throughout.
- The cognitive-debt scan shipped scheduled weekly by default against a
  placeholder watch-list, contradicting its own "opt-in" docs, and could
  silently misreport (or emit false breach events) if pointed at something
  real but non-Python. Now refuses to run unconfigured, and `install.sh`
  only schedules it once it's actually set up. Also fixed an unescaped-JSON
  embedding that let a hostile git commit author name run arbitrary Python
  inside the scan.
- `make-backup.sh` — the only implementation of the custody invariant — was
  referenced by nothing in the documented setup flow; added to QUICKSTART.
- `SPEC.md`'s invariant 5 claimed lock-fencing and worktree-isolation as
  mechanical guarantees; they are conventions the model follows via prompted
  steps, not code that enforces them. Reworded to say so.

**Deliberately not done in this release:** F20 (stream discovery is
implemented three slightly different ways across `perma-help.sh`,
`perma-brief.md`, and `generate-contents.sh`) needs an actual design
decision on the one shared definition, not a mechanical fix — left for a
follow-up.

## [1.0.2] — scheduled tasks can't be hijacked by a second install

Both changes are in `runtime/schedule-task.sh`. No migration notes; existing
installs keep their scheduled jobs exactly as they are.

- **Ownership guard.** A scheduled task's identifier is built from the task name
  and your username, not the install path — deliberately, because one Permanence
  per machine is the intended model and a stable identifier is what makes a
  re-install replace its own job instead of piling up duplicates. The cost was
  that a *second* Permanence on the same machine (most often a test install)
  silently took over the first one's job and repointed it at the wrong directory,
  printing nothing to say so. `schedule_task` and `unschedule_task` now check
  which Permanence an existing job actually runs from and leave it alone if it
  belongs to a different one, explaining what they found and why they stopped.
  Re-installing over your own job is unchanged.
- **Scheduling now says where the job will run from.** The success line named the
  task but not the directory, so a takeover would have been invisible even to
  someone reading the output closely.

## [1.0.1] — installable from GitHub

Documentation and one bug fix. No change to how the machinery behaves, and nothing
for existing streams to adapt to.

- **README**: an install section near the top, with the real clone URL. Two routes —
  hand your AI the repo URL and one instruction, or run three commands yourself.
  Previously the only onboarding note assumed you had been sent a zip, so someone
  finding the repo on GitHub had no stated way in.
- **README + QUICKSTART**: say plainly that the repo is named `object-permanence`
  while the install directory is `~/permanence`, so the clone command names its
  target explicitly instead of landing in the wrong folder. Explain why `.git` is
  discarded and re-initialised, and note that `/perma-upgrade` still works
  afterwards because the upstream URL lives in `runtime/.update-source`.
- **QUICKSTART**: replaced the unusable `git clone <your fork>` placeholder.
- **Install**: both documented paths now make an initial commit. Without one,
  `install.sh` stamped every command `unversioned` and the git hooks never armed.
- **Fix** (`runtime/install.sh`): the fallback printed when `python3` is missing
  hardcoded `$HOME/permanence` in its settings snippet, ignoring `PERMA_DIR`, while
  the main path honoured it.

## [1.0.0] — first public release

Baseline: streams (`PROJECT`/`LOG`/`PEOPLE`/`QUESTIONS`), the four conventions,
`/perma-*` commands, `/perma-upgrade`, opt-in events/search/cognitive-debt-scan,
programme groups. No migration notes — this is the starting point.
