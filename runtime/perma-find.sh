#!/usr/bin/env bash
# perma-find.sh — where in Permanence does a person (or any sensitive string) appear? (v1.17.0)
# ---------------------------------------------------------------------------------
# Why: data protection asks two things this answers. Minimisation: what do we hold about someone, and
# where? Erasure: you cannot remove what you cannot find (perma-forget, planned, will use this).
#
# Usage:
#   perma-find.sh [--history] [--partial] [--all] <subject> [alias ...]
#       Every alias is searched (a person may be a name, initials and an email).
#       --history also searches git history: every object in each repository's store.
#       --partial matches inside words too. --all lists every item of every list.
#   perma-find.sh --people
#       The people named in every PEOPLE.md ("## Name — role" headings): who is in Permanence.
#
# Two sources of truth.
#   1. The working tree is what `git ls-files --cached --others` lists: tracked, new and ignored files.
#      This is done in Permanence and in each nested repository (a gitlink or an untracked repository),
#      each run as its own repository. Machinery caches among the ignored files are skipped and counted:
#      __pycache__/, .pytest_cache/, runtime/search/.venv/, runtime/search/.index/, *.pyc, *.lock and
#      .DS_Store. Every listed path's name is searched too.
#   2. With --history: every object in each repository's store, from `git cat-file --batch-all-objects`.
#      That is every file version, every name in every folder listing (old names too), every commit
#      (message, author and committer lines), stash, reflog-only and dangling objects. Also the text
#      files .git/COMMIT_EDITMSG, .git/MERGE_MSG and everything under .git/logs/ (names too).
#
# One matcher, on raw bytes. Each subject becomes one byte pattern that covers:
#   - four encodings: UTF-8, Windows-1252 (Latin-1), UTF-16 LE and UTF-16 BE;
#   - every Unicode spelling of each letter: composed, decomposed or partly composed (NFC, NFD);
#   - both cases, for every letter Python's case-insensitive matching pairs (non-ASCII letters too);
#   - words joined by any run of whitespace, a line break or a non-breaking space;
#   - a straight apostrophe or a curly one.
#   A file with NUL bytes is searched like any other.
#   Whole words: a match may not touch an ASCII letter or digit. Everything else is a word edge,
#   "_" and non-ASCII letters included. So "Al" matches in "Al_x" and in "caféAl", but not in "also"
#   or "Al2". In a file name, "_", "." and "-" also join words.
#   A pre-check makes this fast: it looks for a short piece of the subject in each encoding, and runs the
#   full pattern only around the places it is found. Every match contains that piece, so the pre-check
#   cannot lose a match. PERMA_FIND_NO_PRECHECK=1 turns it off (the tests compare both).
#
# Named, not searched:
#   - a link: it is never followed. A link to something outside Permanence is named ("leads outside
#     Permanence"); a link to nothing is named; a link to something inside is searched where it sits;
#   - a compressed or packed file (gzip, zip, .docx, PDF, images and the like): its raw bytes are
#     searched, but not what is compressed inside it;
#   - a file that cannot be read; a nested folder git lists as a repository that has none on disk;
#   - machinery caches, as a count;
#   - everything outside ~/permanence.
# Flagged for the erasure tool: matched files with NUL bytes (they need whole-file removal), matches in
# file names (they need a path rename), and every nested repository (each has its own history).
#
# The rule for changing this script: a change may add matches, never lose one. The guard tests
# (test_guard_*) hold every case and every shape it has learned.
#
# What it cannot find: a person it was not told about; a description that identifies someone without
# naming them; anything outside ~/permanence; text inside compressed files; a name split by anything but
# whitespace (a hyphen at a line break, a markdown quote marker); a name in another encoding (UTF-32,
# Shift-JIS, ...).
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
import functools
import itertools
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

PRECHECK = os.environ.get("PERMA_FIND_NO_PRECHECK") != "1"
TOP = os.path.realpath(PERMA)
CACHE_DIRS = {"__pycache__", ".pytest_cache"}  # machinery caches, never notes
CACHE_PREFIXES = ("runtime/search/.venv/", "runtime/search/.index/")
CACHE_NAMES = (".pyc", ".lock", ".DS_Store")


def nfc(s):
    return unicodedata.normalize("NFC", s)


def plural(n, word, many=None):
    return "%d %s" % (n, word if n == 1 else (many or word + "s"))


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


def as_text(data):
    """Bytes to text for display: UTF-16 with a byte-order mark, else UTF-8, else Windows-1252."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


if people:
    found = []
    for name, folder in STREAMS:
        try:
            with open(os.path.join(PERMA, folder, "PEOPLE.md"), "rb") as f:
                text = nfc(as_text(f.read()))
        except OSError:
            continue
        for i, ln in enumerate(text.splitlines(), 1):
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


def git(repo, *a):
    p = subprocess.run(["git", "-C", repo, *a], capture_output=True)
    return p.stdout if p.returncode == 0 else None


if git(TOP, "rev-parse", "--git-dir") is None:
    print("perma-find: %s is not a git repository." % PERMA)
    sys.exit(0)

# ---- The matcher -----------------------------------------------------------------------------------

ENCODINGS = (("utf-8", 1), ("cp1252", 1), ("utf-16-le", 2), ("utf-16-be", 2))
ALL = "".join(chr(i) for i in range(0x110000) if not 0xD800 <= i < 0xE000)
SPACES = sorted(set(re.findall(r"\s", ALL)))  # every whitespace character (the NBSP is one)
COMPOSED = {}  # a character -> the other single characters that normalise to it (the Ohm sign -> Omega)
for _x in ALL:
    _d = unicodedata.decomposition(_x)
    if _d and _d[0] != "<":
        _n = nfc(_x)
        if _n != _x and len(_n) == 1:
            COMPOSED.setdefault(_n, set()).add(_x)


def encode(s, enc):
    try:
        return s.encode(enc)
    except UnicodeEncodeError:
        return None


@functools.lru_cache(maxsize=None)
def spellings(c):
    """Every way to write the character c: each case Python's case-insensitive matching pairs with it
    (the Kelvin sign with "k" too), each canonically equal spelling (composed, decomposed, partly
    composed, marks in either order), and both apostrophes."""
    if c in "'’":
        return {"'", "’"}
    out = set()
    for m in re.finditer(re.escape(c), ALL, re.I):
        y = m.group()
        d = unicodedata.normalize("NFD", y)
        out |= {y, d} | COMPOSED.get(y, set())
        marks = d[1:]
        if 0 < len(marks) <= 4:
            for p in set(itertools.permutations(marks)):
                for j in range(len(p) + 1):
                    cand = nfc(d[0] + "".join(p[:j])) + "".join(p[j:])
                    if nfc(cand) == nfc(y):
                        out.add(cand)
    return out


CAP = 16  # the most pre-check pieces per encoding


def piece(alts):
    """The pre-check pieces for one encoding: every byte form (ASCII lowered) of the run of characters
    whose shortest form is longest, with at most CAP forms. None if the best is under 2 bytes."""
    best = None
    for word in alts:
        for i in range(len(word)):
            forms = {b""}
            for a in word[i:]:
                forms = {f + x.lower() for f in forms for x in a}
                if len(forms) > CAP:
                    break
                score = (min(map(len, forms)), -len(forms))
                if best is None or score > best[0]:
                    best = (score, set(forms))
    return best[1] if best and best[0][0] >= 2 else None


class Subject:
    """One subject, compiled. rx: one bytes regex, a named group per encoding. pieces: the pre-check
    pieces (None: no pre-check). reach: the most bytes one word can take; words: how many words."""

    def __init__(self, text, name):
        self.text, self.words = text, text.split()
        seps = SPACES + (["_", ".", "-"] if name else [])
        branches, self.pieces, self.reach = [], set(), 0
        for k, (enc, unit) in enumerate(ENCODINGS):
            alts = []
            for w in self.words:
                word = []
                for c in w:
                    forms = sorted({b for b in (encode(s, enc) for s in spellings(c)) if b}, key=lambda b: (-len(b), b))
                    if not forms:
                        break
                    word.append(forms)
                if len(word) < len(w):
                    alts = None
                    break
                alts.append(word)
            if not alts:
                continue  # the subject cannot be written in this encoding
            sep = b"(?:" + b"|".join(re.escape(b) for b in sorted({encode(s, enc) for s in seps} - {None})) + b")+"
            body = sep.join(b"".join(b"(?:" + b"|".join(map(re.escape, a)) + b")" for a in word) for word in alts)
            if not partial:
                letter = (b"[A-Za-z0-9]", b"[A-Za-z0-9]\\x00", b"\\x00[A-Za-z0-9]")[(k > 1) + (k > 2)]
                body = b"(?<!" + letter + b")" + body + b"(?!" + letter + b")"
            branches.append(b"(?P<e%d>%s)" % (k, body))
            self.reach = max([self.reach] + [sum(len(a[0]) for a in word) for word in alts])
            p = piece(alts)
            self.pieces = None if p is None or self.pieces is None else self.pieces | p
        self.rx = re.compile(b"|".join(branches)) if branches else None
        if not PRECHECK:
            self.pieces = None


SEPBYTES = frozenset(b for s in SPACES for enc, _ in ENCODINGS for b in (encode(s, enc) or b""))


def windows(subj, data, low):
    """Where a match can be: around each pre-check piece, widened by one word and any run of
    separator bytes for each word of the subject, so no match can reach past a window."""
    n, hits = len(data), []
    for p in subj.pieces:
        i = low.find(p)
        while i != -1:
            hits.append((i, i + len(p)))
            i = low.find(p, i + 1)
    out = []
    for a, b in sorted(hits):
        for _ in subj.words:
            a = max(0, a - subj.reach)
            while a > 0 and data[a - 1] in SEPBYTES:
                a -= 1
            b = min(n, b + subj.reach)
            while b < n and data[b] in SEPBYTES:
                b += 1
        b = min(n, b + 4)  # room for the word-edge check after a match
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def matches(subj, data, low):
    """Every match of one subject in raw bytes, as regex match objects. low: data.lower()."""
    if subj.rx is None:
        return []
    if subj.pieces is None:
        return list(subj.rx.finditer(data))
    return [m for a, b in windows(subj, data, low) for m in subj.rx.finditer(data, a, b)]


TEXT = [Subject(t, False) for t in terms]
NAME = [Subject(t, True) for t in terms]


def all_matches(data):
    low = data.lower()
    return [m for s in TEXT for m in matches(s, data, low)]


def name_matches(name):
    return any(s.rx is not None and s.rx.search(name) for s in NAME)


def snippet(line, pos, width=110):
    line = "".join(ch if ch.isprintable() else " " for ch in line)
    lead = len(line) - len(line.lstrip())
    line, pos = line.strip(), max(0, pos - lead)
    if len(line) <= width:
        return line
    start = max(0, min(pos - width // 3, len(line) - width))
    s = line[start:start + width]
    return ("…" if start else "") + s + ("…" if start + width < len(line) else "")


def lines_of(data, found):
    """{line number: snippet} for match objects, one entry per line, in each match's own encoding."""
    out, starts = {}, {}
    for m in sorted(found, key=lambda m: m.start()):
        enc, unit = ENCODINGS[int(m.lastgroup[1:])]
        nl, key = "\n".encode(enc), (enc, m.start() % unit)
        if key not in starts:
            starts[key] = [0] + [x.end() for x in re.finditer(re.escape(nl), data) if x.start() % unit == key[1]]
        st = starts[key]
        i = bisect.bisect_right(st, m.start())
        if i in out:
            continue
        j = bisect.bisect_right(st, max(m.start(), m.end() - 1))  # the line the match ends on
        end = st[j] - len(nl) if j < len(st) else len(data)
        seg = data[st[i - 1]:end]
        text = seg.decode(enc, errors="replace") if unit == 2 else as_text(seg)
        pre = data[st[i - 1]:m.start()]
        out[i] = snippet(text, len(pre.decode(enc, errors="replace") if unit == 2 else as_text(pre)))
    return out


MAGIC = (b"\x1f\x8b", b"PK\x03\x04", b"PK\x05\x06", b"%PDF", b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"BZh",
         b"\xfd7zXZ\x00", b"7z\xbc\xaf", b"\x28\xb5\x2f\xfd", b"RIFF", b"II*\x00", b"MM\x00*", b"Rar!")


def compressed(data):
    return data.startswith(MAGIC) or data[4:8] == b"ftyp"


# ---- Source 1: the working tree, as git lists it ---------------------------------------------------

def rel_of(full):
    return os.path.relpath(full, TOP).replace(os.sep, "/")


def own_repo(full):
    if not os.path.lexists(os.path.join(full, ".git")):
        return False
    top = git(full, "rev-parse", "--show-toplevel")
    return top is not None and os.path.realpath(os.fsdecode(top.strip())) == os.path.realpath(full)


def cache(rel):
    return (any(part in CACHE_DIRS for part in rel.split("/")) or rel.startswith(CACHE_PREFIXES)
            or rel.endswith(CACHE_NAMES))


repos = []         # (full path, how it is held)
checked = set()    # folders already checked for a repository of their own
named = []         # (kind, item): named, not searched
files = []         # (ignored?, rel, full)
names = []         # paths whose name matches
seen, skipped = set(), [0]


def ls(repo, *opts):
    return [p for p in (git(repo, "ls-files", "-z", *opts) or b"").split(b"\0") if p]


def walk(repo, how):
    repos.append((repo, how))
    for ignored, kind, opts in ((False, "a gitlink", ("--cached",)),
                                (False, "an untracked repository", ("--others", "--exclude-standard")),
                                (True, "an ignored repository", ("--others", "--ignored", "--exclude-standard"))):
        for raw in ls(repo, *opts):
            full = os.path.join(repo, os.fsdecode(raw)).rstrip("/")
            rel = rel_of(full)
            if rel in seen or not os.path.lexists(full):
                continue  # listed twice (a merge conflict), or tracked but deleted from disk
            seen.add(rel)
            if ignored and cache(rel):
                skipped[0] += 1
                continue
            if name_matches(os.fsencode(rel)):
                names.append(rel)
            above = os.path.dirname(full)
            while above != repo and above not in checked:
                checked.add(above)  # a repository made inside a folder the outer one already tracks
                if own_repo(above):
                    walk(above, "a repository inside a tracked folder")
                above = os.path.dirname(above)
            if os.path.islink(full):
                target = os.path.realpath(full)
                if not os.path.exists(target):
                    named.append(("links to nothing", rel))
                elif target != TOP and not target.startswith(TOP + os.sep):
                    named.append(("links that lead outside Permanence", "%s → %s" % (rel, target)))
                continue  # never followed; a target inside is searched where it sits
            if os.path.isdir(full):
                if own_repo(full):
                    walk(full, kind)
                else:
                    named.append(("nested folders git lists as a repository, with none on disk", rel))
                continue
            files.append((ignored, rel, full))


walk(TOP, "Permanence")

hits = {}      # rel -> {line: snippet}
raw = {}       # rel -> [exact bytes matched]  (perma-forget, planned, erases exactly these)
nul_files = []
searched = 0
for ignored, rel, full in files:
    try:
        with open(full, "rb") as f:
            data = f.read()
    except OSError:
        named.append(("files that could not be read", rel))
        continue
    searched += 1
    if compressed(data):
        named.append(("compressed or packed files (raw bytes searched, not what is inside)", rel))
    found = all_matches(data)
    if found:
        hits[rel] = lines_of(data, found)
        raw[rel] = [m.group() for m in found]
        if b"\0" in data:
            nul_files.append(rel)

# ---- Source 2: every object in each repository's store ---------------------------------------------

objects, gitfiles = 0, 0
past = []  # (repository label, sort key, line, exact bytes)


def label(repo):
    return "Permanence" if repo == TOP else rel_of(repo)


def batch(repo):
    """Every object in the store: (oid, type, data)."""
    p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch-all-objects", "--batch", "--unordered"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    f = p.stdout
    while True:
        head = f.readline()
        if not head:
            break
        oid, typ, size = head.split()
        data = f.read(int(size))
        f.read(1)
        yield oid.decode(), typ.decode(), data
    p.wait()


def entries(tree):
    i = 0
    while i < len(tree):
        sp = tree.index(b" ", i)
        z = tree.index(b"\0", sp)
        yield tree[sp + 1:z], tree[z + 1:z + 21].hex()
        i = z + 21


def show_name(b):
    return b.decode("utf-8", errors="replace")


def search_store(repo):
    global objects, gitfiles
    where = label(repo)
    blobs = {}
    for oid, typ, data in batch(repo):
        objects += 1
        if typ == "tree":
            low = data.lower()
            if any(s.pieces is None or any(p in low for p in s.pieces) for s in TEXT):
                for nm, _ in entries(data):
                    if name_matches(nm):
                        past.append((where, (2, oid), "tree %s: a folder listing holds the name %s" % (oid[:8], show_name(nm)), nm))
            continue
        found = all_matches(data)
        if not found:
            continue
        n = len({m.start() for m in found})
        rawb = [m.group() for m in found]
        if typ == "commit":
            head, _, msg = data.partition(b"\n\n")
            when = re.search(rb"^committer .* (\d+) [+-]\d{4}$", head, re.M)
            first = show_name(msg.strip().split(b"\n")[0])[:80]
            past.append((where, (0, -int(when.group(1)) if when else 0, oid),
                         "commit %s: %s — %s" % (oid[:8], first, plural(n, "match", "matches")), rawb))
        elif typ == "blob":
            blobs[oid] = (n, rawb, b"\0" in data)
        else:
            past.append((where, (3, oid), "%s %s: %s" % (typ, oid[:8], plural(n, "match", "matches")), rawb))
    if blobs:  # a second pass names each file version from the folder listings that hold it
        seen_as = {}
        for oid, typ, data in batch(repo):
            if typ == "tree":
                for nm, child in entries(data):
                    if child in blobs:
                        seen_as.setdefault(child, set()).add(show_name(nm))
        for oid, (n, rawb, nul) in blobs.items():
            as_ = ", ".join(sorted(seen_as.get(oid, ()))) or "in no folder listing"
            past.append((where, (1, oid), "blob %s (%s): %s%s" % (oid[:8], as_, plural(n, "match", "matches"),
                                                                     ", has NUL bytes" if nul else ""), rawb))
    gd = git(repo, "rev-parse", "--absolute-git-dir")
    if gd is None:
        return
    gd = os.fsdecode(gd.strip())
    extra = [os.path.join(gd, x) for x in ("COMMIT_EDITMSG", "MERGE_MSG")]
    for d, _, fs in os.walk(os.path.join(gd, "logs")):
        extra += [os.path.join(d, x) for x in sorted(fs)]
    for x in extra:
        try:
            with open(x, "rb") as f:
                data = f.read()
        except OSError:
            continue
        gitfiles += 1
        rel = ".git/" + os.path.relpath(x, gd).replace(os.sep, "/")
        found = all_matches(data)
        if found or name_matches(os.fsencode(rel)):
            past.append((where, (4, rel), "%s: %s" % (rel, plural(len(lines_of(data, found)), "match", "matches")
                                                       if found else "its name matches"),
                         [m.group() for m in found]))


if history:
    for repo, _ in repos:
        search_store(repo)

# ---- Output ----------------------------------------------------------------------------------------

FILES_SHOWN, LINES_SHOWN = 15, 2


def listing(items, indent, what="them all"):
    for item in (items if show_all else items[:FILES_SHOWN]):
        print(indent + item)
    if not show_all and len(items) > FILES_SHOWN:
        print("%s… and %d more (--all lists %s)" % (indent, len(items) - FILES_SHOWN, what))


def show(rels, indent):
    """Each file with its count and its first lines; with --all, every line of every file."""
    order = sorted(rels, key=lambda f: (-len(hits[f]), f))
    for k, rel in enumerate(order):
        if not show_all and k == FILES_SHOWN:
            rest = len(order) - k
            print("%s… and %d more file%s (--all lists every match)" % (indent, rest, "" if rest == 1 else "s"))
            break
        rows = sorted(hits[rel].items())
        print("%s%s: %s" % (indent, rel, plural(len(rows), "match", "matches")))
        for i, text in (rows if show_all else rows[:LINES_SHOWN]):
            print("%s  %d  %s" % (indent, i, text))
        if not show_all and len(rows) > LINES_SHOWN:
            print("%s  …" % indent)


def count(rels):
    return sum(len(hits[r]) for r in rels)


print("perma-find: %s%s" % (", ".join('"%s"' % t for t in terms), "" if not partial else " (inside words too)"))

ign = {rel for ignored, rel, _ in files if ignored}
current = [r for r in hits if r not in ign]
local = [r for r in hits if r in ign]
if current:
    groups = {}
    for r in current:
        groups.setdefault(stream_of(r), []).append(r)
    print("\nIn Permanence's files: %s in %s, %s" % (
        plural(count(current), "match", "matches"), plural(len(current), "file"), plural(len(groups), "place")))
    for g in sorted(groups, key=lambda k: (k == "not in a stream", k)):
        print("  %s — %s in %s" % (g, plural(count(groups[g]), "match", "matches"), plural(len(groups[g]), "file")))
        show(groups[g], "    ")
else:
    print("\nIn Permanence's files: no matches.")

if local:
    print("\nIn local files git ignores (never in history, but on this disk): %s in %s" % (
        plural(count(local), "match", "matches"), plural(len(local), "file")))
    show(local, "    ")
else:
    print("\nIn local files git ignores: no matches.")

if names:
    print("\nFile names that match: %d" % len(names))
    listing(sorted(names), "    ")

if history:
    print("\nIn git history: %s" % (plural(len(past), "item") if past else "no matches."))
    for where in [label(r) for r, _ in repos]:
        mine = sorted((p for p in past if p[0] == where), key=lambda p: p[1])
        if mine:
            print("  %s — %s" % (where, plural(len(mine), "item")))
            listing([p[2] for p in mine], "    ")

if named:
    print("\nNamed, not searched: %d" % len(named))
    for kind in sorted({k for k, _ in named}):
        items = sorted(item for k, item in named if k == kind)
        print("  %s: %d" % (kind[0].upper() + kind[1:], len(items)))
        listing(items, "    ")

nested = [(rel_of(r), how) for r, how in repos[1:]]
hist_nul = [p for p in past if "has NUL bytes" in p[2]]
hist_names = [p for p in past if p[1][0] == 2]
if nul_files or names or nested or hist_nul or hist_names:
    print("\nFor the erasure tool (perma-forget, planned):")
    if nul_files or hist_nul:
        print("  Matched files with NUL bytes (whole-file removal): %d" % (len(nul_files) + len(hist_nul)))
        listing(sorted(nul_files) + ["%s: %s" % (p[0], p[2]) for p in hist_nul], "    ")
    if names or hist_names:
        print("  Names that match (a path rename): %d" % (len(names) + len(hist_names)))
        listing(sorted(names) + ["%s: %s" % (p[0], p[2]) for p in hist_names], "    ")
    if nested:
        print("  Nested repositories (each has its own history): %d" % len(nested))
        listing(["%s (%s)" % n for n in sorted(nested)], "    ")

total = count(current) + count(local)
print("\nTotal: %s in files%s." % (plural(total, "match", "matches"),
                                   (", %s in git history" % plural(len(past), "item")) if history
                                   else " (add --history to search git history too)"))
print("Searched: %s in %s%s; %s named, not searched; %s skipped." % (
    plural(searched, "file"), plural(len(repos), "repository", "repositories"),
    (", %s and %s in .git" % (plural(objects, "object"), plural(gitfiles, "file"))) if history
    else " (not git history)",
    plural(len(named), "item"), plural(skipped[0], "machinery cache file")))
PY
