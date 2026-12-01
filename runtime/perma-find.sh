#!/usr/bin/env bash
# perma-find.sh — where in Permanence does a person (or any sensitive string) appear? (v1.16.0)
# ---------------------------------------------------------------------------------
# Why: data protection asks two things this answers. Minimisation: what do we hold about someone, and
# where? Erasure: you cannot remove what you cannot find (perma-forget, planned for v1.17.0, uses this).
#
# Usage:
#   perma-find.sh [--history] [--partial] [--all] <subject> [alias ...]
#       Every alias is searched (a person may be a name, initials and an email). Case-insensitive.
#       Whole words by default ("Al" does not match "also"); --partial matches inside words too.
#       Each file is listed with its count and its first 2 lines, at most 15 files per place; --all
#       lists every match.
#       --history also searches git history: the commits that added or removed the subject (git's
#       pickaxe, `git log -i -S`, which matches inside words), and the commit messages that name it.
#   perma-find.sh --people
#       The people named in every PEOPLE.md ("## Name — role" headings): who is in Permanence.
#
# What is searched:
#   - Every file git tracks in Permanence, and every new file not yet committed (not ignored ones).
#     Results are grouped by stream; perma-meta's log is the root LOG.md; a file in no stream (for
#     example _personal/) is listed under "not in a stream".
#   - The local files git ignores that can still hold notes: _meta/events.jsonl (the /perma-emit
#     outbox), .consolidation/ reports, CONTENTS.md indexes, runtime/logs/ and _meta/reminders.txt.
#     They are listed apart, because they never reach git history but do sit on this disk.
#   - Not searched: backups in ~/Backups (encrypted), and anything outside ~/permanence.
#
# What it cannot do: it finds the identifiers you give it, exhaustively. It cannot find a person it was
# not told about, or a description that identifies someone without naming them.
#
# Read-only; changes no file. Exit 0, or 2 for a usage error.

PERMA="${PERMA_DIR:-$HOME/permanence}"
HERE="$(cd "$(dirname "$0")" && pwd)"

if [ "$#" -eq 0 ]; then
  echo "usage: perma-find.sh [--history] [--partial] [--all] <subject> [alias ...]   |   perma-find.sh --people" >&2
  exit 2
fi
if [ ! -d "$PERMA" ]; then echo "No Permanence at $PERMA."; exit 0; fi
command -v python3 >/dev/null 2>&1 || { echo "perma-find: python3 is missing." >&2; exit 0; }

python3 - "$PERMA" "$HERE/list-streams.sh" "$@" <<'PY'
import os
import re
import subprocess
import sys

PERMA, LISTER, args = sys.argv[1], sys.argv[2], sys.argv[3:]
history = partial = people = show_all = False
terms = []
for a in args:
    if a == "--history":
        history = True
    elif a == "--partial":
        partial = True
    elif a == "--people":
        people = True
    elif a == "--all":
        show_all = True
    elif a.startswith("--"):
        print("perma-find: unknown option %s" % a, file=sys.stderr)
        sys.exit(2)
    elif a.strip():
        terms.append(a.strip())

IGNORED_STORES = ["_meta/events.jsonl", "_meta/reminders.txt", ".consolidation", "runtime/logs"]
SKIP_DIRS = {".git", "__pycache__", ".venv", ".index", ".pytest_cache"}


def git(*a):
    p = subprocess.run(["git", "-C", PERMA, *a], capture_output=True, encoding="utf-8", errors="replace")
    return p.stdout if p.returncode == 0 else None


def streams():
    out = subprocess.run(["bash", LISTER], capture_output=True, encoding="utf-8", errors="replace").stdout
    pairs = [ln.split("\t", 1) for ln in out.splitlines() if "\t" in ln]
    return [(n, f.rstrip("/")) for n, f in pairs]


STREAMS = streams()


def stream_of(rel):
    if rel == "LOG.md":
        return "perma-meta"
    best = None
    for name, folder in STREAMS:
        if rel == folder or rel.startswith(folder + "/"):
            if best is None or len(folder) > len(best[1]):
                best = (name, folder)
    return best[0] if best else "not in a stream"


def read(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if b"\0" in data[:8000]:
        return None  # binary
    return data.decode("utf-8", errors="replace").splitlines()


if people:
    found = []
    for name, folder in STREAMS:
        lines = read(os.path.join(PERMA, folder, "PEOPLE.md")) or []
        for i, ln in enumerate(lines, 1):
            m = re.match(r"^##\s+(.+?)\s*$", ln)
            if not m or m.group(1).startswith("<"):
                continue
            who, _, role = m.group(1).partition(" — ")
            found.append((name, i, who.strip(), role.strip()))
    if not found:
        print("No people are named in any PEOPLE.md.")
        sys.exit(0)
    print("People named in PEOPLE.md files: %d" % len(found))
    for name, i, who, role in found:
        print("  %s · PEOPLE.md:%d · %s%s" % (name, i, who, (" — " + role) if role else ""))
    sys.exit(0)

if not terms:
    print("usage: perma-find.sh [--history] [--partial] [--all] <subject> [alias ...]", file=sys.stderr)
    sys.exit(2)

if git("rev-parse", "--git-dir") is None:
    print("perma-find: %s is not a git repository." % PERMA)
    sys.exit(0)

if partial:
    PATTERN = re.compile("|".join(re.escape(t) for t in terms), re.I)
else:
    PATTERN = re.compile("|".join(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(t) for t in terms), re.I)


def snippet(line, m, width=110):
    line = line.strip()
    if len(line) <= width:
        return line
    start = max(0, min(m.start() - width // 3, len(line) - width))
    s = line[start:start + width]
    return ("…" if start else "") + s + ("…" if start + width < len(line) else "")


def search(rels):
    hits = []
    for rel in rels:
        lines = read(os.path.join(PERMA, rel))
        if lines is None:
            continue
        for i, ln in enumerate(lines, 1):
            m = PATTERN.search(ln)
            if m:
                hits.append((rel, i, snippet(ln, m)))
    return hits


tracked = (git("ls-files", "-z", "-c", "-o", "--exclude-standard") or "").split("\0")
tracked = sorted({r for r in tracked if r and os.path.isfile(os.path.join(PERMA, r))})

ignored = []
for store in IGNORED_STORES:
    p = os.path.join(PERMA, store)
    if os.path.isfile(p):
        ignored.append(store)
    elif os.path.isdir(p):
        for root, dirs, files in os.walk(p):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            ignored.extend(os.path.relpath(os.path.join(root, f), PERMA) for f in files)
for root, dirs, files in os.walk(PERMA):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    if "CONTENTS.md" in files:
        ignored.append(os.path.relpath(os.path.join(root, "CONTENTS.md"), PERMA))
ignored = sorted(set(ignored) - set(tracked))

current, local = search(tracked), search(ignored)
FILES_SHOWN, LINES_SHOWN = 15, 2


def plural(n, word, many=None):
    return "%d %s" % (n, word if n == 1 else (many or word + "s"))


def show(hits, indent):
    """Each file with its count and its first lines; with --all, every line of every file."""
    byfile = {}
    for rel, i, text in hits:
        byfile.setdefault(rel, []).append((i, text))
    order = sorted(byfile, key=lambda f: (-len(byfile[f]), f))
    for k, rel in enumerate(order):
        if not show_all and k == FILES_SHOWN:
            rest = len(order) - k
            print("%s… and %d more file%s (--all lists every match)" % (indent, rest, "" if rest == 1 else "s"))
            break
        rows = byfile[rel]
        print("%s%s: %s" % (indent, rel, plural(len(rows), "match", "matches")))
        for i, text in (rows if show_all else rows[:LINES_SHOWN]):
            print("%s  %d  %s" % (indent, i, text))
        if not show_all and len(rows) > LINES_SHOWN:
            print("%s  …" % indent)


print("perma-find: %s%s" % (", ".join('"%s"' % t for t in terms),
                            "" if not partial else " (inside words too)"))

if current:
    groups = {}
    for h in current:
        groups.setdefault(stream_of(h[0]), []).append(h)
    nfiles = len({h[0] for h in current})
    print("\nIn Permanence's files: %s in %s, %s" % (
        plural(len(current), "match", "matches"), plural(nfiles, "file"), plural(len(groups), "place")))
    for g in sorted(groups, key=lambda k: (k == "not in a stream", k)):
        hits = groups[g]
        print("  %s — %s in %s" % (g, plural(len(hits), "match", "matches"), plural(len({h[0] for h in hits}), "file")))
        show(hits, "    ")
else:
    print("\nIn Permanence's files: no matches.")

if local:
    print("\nIn local files git ignores (never in history, but on this disk): %s in %s" % (
        plural(len(local), "match", "matches"), plural(len({h[0] for h in local}), "file")))
    show(local, "    ")
else:
    print("\nIn local files git ignores: no matches.")

if history:
    changed, named = set(), set()
    for t in terms:
        changed.update((git("log", "--all", "-i", "-S" + t, "--format=%H") or "").split())
        named.update((git("log", "--all", "-i", "-F", "--grep=" + t, "--format=%H") or "").split())
    print("\nIn git history: %d commit%s added or removed it; %d commit message%s name%s it." % (
        len(changed), "" if len(changed) == 1 else "s", len(named),
        "" if len(named) == 1 else "s", "s" if len(named) == 1 else ""))
    shown = sorted(changed | named)
    if shown:
        out = git("show", "-s", "--format=%h %ad %s", "--date=short", *shown[:200]) or ""
        lines = out.splitlines()
        lines.sort(key=lambda l: l.split(" ")[1] if " " in l else "")
        for ln in lines[:10]:
            print("    " + ln)
        if len(shown) > 10:
            print("    … and %d more" % (len(shown) - 10))

total = len(current) + len(local)
print("\nTotal: %s in files%s." % (plural(total, "match", "matches"),
                                  "" if history else " (add --history to search git history too)"))
PY
