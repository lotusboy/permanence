# Permanence

> Created by **Steven Loftus** (2026) — Licensed under [GPLv3](./LICENSE)

**Permanence is externalised working memory — for you and whichever AI you're using, so neither of you starts from zero, every session.**

You close the laptop, come back tomorrow, and your AI assistant remembers nothing: not the decision you made, not why you ruled out the other approach, not who's waiting on what. With one project, that's a nuisance. With several at once, you forget the details too. You spend the first ten minutes of every session explaining it all again. Or you don't, and the AI quietly repeats a mistake you already fixed once.

**Permanence is the fix.** It holds the state of your ongoing projects — what's happening, who's involved, what's decided, what's open — in plain markdown files and git. It's for any ongoing project you run *with* an AI assistant, not just software: a client engagement, a programme you manage, a piece of writing.

**With it**, you open a project you touched last week:

> Before Claude answers your first message, it has already read `PROJECT.md`, the open `QUESTIONS.md`, and the tail of `LOG.md`. It picks up where you left off, without you saying a word about it.

This isn't a demo. It's the author's actual daily driver, running **14 concurrent project streams** for months, one of them carrying **11,000+ lines across nearly 500 dated entries**. This repo ships with **none of that**: just the machinery, the conventions, and a worked example about home decorating.

---

## Does it work with your AI tool?

| Your tool | What you do yourself |
|---|---|
| **Claude Code**, **Antigravity**, **Devin CLI** | Nothing. Your project's notes load by themselves, and the `/perma-*` commands are there (Permanence's own, which you type to your AI tool, such as `/perma-help`). |
| Tools that read the `AGENTS.md` standard: Codex, GitHub Copilot, Aider, Zed, Windsurf and more | Say *"good morning Permanence"* at the start of each session. |
| Any other tool that can read your files and run commands, Cursor and Gemini CLI included | Paste a short prompt at the start of each session. |
| A chat with no access to your files | It does not work there. |

In **Claude Desktop**, the Code tab is Claude Code. The Cowork tab needs permission to run `git` and `mkdir`. The Chat tab does not work. [docs/TOOL-SUPPORT.md](./docs/TOOL-SUPPORT.md) has the prompt to paste, the detail for each tool, and what to ask your IT team for.

**What must be on your machine first:**

- **macOS or Linux.** On Windows only the installer is tested, and there are known gaps: read the platform notes in [QUICKSTART.md](./QUICKSTART.md) §1 before you try it.
- **Your AI tool.** The installer connects the tools it finds. If you add one later, run the installer again (safe to repeat).
- **`git` and `bash`.** Nothing works without them.
- **`python3`.** Install it first: the installer uses it to connect Claude Code, Antigravity and Devin. Without it, Claude Code needs some settings pasted in by hand, and parts of Permanence do not run. On Antigravity and Devin your notes do not load by themselves and the commands are missing, and pasting settings does not help.

On a Mac, open the Terminal app and run `xcode-select --install`: it gives you both `git` and `python3`.

## Install it — about 10 minutes

**The lazy way: hand your AI this repo and one instruction.** Paste both lines into Claude Code (or any AI assistant with shell access):

> `https://github.com/lotusboy/permanence`
> *"Clone this to `~/permanence`, then read its README.md and QUICKSTART.md and set Permanence up for me."*

**The manual way — three commands:**

```bash
git clone https://github.com/lotusboy/permanence.git ~/permanence
cd ~/permanence && git checkout -q "$(git tag --list 'v*' --sort=-v:refname | head -1)" && rm -rf .git && git init && git add -A && git commit -m "My Permanence"
~/permanence/runtime/install.sh
```

Three things worth saying plainly:

- **Throwing away `.git` and re-initialising is deliberate, not a mistake.** Your Permanence fills up with your own private notes about real projects and real people. It becomes *your* repo with *your* history, not something you'd ever push back here.
- **Nothing is backed up unless you make it happen.** The only saved copy of your notes is on this machine. `runtime/make-backup.sh` makes an encrypted backup and checks that it restores, but it doesn't run by itself, and copying the result off this machine is up to you. Until you do that, losing the machine loses everything. Set-up is in QUICKSTART §2.
- **You can still pull future improvements.** `/perma-upgrade` finds this repo through the file `runtime/.update-source`, not through the git remote you just removed.

Then follow **[QUICKSTART.md](./QUICKSTART.md)** for the rest — mainly registering your first project, which is one sentence spoken to Claude.

**Permanence itself doesn't phone home, but your AI tool usually sends what it reads to the company that runs it.** Permanence is plain markdown and local scripts. Two things in it reach the network, both of them yours:

- the nightly tidy, which runs your own Claude through the `claude` command. The installer schedules it, but it does nothing until you give it a token (QUICKSTART §6);
- `/perma-upgrade`, which fetches from this repo when you ask it to.

**Your AI tool is the exception.** Unless its model runs on your own machine, what it reads from your notes, notes about people included, goes to the company that runs it. Check that your employer or client allows that.

(If you ever push changes to this public repo yourself, the pre-push guard described below also asks it which commits it already has.)

> **Been handed a zip rather than the link?** Same thing — unzip it, move the folder to `~/permanence`, open it in your AI assistant and say *"read README.md and QUICKSTART.md, then set this Permanence up for me."*

---

## The shape

A **stream** is one ongoing concern — a project, an area of life — in its own folder, holding a few files:

- `PROJECT.md` — current state (carries a `Last updated` date)
- `LOG.md` — dated notes, newest first, **append-only**
- `PEOPLE.md` — who's involved, and how to work with them
- `QUESTIONS.md` — open questions (close with `[CLOSED YYYY-MM-DD: answer]`, don't delete)
- (`STRATEGY.md`, `README.md` as needed)

A folder is a stream exactly when it has a `PROJECT.md`. See `example/home/kitchen` for the full set and `example/home/bathroom` for a lighter one.

**Start a stream: `/perma-register`.** Say *"register this project"*. Claude creates the stream, fills it from the project's README if there is one, and adds one row to `_meta/REGISTRY.md`. If you forget, Claude offers it once per session when you do real work in an unregistered project. No folder yet, just an idea? Say *"start a new project called kitchen renovation"* and Permanence makes the folder for you.

**Remove a stream: `/perma-unregister`** takes away the folder and the registry row together. It asks first.

## The four conventions (the real value)

1. **The people-rule.** Notes on people: observable behaviour + impact as *fact*; your read of *why* as a dated, provisional *inference* you revisit; conduct, never fixed character; written as if they'll read it. A guard checks the markdown you commit for phrasing that crosses this line and **stops the commit**, quoting the line. It works by pattern, so false alarms happen; `git commit --no-verify` is the sanctioned override. See `example/home/kitchen/PEOPLE.md`.
2. **Append, don't rewrite.** LOGs grow; questions close with markers, not deletion. The history is the value.
3. **One-way flow.** Permanence reads your project context; project repos never reference Permanence. Keeps private notes out of shared or published code.
4. **Gentle, accurate register.** Blunt thinking is fine in your head; what gets *written down* is rendered kindly and precisely — same meaning, safer key.

## The loops

A **hook** is a script that your AI tool runs by itself at a set moment. This is one session on Claude Code:

```mermaid
flowchart LR
    A[Open a registered project] --> B[SessionStart hook<br/>puts orientation into context]
    B --> C[Your first message]
    C --> D[UserPromptSubmit hook<br/>forces the read: PROJECT + QUESTIONS + LOG tail]
    D --> E[Claude answers, already oriented]
    E -->|something material shifts| F[Claude updates the stream<br/>no separate writer process]
    F -.next session.-> A
```

- **Reading is automatic.** When you open a registered project, one hook tells Claude which stream it belongs to. On your first message, a second hook tells Claude to read that stream before it answers.
- **Writing is an instruction.** Claude is told to update the stream *whenever something material shifts, without being asked*. To be honest about the limit: nothing enforces it. The tidy below helps catch a missed update.
- **Long sessions get a reminder (Claude Code only).** From 60% of the window or 250k tokens, whichever comes first, a hook tells Claude to write back to the stream and then ask you to `/compact`, which shortens the conversation. It says the same when Claude has counted 5 mistakes of its own in the session. Another hook logs each compaction and steers its summary.
- **No hooks in your tool?** Ask for the same two moments yourself: **`/perma-startup <name-or-path>`** reads the stream, and **`/perma-shutdown`** writes back where things stand.
- **The tidy.** `/perma-consolidate` writes a report: project files that are out of date, old inferences about people, duplicates. It changes nothing. `/perma-consolidate-review` lets you decide on each item. See [a real report](./example/.consolidation/REPORT-example.md).
- **Old loose ends come back.** `/perma-brief`, the morning picture across all your streams, lists open items that nobody has touched for more than 14 days, or that are past their `by:` date. [SPEC.md](./SPEC.md) §1 has the rules, and §3 the setting that changes them.
- **Data protection.** `/perma-find` shows where a person appears in your notes, and with `--history` in git history too. `/perma-dp-check` checks this machine: disk encryption, cloud-synced folders, permissions, remotes, backups. Both only read, and neither is legal advice.

## Why "Permanence"

This started life as **the brain** — the author's own daily-driver tool, in use (and shared with colleagues) for months before any of it was public. It was renamed to Permanence on 29 August 2026, after "object permanence" — the ADHD-community term for the exact failure mode this tool exists to fix: things, and people, ceasing to exist the moment they're out of sight or out of context.

The author has ADHD; this tool started as the externalisation of a compensation he already needed for himself. What made it worth building for anyone else: an AI assistant has the *identical* failure mode, every single session, by design. Give both of you a place where state persists, and "out of sight, out of mind" stops being inevitable.

The GitHub repo was called `object-permanence` for a few days around the rename; only the repo's name moved, and it moved back. Still on an old `~/brain` install? [docs/UPGRADE.md](docs/UPGRADE.md) says how to move it by hand.

Companion project (optional, you do not need it to use Permanence): [`axis-engineering`](https://github.com/lotusboy/axis-engineering) — the reasoning methodology this tool is built on, from the same author and the same neurodivergent cognitive profile.

## Optional extras (off until you want them)

- **Shutdown nudge** — a weekday end-of-day reminder to run `/perma-shutdown`: `~/permanence/runtime/shutdown-nudge.sh --install 17:00` (`--uninstall` to stop).
- **A role for the session** — Permanence ships one, the **PM role**: Claude acts as your project manager. It keeps a working board (`WIP.md`) in the stream, decides small things itself, and brings the big ones to you one at a time. On: `echo pm > ~/permanence/runtime/.role`. Off: `echo none` into the same file. More, and how to use a role file of your own: [`runtime/roles/pm.md`](./runtime/roles/pm.md).

## What's in here

| Path | What it is |
|---|---|
| `runtime/` | the machinery: the hooks, `install.sh`, the backup, and `commands/` (the `/perma-*` commands: help, brief, startup, shutdown, list, consolidate, consolidate-review, register, unregister, upgrade, find, dp-check). [docs/TOOLS.md](./docs/TOOLS.md) says what each script is for |
| `.githooks/` | two guards that `install.sh` switches on in `~/permanence`. **Pre-commit** is the people-rule guard. **Pre-push** stops words you list as private from being pushed to the public template, and checks no other push; the list is `~/permanence/_personal/private-words.txt`, and with no such file it does nothing ([docs/TOOLS.md](./docs/TOOLS.md) has its rules). In a separate clone of the template they run only after `git config core.hooksPath .githooks`, run once in that clone |
| `SPEC.md` | how the system works, whatever AI tool you use: the data, the rules, what a tool must do |
| `docs/` | for one specific situation each: [`TOOLS.md`](./docs/TOOLS.md) (what the commands and scripts are for), [`UPGRADE.md`](./docs/UPGRADE.md) (upgrading), [`TOOL-SUPPORT.md`](./docs/TOOL-SUPPORT.md) (your AI tool) |
| `templates/` | blank skeletons for a stream's files, named `*.template.md` so they're never mistaken for a real stream |
| `example/` | a **fictional** Permanence (home decorating/DIY) showing each mechanism in action. **Delete `example/` once your own streams are going** |
| `design/` | design notes, mostly on how each AI tool was connected and what was tried and dropped |
| `_meta/REGISTRY.md` | says which stream each of your project folders loads |

The root holds what you need on day one, what convention puts there, and `SPEC.md`, which the rest answers to. `docs/` can wait.

Forgotten what's available? **`/perma-help`** lists the commands on your machine and shows which background pieces are switched on.

## Staying current

Run **`/perma-upgrade`** any time to get the latest release. Your streams and notes stay as they are. It shows you what will change first, asks about any file that both you and the release changed, and only ever proposes changes to your own streams. Everything lands as normal commits that you can revert. On a private fork, point `runtime/.update-source` at the fork. Walkthrough: [docs/UPGRADE.md](./docs/UPGRADE.md).

## License

Copyright (C) 2026 Steven Loftus. Licensed under the [GNU General Public License v3.0](./LICENSE) — free to use, modify, and distribute, including commercially; a distributed modified version must stay open under the same terms.
