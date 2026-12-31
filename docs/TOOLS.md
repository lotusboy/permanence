# Every command and script, on one page

Everything here is Permanence's core: streams, session loading, the daily and periodic commands. It
works on every supported tool. The project team (the team commands, the gate and the ledgers) was a
second group here until v1.12.0. It moved to [bakehouse](https://github.com/lotusboy/bakehouse), a plugin for Claude Code.

`/perma-help` prints the commands installed on your machine and which background pieces are
switched on. This page is the fixed reference.

## Commands

| Command | Group | What it does |
|---|---|---|
| `/perma-startup` | core | Morning: where you left off in this project, and two or three next options. Read-only. |
| `/perma-shutdown` | core | Evening: writes where things stand into the stream and hands back done, in flight, first move tomorrow. |
| `/perma-brief` | core | Current state across all your streams. Read-only. |
| `/perma-list` | core | Lists every registered stream. Read-only. |
| `/perma-register` | core | Registers an existing project as a stream, seeded from its README. |
| `/perma-unregister` | core | Removes a stream and its registry row. Asks first. |
| `/perma-consolidate` | core | Periodic tidy, part one: reads every stream and writes a report of proposed changes. Changes nothing. |
| `/perma-consolidate-review` | core | Periodic tidy, part two: you decide each proposal, then the accepted ones are applied. |
| `/perma-upgrade` | core | Upgrades the machinery to the latest release; shows the plan first. |
| `/perma-help` | core | Lists the installed commands and what is switched on. |
| `/perma-find` | core | Finds where a person (or any sensitive string) appears in Permanence: every file git lists (ignored files too), every file and folder name, each nested repository and, with `--history`, git history. Read-only. |
| `/perma-dp-check` | core | Data-protection check of this machine's Permanence: disk encryption, cloud-synced folders, folder permissions, remotes, links out, encrypted backups, each stream's data-protection record, and whether `git filter-repo` is installed. Read-only. |

## Scripts in `runtime/`

You rarely run these by hand: hooks, commands and the installer call them. Each script's header
comment is its full reference.

### Core: session and streams

| Script | What it is for |
|---|---|
| `session-start.sh` | Session-start hook: resolves the stream for the working folder and says what to load. |
| `session-load.sh` | First-prompt hook: forces the read of the stream's files. |
| `context-meter.sh` | Every-prompt hook: from 60% of the window or 250k tokens, whichever comes first (`runtime/.context-warn` changes it), or at a drift count of 5, says to write back and compact. |
| `pre-compact.sh` | Compaction hook: logs each compaction, and gives the summary standing instructions (`runtime/.compact-instructions` replaces them). |
| `resolve-stream.sh`, `resolve-path.sh` | Look up a folder's stream, or a stream's folder, in `_meta/REGISTRY.md`. |
| `stale-loops.sh` | The brief's "Stale loops" section: open questions and board rows more than 14 days old or past their `by:` date, and LOG lines with a marker phrase. `stale-loops.sh <stream>` gives one line for one stream. `runtime/.stale-loops` changes the 14 days, or says `off`. |
| `perma-find.sh` | Where a person (or any string) appears: every file git lists in Permanence and in each nested repository (ignored files too) and every file name; with `--history`, every object in each git store (`.git` folders, bare repositories, `.git/modules`) and every other file in each git folder. Matches on raw bytes in UTF-8, Windows-1252, UTF-16 and JSON `\uXXXX` escapes, any case, composed or decomposed. Links are never followed. Every file on disk is searched or named; an "On disk" line, counted by `find`, shows where each went. `--people` lists the people named in PEOPLE.md files. Read-only. |
| `perma-dp-check.sh` | Data-protection check: disk encryption, cloud-synced folders, folder permissions, remotes (nested repositories too), links out of Permanence, encrypted backups, each stream's `Data protection:` record, and whether `git filter-repo` is installed. Read-only. |
| `list-streams.sh` | The one list of streams: every folder with a `PROJECT.md`, `perma-meta` first. `--count` counts them; `--check` names a registered stream with no `PROJECT.md`. |
| `perma-help.sh` | What `/perma-help` prints. |

### Core: install, upgrade, backup, schedule

| Script | What it is for |
|---|---|
| `install.sh` | Wires Permanence into each AI tool found on the machine. Safe to re-run. |
| `bindings/<tool>/detect`, `wire` | One pair per supported tool; `install.sh` runs them ([TOOL-SUPPORT.md](./TOOL-SUPPORT.md)). |
| `update.sh` | The engine behind `/perma-upgrade` ([UPGRADE.md](./UPGRADE.md)). |
| `make-backup.sh` | Makes one encrypted backup file of the whole Permanence. |
| `nightly-consolidate.sh`, `schedule-task.sh` | The scheduled read-only consolidation, and the helper that schedules it. |
| `timeline.sh` | Prints Permanence's recent history, one line per commit (its date and its subject): the last 30 commits, or the last N with `timeline.sh N` (1 to 1000). `/perma-consolidate` runs it in place of `git log`, because the nightly run is granted this script and not `git log`. |
| `shutdown-nudge.sh` | Optional weekday reminder to run `/perma-shutdown`. |

### Core: git hooks (`.githooks/`)

| Hook | What it is for |
|---|---|
| `pre-commit` | The people-rule guard: checks the lines you are about to commit in Markdown files, and stops the commit when one looks like a breach. In `~/permanence` that covers your notes. In a working clone of the template, once switched on there (see below), it checks the template's own Markdown in the same way. It passes over the `README.md` at the root and the `.githooks/` folder. |
| `pre-push` | Stops a push to the public template when a commit it would add contains a word from your private list, `~/permanence/_personal/private-words.txt`. The template is the owner and the repository named in `runtime/.update-source`, however the rest of the address is written. A push to anywhere else goes on unchecked, and one line says so. For a new branch or tag it asks the template which commits it has, and checks the others. A list that is there but cannot be read stops a push to the template. With no list, or none with a pattern in it, it does nothing and says nothing. |

`install.sh` switches both hooks on in `~/permanence`, by setting `core.hooksPath` there. It does not set it in a
separate working clone of the template (the one you push to the public template from): there the hooks run
only after `git config core.hooksPath .githooks`, run once in that clone.

### Core: optional extras

`runtime/roles/` holds the role an owner can give the main session (`pm.md`). Permanence ships no
agents and no skills since v1.12.0: they moved to bakehouse with the team.
