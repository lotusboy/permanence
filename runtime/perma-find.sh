#!/usr/bin/env bash
# perma-find.sh — where in Permanence does a person (or any sensitive string) appear? (v1.17.0)
# ---------------------------------------------------------------------------------
# Why: data protection asks two things this answers. Minimisation: what do we hold about someone, and
# where? Erasure: you cannot remove what you cannot find (perma-forget, planned, will use this).
#
# Usage:
#   perma-find.sh [--history] [--partial] [--all] <subject> [alias ...]
#       Every alias is searched (a person may be a name, initials and an email).
#       --history also searches git history: every object in each git store, and every other file in
#       each git folder.
#       --partial matches inside words too. --all lists every item of every list.
#   perma-find.sh --people
#       The people named in every PEOPLE.md ("## Name — role" headings): who is in Permanence.
#       A PEOPLE.md that is a link is read at its target if that is a file inside Permanence; a link
#       leading outside or to nothing is named, not read.
#
# The rule of completeness: every file on disk under Permanence (.git folders included, links not
# followed) is either searched or named. Nothing is silently unaccounted.
#   - Every file goes through one step, wherever it was found. In order: a link is never followed (see
#     below); a FIFO, socket or device is named and never opened; a file that cannot be read is named;
#     a binary file is searched as raw bytes and named; any other file is searched. Only git's object
#     files (regular loose objects, and packs with their .idx), read through git cat-file, skip that
#     step. A loose-object file git cannot read is then searched as raw bytes through the step too.
#     A store with anything but regular files among its objects is not given to git cat-file (git
#     would block on a FIFO there); the store is named.
#   - The disk is counted a second way, by `find` (a different program; links not followed). The
#     "On disk (counted by find)" line shows where each file went. A WARNING line lists any file find
#     sees that got no place, and any file that got a place but find does not see.
#   - A folder that cannot be read, or can be listed but not entered, is named, with a WARNING: find
#     does not count the files inside it.
#
# Where it looks.
#   1. The working tree is what `git ls-files --cached --others` lists: tracked, new and ignored files.
#      This is done in Permanence and in each nested repository (a gitlink, an untracked repository, a
#      worktree, or one inside a tracked folder), each run as its own working tree. Machinery caches among the ignored
#      files are skipped and counted: __pycache__/, .pytest_cache/, runtime/search/.venv/,
#      runtime/search/.index/, *.pyc, *.lock and .DS_Store. Every listed path's name is searched too.
#   2. Every git folder on disk: each .git folder, each bare repository (such as x.git/) and each store
#      under .git/modules/ (a submodule, even one deinitialised). With --history:
#      - every object in its store, from `git cat-file --batch-all-objects`. That is every file version,
#        every name in every folder listing (old names too), every commit (message, author and
#        committer lines), stash, reflog-only and dangling objects;
#      - every other file in the git folder, through the one step, its name too: config, packed-refs,
#        refs/, logs/, COMMIT_EDITMSG, MERGE_MSG, SQUASH_MSG, description, hooks/, info/, index,
#        worktrees/ and the rest. In these files "_", "." and "-" also join words, as in a file name.
#      Without --history, the files in git folders are named as one counted line, and none is opened.
#      An object that a folder listing refers to but that is missing from the store is not reported:
#      git lists only the objects that exist.
#   3. The backstop: a file on disk that neither of the above accounts for is searched as raw bytes and
#      named ("files git does not list").
#
# One matcher, on raw bytes. Each subject becomes one byte pattern that covers:
#   - four encodings: UTF-8, Windows-1252 (Latin-1), UTF-16 LE and UTF-16 BE;
#   - JSON's \uXXXX form of each non-ASCII letter (lower- or upper-case hex), as json.dump writes it;
#   - every Unicode spelling of each letter: composed, decomposed or partly composed (NFC, NFD);
#   - both cases, letter by letter, as Python's case-insensitive matching pairs them (non-ASCII letters
#     too). It is not full case folding: "ß" does not match "SS";
#   - words joined by any run of whitespace, a line break or a non-breaking space;
#   - a straight apostrophe or a curly one.
#   Whole words: a match may not touch an ASCII letter or digit. Everything else is a word edge,
#   "_" and non-ASCII letters included. So "Al" matches in "Al_x" and in "caféAl", but not in "also"
#   or "Al2". In a file name, "_", "." and "-" also join words.
#   The number shown for each file or object is the number of matches.
#   A pre-check makes this fast: it looks for a short piece of the subject in each encoding, and runs the
#   full pattern only around the places it is found. Every match contains that piece, so the pre-check
#   cannot lose a match. PERMA_FIND_NO_PRECHECK=1 turns it off (the tests compare both).
#
# Named, not searched:
#   - a link: it is never followed. Its target text is matched like a file name. A link to something
#     outside Permanence is named; a link to nothing is named with its target; a link to something
#     inside is searched where it sits;
#   - a binary file (NUL bytes and no UTF-16 byte-order mark; gzip, zip, .docx, PDF, images, git packs,
#     bundles, zlib and the like): its raw bytes are searched, and it is named, because what is
#     compressed inside it is not seen;
#   - a FIFO, socket or device (never opened); a file that cannot be read; a folder that cannot be
#     read; a gitlink with nothing checked out; a git store git cannot fully read (a corrupt object);
#     a repository whose store is outside Permanence;
#   - machinery caches, as a count;
#   - everything outside ~/permanence.
# Flagged for the erasure tool: matched files with NUL bytes (they need whole-file removal), matches in
# file names (they need a path rename), and every nested repository, worktree and git store.
#
# The rule for changing this script: a change may add matches, never lose one. The guard tests
# (test_guard_*) and the completeness tests hold every case and every shape it has learned.
#
# What it cannot find: a person it was not told about; a description that identifies someone without
# naming them; anything outside ~/permanence; text inside compressed files; a name split by anything but
# whitespace (a hyphen at a line break, a markdown quote marker); a name in another encoding (UTF-32,
# Shift-JIS, ...) or escaped another way (HTML entities such as &eacute;, %-encoding such as %C3%A9).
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
import stat
import subprocess
import sys
import tempfile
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


def read_bytes(full):
    """The one place that opens a file to read what is in it. It never follows a link and never waits
    on a FIFO. Returns the bytes, or None if it is not a regular file or cannot be read."""
    try:
        fd = os.open(full, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        chunks = []
        while True:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
    except OSError:
        return None
    finally:
        os.close(fd)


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
    found, unread = [], []
    for name, folder in STREAMS:
        path = os.path.join(TOP, folder, "PEOPLE.md")
        if os.path.islink(path):  # as in the search: read at its target only if that is inside Permanence
            target = os.path.realpath(path)
            if not os.path.isfile(target):
                unread.append("%s/PEOPLE.md → %s (a link to nothing)" % (folder, os.readlink(path)))
                continue
            if not target.startswith(TOP + os.sep):
                unread.append("%s/PEOPLE.md → %s (leads outside Permanence)" % (folder, target))
                continue
            path = target
        data = read_bytes(path)
        if data is None:
            if os.path.lexists(path):
                unread.append("%s/PEOPLE.md (could not be read)" % folder)
            continue
        text = nfc(as_text(data))
        for i, ln in enumerate(text.splitlines(), 1):
            m = re.match(r"^##\s+(.+?)\s*$", ln)
            if not m or m.group(1).startswith("<"):
                continue
            who, _, role = m.group(1).partition(" — ")
            found.append((name, i, who.strip(), role.strip()))
    if not found:
        print("No people are named in any PEOPLE.md%s." % (" that could be read" if unread else ""))
    else:
        print("People named in PEOPLE.md files: %d" % len(found))
    for name, i, who, role in found:
        print("  %s · PEOPLE.md:%d · %s%s" % (name, i, who, (" — " + role) if role else ""))
    if unread:
        print("\nPEOPLE.md files named, not read: %d" % len(unread))
        for u in unread:
            print("  " + u)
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


def escaped(s, h):
    """s with each non-ASCII character in JSON's \\uXXXX form (h: lower- or upper-case hex)."""
    out = ""
    for ch in s:
        if ch.isascii():
            out += ch
        else:
            u = ch.encode("utf-16-be")
            out += "".join("\\u" + h % int.from_bytes(u[i:i + 2], "big") for i in range(0, len(u), 2))
    return out.encode()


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
                    forms = {b for b in (encode(s, enc) for s in spellings(c)) if b}
                    if enc == "utf-8":  # JSON's \uXXXX form of a non-ASCII letter (json.dump writes it)
                        forms |= {escaped(s, h) for s in spellings(c) if not s.isascii() for h in ("%04x", "%04X")}
                    forms = sorted(forms, key=lambda b: (-len(b), b))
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
        self.sepbytes = frozenset(b for x in seps for enc, _ in ENCODINGS for b in (encode(x, enc) or b""))
        if not PRECHECK:
            self.pieces = None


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
            while a > 0 and data[a - 1] in subj.sepbytes:
                a -= 1
            b = min(n, b + subj.reach)
            while b < n and data[b] in subj.sepbytes:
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


def all_matches(data, names=False):
    """Every match in raw bytes; names=True also matches words joined by "_", "." or "-" (in .git)."""
    low = data.lower()
    return [m for s in TEXT + (NAME if names else []) for m in matches(s, data, low)]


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
         b"\xfd7zXZ\x00", b"7z\xbc\xaf", b"\x28\xb5\x2f\xfd", b"RIFF", b"II*\x00", b"MM\x00*", b"Rar!",
         b"\x04\x22\x4d\x18", b"PACK", b"# v2 git bundle", b"# v3 git bundle",
         b"\x78\x01", b"\x78\x5e", b"\x78\x9c", b"\x78\xda")  # lz4, git's pack, bundle and zlib (loose objects)
BINARY = "binary files (raw bytes searched; compressed content not seen)"


def binary(data):
    """Raw bytes that cannot show their text: a compressed format, git's own storage, or NUL bytes in a
    file that is not UTF-16 text (UTF-16 text starts with a byte-order mark)."""
    return (data.startswith(MAGIC) or data[4:8] == b"ftyp"
            or (b"\0" in data and data[:2] not in (b"\xff\xfe", b"\xfe\xff")))


# ---- Source 1: the working tree, as git lists it ---------------------------------------------------

def rel_of(full):
    return os.path.relpath(full, TOP).replace(os.sep, "/")


def key(rel):
    return nfc(rel)  # git may list a name composed while the disk holds it decomposed


def own_repo(full):
    if not os.path.lexists(os.path.join(full, ".git")):
        return False
    top = git(full, "rev-parse", "--show-toplevel")
    return top is not None and os.path.realpath(os.fsdecode(top.strip())) == os.path.realpath(full)


def cache(rel):
    return (any(part in CACHE_DIRS for part in rel.split("/")) or rel.startswith(CACHE_PREFIXES)
            or rel.endswith(CACHE_NAMES))


repos = []         # (work-tree folder, how it is held)
checked = set()    # folders already checked for a repository of their own
named = []         # (kind, item): named, not searched
files = []         # (ignored?, rel, full)
names = []         # paths (and link targets) whose name matches
bucket = {}        # key(rel) -> where each file on disk is accounted for
seen = set()


def ls(repo, *opts):
    return [p for p in (git(repo, "ls-files", "-z", *opts) or b"").split(b"\0") if p]


def a_link(rel, full):
    """A link is never followed. Its target text is matched like a name. A target outside Permanence
    or a missing one is named; a target inside is searched where it sits."""
    text = os.readlink(full)
    if name_matches(os.fsencode(text)):
        names.append("%s → %s" % (rel, text))
    target = os.path.realpath(full)
    if not os.path.exists(target):
        named.append(("links to nothing", "%s → %s" % (rel, text)))
        return "named"
    if target != TOP and not target.startswith(TOP + os.sep):
        named.append(("links that lead outside Permanence", "%s → %s" % (rel, target)))
        return "named"
    return "link"


def walk(repo, how):
    repos.append((repo, how))
    for ignored, kind, opts in ((False, "a gitlink", ("--cached",)),
                                (False, "an untracked repository", ("--others", "--exclude-standard")),
                                (True, "an ignored repository", ("--others", "--ignored", "--exclude-standard"))):
        for raw_rel in ls(repo, *opts):
            full = os.path.join(repo, os.fsdecode(raw_rel)).rstrip("/")
            rel = rel_of(full)
            if rel in seen or not os.path.lexists(full):
                continue  # listed twice (a merge conflict), or tracked but deleted from disk
            seen.add(rel)
            if ignored and cache(rel):
                bucket[key(rel)] = "cache"
                continue
            if name_matches(os.fsencode(rel)):
                names.append(rel)
            above = os.path.dirname(full)
            while above != repo and above not in checked:
                checked.add(above)  # a repository made inside a folder the outer one already tracks
                if own_repo(above):
                    walk(above, "a repository inside a tracked folder")
                above = os.path.dirname(above)
            if os.path.isdir(full) and not os.path.islink(full):
                if own_repo(full):
                    walk(full, kind)
                else:
                    named.append(("gitlinks with nothing checked out (a store in .git/modules is a git store)", rel))
            else:
                files.append((ignored, rel, full))


walk(TOP, "Permanence")

hits = {}      # rel -> ({line: snippet}, number of matches)
raw = {}       # rel -> [exact bytes matched]  (perma-forget, planned, erases exactly these)
nul_files = []


def account(rel, full, ignored=False, why=None, store=None, inside=None):
    """The one step every file goes through, wherever it was found (working tree, ignored, git folder,
    backstop). Only git's object files, read through git cat-file, skip it. Returns the file's bucket.
    In order: a link (never followed); not a regular file (never opened); cannot be read; binary
    (raw bytes searched and named); otherwise searched. store: the git folder it sits in, if any."""
    if os.path.islink(full):
        return a_link(rel, full)
    try:
        regular = stat.S_ISREG(os.lstat(full).st_mode)
    except OSError:
        regular = True  # read_bytes below names it as unreadable
    if not regular:
        named.append(("not regular files (FIFOs, sockets, devices), never opened", rel))
        return "named"
    data = read_bytes(full)
    if data is None:
        named.append(("files that could not be read", rel))
        return "named"
    if binary(data):
        named.append((BINARY, rel))
    if why:
        named.append((why, rel))
    if store is not None:  # a file in a git folder: listed with that store's history
        found = all_matches(data, names=True)
        if found or name_matches(os.fsencode(inside)):
            n = len({m.span() for m in found})
            show = "%s/%s" % (os.path.basename(store), inside)
            past.append((stores[store][0], (4, show), "%s: %s" % (show, plural(n, "match", "matches") if found
                                                                 else "its name matches"),
                         [m.group() for m in found]))
        return "gitfile"
    found = all_matches(data)
    if found:
        hits[rel] = (lines_of(data, found), len({m.span() for m in found}))
        raw[rel] = [m.group() for m in found]
        if b"\0" in data:
            nul_files.append(rel)
        if ignored:
            ign.add(rel)
    return "searched"


ign = set()
for ignored, rel, full in files:
    bucket[key(rel)] = account(rel, full, ignored)

# ---- The accounting pass: every file on disk under Permanence, .git folders included ---------------


def git_at(gd, *a):
    p = subprocess.run(["git", "--git-dir=" + gd, *a], capture_output=True)
    return p.stdout if p.returncode == 0 else None


unreadable_dirs = set()  # folders os.walk or find could not list: named, and the count says so


def walk_error(e):
    unreadable_dirs.add(rel_of(e.filename))


disk, gitdirs = {}, []  # key(rel) -> (rel, full); every git folder (".git", bare, .git/modules/...)
for d, dirs, fs in os.walk(TOP, onerror=walk_error):
    if not os.access(d, os.X_OK):  # listed but cannot be entered: its files cannot be read
        unreadable_dirs.add(rel_of(d))
    if (os.path.isfile(os.path.join(d, "HEAD")) and os.path.isdir(os.path.join(d, "objects"))
            and git_at(d, "rev-parse", "--git-dir") is not None):
        gitdirs.append(d)
    for n in sorted(fs) + sorted(x for x in dirs if os.path.islink(os.path.join(d, x))):
        full = os.path.join(d, n)
        disk[key(rel_of(full))] = (rel_of(full), full)

# The independent count: `find` (a different program, links not followed) lists every file on disk.
# The last lines compare its list with the files that got a bucket, both ways.
try:
    fp = subprocess.run(["find", TOP, "!", "-type", "d", "-print0"], capture_output=True)
    by_find = {key(rel_of(os.fsdecode(x))) for x in fp.stdout.split(b"\0") if x}
    for ln in fp.stderr.decode("utf-8", errors="replace").splitlines():
        m = re.match(r"^find: [‘'`]?(.+?)[’']?: ", ln)
        if m:
            unreadable_dirs.add(rel_of(m.group(1)))
except OSError:
    by_find = None
for d in sorted(unreadable_dirs):
    named.append(("folders that could not be read or entered (find does not count the files inside)", d))

stores = {}     # git folder -> (label, how)
worktrees = []  # a worktree inside Permanence: its store is the main repository's
gitdirs.sort(key=lambda gd: (gd != os.path.join(TOP, ".git"), gd))
for repo, how in repos:
    label = "Permanence" if repo == TOP else rel_of(repo)
    gd, common = (git(repo, "rev-parse", "--path-format=absolute", x) for x in ("--git-dir", "--git-common-dir"))
    gd, common = (os.path.realpath(os.fsdecode(x.strip())) if x else None for x in (gd, common))
    if gd in gitdirs:
        stores[gd] = (label, how)
    elif common in gitdirs:
        worktrees.append("%s (a worktree; its store is %s)" % (label, rel_of(common)))
    elif gd:
        named.append(("repositories whose git store is outside Permanence", label))
for gd in gitdirs:
    if gd not in stores:
        inner = any(gd.startswith(o + os.sep) for o in gitdirs)
        stores[gd] = (rel_of(gd), "a submodule store in .git/modules" if inner else "a bare repository")


def store_of(full):
    """The innermost git folder holding this path, or None."""
    best = None
    for gd in gitdirs:
        if full.startswith(gd + os.sep) and (best is None or len(gd) > len(best)):
            best = gd
    return best


past = []      # (store label, sort key, line, exact bytes): what git history holds
gitfiles = {}  # git folder -> [(key, rel, path inside it, full)]: its files other than git's object files
store_files = 0
def regular(full):
    try:
        return stat.S_ISREG(os.lstat(full).st_mode)
    except OSError:
        return False


# git cat-file opens every file among a store's objects itself, and would block on a FIFO there. So a
# store with anything but regular files among its objects is not given to git: it is named instead.
unsafe = {gd for gd in gitdirs for k, (rel, full) in disk.items()
          if full.startswith(os.path.join(gd, "objects") + os.sep) and store_of(full) == gd and not regular(full)}
for gd in sorted(unsafe):
    named.append(("git stores not read: something other than a regular file sits among the objects",
                  stores[gd][0]))
for k, (rel, full) in sorted(disk.items()):
    if k in bucket:
        continue
    gd = store_of(full)
    if gd:
        inside = os.path.relpath(full, gd).replace(os.sep, "/")
        loose = re.fullmatch(r"objects/[0-9a-f]{2}/[0-9a-f]{38,62}", inside)
        packed = re.fullmatch(r"objects/pack/pack-[0-9a-f]+\.pack", inside) and os.path.isfile(full[:-5] + ".idx")
        if (loose or packed) and regular(full):  # git cat-file reads these; a FIFO or link goes to the one step
            bucket[k] = "store" if history and gd not in unsafe else "named"
            store_files += 1
        else:  # every other file goes through the one step, with --history
            bucket[k] = "named"
            gitfiles.setdefault(gd, []).append((k, rel, inside, full))
    elif cache(rel):
        bucket[k] = "cache"
    else:  # the backstop: on disk, but no source above accounts for it
        if name_matches(os.fsencode(rel)):
            names.append(rel)
        bucket[k] = account(rel, full, why="files git does not list (raw bytes searched)")
if not history and gitdirs:
    named.append(("git stores and .git folders, not searched (add --history)",
                  "%s in %s" % (plural(store_files + sum(map(len, gitfiles.values())), "file"),
                                plural(len(gitdirs), "git folder"))))

# ---- Source 2: every object in each git store, and every other file in each git folder -------------

objects = 0


def batch(gd, problems):
    """Every object in the store: (oid, type, data). What cannot be read goes in problems."""
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(["git", "--git-dir=" + gd, "cat-file", "--batch-all-objects", "--batch", "--unordered"],
                             stdout=subprocess.PIPE, stderr=err)
        f = p.stdout
        while True:
            head = f.readline()
            if not head:
                break
            parts = head.split()
            if len(parts) != 3 or not parts[2].isdigit():
                problems.append(head.decode("utf-8", errors="replace").strip())
                continue  # "<oid> missing": git could not read that object
            data = f.read(int(parts[2]))
            f.read(1)
            yield parts[0].decode(), parts[1].decode(), data
        if p.wait() != 0:
            problems.append("git cat-file stopped with exit code %d" % p.returncode)
        err.seek(0)
        problems.extend(ln.decode("utf-8", errors="replace").strip() for ln in err.read().splitlines()[:3])


def entries(tree):
    i = 0
    while i < len(tree):
        sp = tree.index(b" ", i)
        z = tree.index(b"\0", sp)
        yield tree[sp + 1:z], tree[z + 1:z + 21].hex()
        i = z + 21


def show_name(b):
    return b.decode("utf-8", errors="replace")


def search_store(gd):
    global objects
    where, problems = stores[gd][0], []
    blobs = {}
    for oid, typ, data in ([] if gd in unsafe else batch(gd, problems)):
        objects += 1
        if typ == "tree":
            low = data.lower()
            if any(s.pieces is None or any(p in low for p in s.pieces) for s in TEXT):
                try:
                    for nm, _ in entries(data):
                        if name_matches(nm):
                            past.append((where, (2, oid), "tree %s: a folder listing holds the name %s" % (
                                oid[:8], show_name(nm)), nm))
                except ValueError:
                    problems.append("tree %s cannot be parsed" % oid)
            continue
        found = all_matches(data)
        if not found:
            continue
        n = len({m.span() for m in found})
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
        for oid, typ, data in batch(gd, []):
            if typ == "tree":
                try:
                    for nm, child in entries(data):
                        if child in blobs:
                            seen_as.setdefault(child, set()).add(show_name(nm))
                except ValueError:
                    pass  # already named by the first pass
        for oid, (n, rawb, nul) in blobs.items():
            as_ = ", ".join(sorted(seen_as.get(oid, ()))) or "in no folder listing"
            past.append((where, (1, oid), "blob %s (%s): %s%s" % (oid[:8], as_, plural(n, "match", "matches"),
                                                                     ", has NUL bytes" if nul else ""), rawb))
    if problems:
        named.append(("git stores only partly read", "%s: %s" % (where, "; ".join(problems[:3]))))
    for pr in problems:  # a loose-object file git cannot read: its raw bytes go through the one step
        m = re.match(r"^([0-9a-f]{40,64}) missing$", pr)
        full = m and os.path.join(gd, "objects", m.group(1)[:2], m.group(1)[2:])
        if full and key(rel_of(full)) in disk:
            inside = os.path.relpath(full, gd).replace(os.sep, "/")
            bucket[key(rel_of(full))] = account(rel_of(full), full, store=gd, inside=inside)
    for k, rel, inside, full in sorted(gitfiles.get(gd, [])):
        bucket[k] = account(rel, full, store=gd, inside=inside)

if history:
    for gd in gitdirs:
        search_store(gd)

# ---- Output ----------------------------------------------------------------------------------------

FILES_SHOWN, LINES_SHOWN = 15, 2


def listing(items, indent, what="them all"):
    for item in (items if show_all else items[:FILES_SHOWN]):
        print(indent + item)
    if not show_all and len(items) > FILES_SHOWN:
        print("%s… and %d more (--all lists %s)" % (indent, len(items) - FILES_SHOWN, what))


def show(rels, indent):
    """Each file with its count and its first lines; with --all, every line of every file."""
    order = sorted(rels, key=lambda f: (-hits[f][1], f))
    for k, rel in enumerate(order):
        if not show_all and k == FILES_SHOWN:
            rest = len(order) - k
            print("%s… and %d more file%s (--all lists every match)" % (indent, rest, "" if rest == 1 else "s"))
            break
        rows = sorted(hits[rel][0].items())
        print("%s%s: %s" % (indent, rel, plural(hits[rel][1], "match", "matches")))
        for i, text in (rows if show_all else rows[:LINES_SHOWN]):
            print("%s  %d  %s" % (indent, i, text))
        if not show_all and len(rows) > LINES_SHOWN:
            print("%s  …" % indent)


def count(rels):
    return sum(hits[r][1] for r in rels)


print("perma-find: %s%s" % (", ".join('"%s"' % t for t in terms), "" if not partial else " (inside words too)"))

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
    for gd in gitdirs:
        where = stores[gd][0]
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

nested = sorted(["%s (%s)" % stores[gd] for gd in gitdirs if stores[gd][0] != "Permanence"] + worktrees)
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
        listing(nested, "    ")

total = count(current) + count(local)
tally = {b: sum(1 for k in disk if bucket.get(k) == b) for b in ("searched", "store", "gitfile", "cache", "link", "named")}
print("\nTotal: %s in files%s." % (plural(total, "match", "matches"),
                                   (", %s in git history" % plural(len(past), "item")) if history
                                   else " (add --history to search git history too)"))
print("Searched: %s in %s%s; %s named, not searched; %s skipped." % (
    plural(tally["searched"], "file"), plural(len(repos), "working tree"),
    (", %s in %s and %s in git folders" % (plural(objects, "object"), plural(len(gitdirs), "git store"),
                                           plural(tally["gitfile"], "other file"))) if history
    else " (not git history)",
    plural(len(named), "item"), plural(tally["cache"], "machinery cache file")))
# The check: find's list of files on disk against the files that got a bucket, both ways.
accounted = {k for k in disk if bucket.get(k) in tally}
if by_find is None:
    print("WARNING: `find` could not run, so the files on disk were not counted a second way.")
else:
    print("On disk (counted by find): %s = %d searched + %d in git stores + %d other git files + %d caches"
          " + %d links not followed + %d named." % ((plural(len(by_find), "file"),) + tuple(tally.values())))
    for keys, why in ((by_find - accounted, "on disk, but accounted for nowhere"),
                      (accounted - by_find, "accounted for, but find does not see them on disk")):
        if keys:
            print("WARNING: %s %s: %s" % (plural(len(keys), "file"), why, ", ".join(sorted(keys))))
if unreadable_dirs:
    print("WARNING: %s could not be read; the files inside are neither searched nor counted: %s" % (
        plural(len(unreadable_dirs), "folder"), ", ".join(sorted(unreadable_dirs))))
PY
