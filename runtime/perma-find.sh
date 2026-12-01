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
#       The words of a subject match across a line break or a non-breaking space ("Alice" at the end
#       of one line and "Smith" at the start of the next); a straight apostrophe matches a curly one;
#       text is compared in one Unicode form (NFC), so "é" written either way matches.
#       Each file is listed with its count and its first 2 lines, at most 15 files per place; --all
#       lists every match. File and folder names that match are listed too.
#       --history also searches git history, the reflog included: the commits that changed how often
#       the subject appears (git's pickaxe, `git log -i -S`), and the commit messages that name it.
#       Both match inside words. The newest 10 commits are shown.
#   perma-find.sh --people
#       The people named in every PEOPLE.md ("## Name — role" headings): who is in Permanence.
#
# What is searched:
#   - Every file git tracks in Permanence, and every new file not yet committed, including the files of
#     a git repository nested inside Permanence (committed as a gitlink or not). Results are grouped by stream; perma-meta's log is the
#     root LOG.md; a file in no stream (for example _personal/) is listed under "not in a stream".
#   - Every local file git ignores (the /perma-emit outbox, consolidation reports, CONTENTS.md indexes,
#     runtime/logs/, .claude/ and the rest), except machinery caches that hold no notes: __pycache__/,
#     *.pyc, .pytest_cache/, runtime/search/.venv/, runtime/search/.index/, *.lock and .DS_Store. They
#     are listed apart, because they never reach git history but do sit on this disk.
#   - A UTF-16 file (with its byte-order mark) is read. A file that is not valid UTF-8 is read twice, as
#     UTF-8 and as Windows-1252 (Latin-1), and a match in either counts. Any other file with a NUL byte is
#     binary. A binary file, a file that cannot be read (a link to nothing too), and a link to a folder
#     outside Permanence are not searched, and are named under "Not searched". A link to a file is
#     searched, and named when the file lives outside Permanence.
#
# The rule for changing this script: a change may add matches, never lose one. The guard test
# (test_guard_every_case_any_round_handled_is_still_found) holds every case it has learned.
#   - --history covers Permanence's own history and each nested repository's, merge commits included.
#
# What it cannot find: a person it was not told about; a description that identifies someone without
# naming them; anything outside ~/permanence (backups in ~/Backups are encrypted, and other copies are
# the owner's to find; a link out is named, not followed); a name split by anything but whitespace (a
# hyphen at a line break, a markdown quote marker); in history, a subject that appears only in a file's
# old name, or an edit that leaves its count unchanged.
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
import bisect
import os
import re
import subprocess
import sys
import unicodedata

try:
    sys.stdout.reconfigure(errors="replace")  # a cp1252 console prints "?" for a character, not a traceback
except (AttributeError, ValueError):
    pass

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
        terms.append(unicodedata.normalize("NFC", a.strip()))

CACHE_DIRS = {"__pycache__", ".pytest_cache"}  # machinery caches, never notes
CACHE_PREFIXES = ("runtime/search/.venv/", "runtime/search/.index/")
CACHE_NAMES = (".pyc", ".lock", ".DS_Store")


def nfc(s):
    return unicodedata.normalize("NFC", s)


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
    """The file's readings: a list of texts (NFC, "\n" line ends), searched in turn. None if it cannot be
    read; False if it is binary. A file that is not valid UTF-8 is read twice, as UTF-8 and as
    Windows-1252, and a match in either counts: one stray byte must not hide the UTF-8 names in it."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texts = [data.decode("utf-16", errors="replace")]
    elif b"\0" in data:
        return False
    else:
        try:
            texts = [data.decode("utf-8")]
        except UnicodeDecodeError:
            texts = [data.decode("utf-8", errors="replace"), data.decode("cp1252", errors="replace")]
    return [nfc(t.replace("\r\n", "\n").replace("\r", "\n")) for t in texts]


if people:
    found = []
    for name, folder in STREAMS:
        text = (read(os.path.join(PERMA, folder, "PEOPLE.md")) or [""])[0]
        for i, ln in enumerate(text.split("\n"), 1):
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


def pattern(word, sep):
    """One regex for every subject. `word` is what may not touch a match; `sep` joins a subject's words."""
    alts = []
    for t in terms:
        body = sep.join(re.sub(r"['’]", "['’]", re.escape(w)) for w in t.split())
        alts.append(body if partial else r"(?<!%s)%s(?!%s)" % (word, body, word))
    return re.compile("|".join(alts), re.I)


TEXT = pattern(r"\w", r"[\s\u00a0]+")            # \w is Unicode: "Ann" does not match inside "Anné"
NAME = pattern(r"[^\W_]", r"[\s\u00a0_.-]+")     # in a path, "_", "." and "-" separate words


def snippet(seg, pos, width=110):
    line = seg.strip()
    pos = max(0, pos - (len(seg) - len(seg.lstrip())))
    if len(line) <= width:
        return line
    start = max(0, min(pos - width // 3, len(line) - width))
    s = line[start:start + width]
    return ("…" if start else "") + s + ("…" if start + width < len(line) else "")


skipped, unreadable, links, files_out, repos = [], [], [], [], []


def search(rels):
    hits = []
    for rel in rels:
        texts = read(os.path.join(PERMA, rel))
        if texts is False:
            skipped.append(rel)
            continue
        if texts is None:
            unreadable.append(rel)
            continue
        found = {}
        for text in texts:
            starts = None
            for m in TEXT.finditer(text):
                if starts is None:
                    starts = [0] + [n.end() for n in re.finditer("\n", text)]
                i = bisect.bisect_right(starts, m.start())
                if i in found:
                    continue  # one hit per line, as the count says, whichever reading found it
                ls = starts[i - 1]
                le = text.find("\n", m.end())
                seg = text[ls:le if le >= 0 else len(text)].replace("\n", " ")
                found[i] = snippet(seg, m.start() - ls)
        hits.extend((rel, i, found[i]) for i in sorted(found))
    return hits


TOP = os.path.realpath(PERMA)


def outside(target):
    return target != TOP and not target.startswith(TOP + os.sep)


def link(rel, out):
    """A link. To a folder: not followed (its contents are searched where they sit, if inside
    Permanence), and named if it leads outside. To a file: searched like any file, and named if the
    file lives outside. To nothing: named as not readable."""
    rel = rel.rstrip("/")
    target = os.path.realpath(os.path.join(PERMA, rel))
    if os.path.isdir(target):
        if outside(target):
            links.append("%s → %s" % (rel, target))
    elif os.path.isfile(target):
        out.append(rel)
        if outside(target):
            files_out.append("%s → %s" % (rel, target))
    else:
        unreadable.append("%s (a link to nothing)" % rel)


def listed(*opts):
    """Files from `git ls-files`. A folder it names is a nested git repository, untracked ("x/") or
    committed as a gitlink ("x"): its files are walked, and it is remembered for --history."""
    out = []
    for rel in (git("ls-files", "-z", *opts) or "").split("\0"):
        if not rel:
            continue
        full = os.path.join(PERMA, rel)
        if os.path.islink(full.rstrip("/")):
            link(rel, out)
        elif os.path.isdir(full):
            for root, dirs, files in os.walk(full):
                if ".git" in dirs or ".git" in files:
                    repos.append(root)
                for name in [n for n in dirs + files if n != ".git"]:
                    sub = os.path.relpath(os.path.join(root, name), PERMA).replace(os.sep, "/")
                    if os.path.islink(os.path.join(root, name)):
                        link(sub, out)
                    elif name in files:
                        out.append(sub)
                dirs[:] = [d for d in dirs if d != ".git" and not os.path.islink(os.path.join(root, d))]
        elif os.path.isfile(full):
            out.append(rel)
    return out


def cache(rel):
    return (any(part in CACHE_DIRS for part in rel.split("/")) or rel.startswith(CACHE_PREFIXES)
            or rel.endswith(CACHE_NAMES))


tracked = sorted(set(listed("-c", "-o", "--exclude-standard")))
ignored = sorted(set(r for r in listed("-o", "-i", "--exclude-standard") if not cache(r)) - set(tracked))

current, local = search(tracked), search(ignored)
names = [r for r in tracked + ignored if NAME.search(nfc(r))]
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

if names:
    print("\nFile names that match: %d" % len(names))
    for rel in (names if show_all else names[:FILES_SHOWN]):
        print("    " + rel)
    if not show_all and len(names) > FILES_SHOWN:
        print("    … and %d more (--all lists them all)" % (len(names) - FILES_SHOWN))


def few(items):
    return ", ".join(items[:5]) + (", …" if len(items) > 5 else "")


if files_out:
    print("\nSearched, but outside Permanence (linked files): %s" % few(files_out))

if skipped or unreadable or links:
    print("\nNot searched:")
    if skipped:
        print("    %s (binary): %s" % (plural(len(skipped), "file"), few(skipped)))
    if unreadable:
        print("    %s that could not be read: %s" % (plural(len(unreadable), "file"), few(unreadable)))
    if links:
        print("    %s to folders outside Permanence, not followed: %s" % (plural(len(links), "link"), few(links)))

if history:
    # Permanence's own history and each nested repository's. -m looks inside merge commits too (a
    # merge resolution, a stash). A key is (repository, commit).
    changed, named = {}, {}
    for repo in [PERMA] + sorted(set(repos)):
        for t in terms:
            for found, opt in ((changed, "-S" + t), (named, "--grep=" + t)):
                out = subprocess.run(["git", "-C", repo, "log", "--all", "--reflog", "-m", "-i", "-F", opt,
                                      "--format=%ct %H"], capture_output=True, encoding="utf-8", errors="replace")
                for ln in (out.stdout if out.returncode == 0 else "").splitlines():
                    ct, _, h = ln.partition(" ")
                    found[(repo, h)] = int(ct)
    print("\nIn git history: %d commit%s added or removed it; %d commit message%s name%s it." % (
        len(changed), "" if len(changed) == 1 else "s", len(named),
        "" if len(named) == 1 else "s", "s" if len(named) == 1 else ""))
    both = {**changed, **named}
    newest = sorted(both, key=lambda k: (-both[k], k))[:10]
    for repo, h in newest:
        where = "" if repo == PERMA else "(%s) " % os.path.relpath(repo, PERMA)
        out = subprocess.run(["git", "-C", repo, "show", "-s", "--format=%h %ad %s", "--date=short", h],
                             capture_output=True, encoding="utf-8", errors="replace").stdout.strip()
        if out:
            print("    " + where + out)
        if len(both) > 10:
            print("    … and %d more (older)" % (len(both) - 10))

total = len(current) + len(local)
print("\nTotal: %s in files%s." % (plural(total, "match", "matches"),
                                  "" if history else " (add --history to search git history too)"))
PY
