#!/usr/bin/env bash
# perma-find.sh — where in Permanence does a person (or any sensitive string) appear? (v1.17.2)
# ---------------------------------------------------------------------------------
# Why: data protection asks two things this answers. Minimisation: what do we hold about someone, and
# where? Erasure: you cannot remove what you cannot find (perma-forget, planned, will use this).
#
# Usage:
#   perma-find.sh [--history] [--partial] [--all] [<subject> [alias ...] | -]
#       Every alias is searched (a person may be a name, initials and an email).
#       With no subject on the command line, in a terminal, it asks for the terms at a prompt, one per
#       line, and a blank line starts the search. With "-", it reads them one per line from standard
#       input, to its end (printf '%s\n' "Alice Smith" "AS" | perma-find.sh -), and adds them to any
#       terms on the command line. A term read that is not valid UTF-8 stops it (exit 2). Otherwise, with no
#       subject, it prints the usage line and exits 2: it never waits on standard input unasked. In a
#       terminal, run it with no terms, so they stay out of shell history: a term typed on the command
#       line is saved there.
#       --history also searches git history: every object in each git store, and every other file in
#       each git folder.
#       --partial matches inside words too. --all lists every item of every list.
#   perma-find.sh --people
#       The people named in every PEOPLE.md ("## Name — role" headings): who is in Permanence.
#       A PEOPLE.md that is a link is read at its target if that is a file inside Permanence; a link
#       leading outside or to nothing is named, not read.
#
# The rule of completeness. Every entry on disk under Permanence is accounted for: every file, folder,
# link and special file, .git folders included. Links are never followed.
#   1. Its path name is matched. For a link, its target text is matched too. This holds for every
#      entry, with or without --history.
#   2. If it is not a folder, its content is searched as raw bytes, or it is named with a reason. A
#      group may be named on one counted line only if that line says the members' contents were not
#      searched and why; each member's name is still matched under 1. Without --history, the files in
#      git folders are not opened: they are named on one counted line, and each one's name is matched.
#   3. No entry is left out because of its name, suffix or kind. An entry is identified by the exact
#      bytes of its path. Two entries are never merged into one.
#   4. A link that leads outside Permanence is named, not searched.
#   5. A change may add matches, never lose one.
# How it keeps the rule:
#   - One list of every entry, from os.walk, folders included. Each entry's name is matched in one
#     place (match_name), before any other test. Unicode normalisation is used only to join git's list
#     to the disk.
#   - Every file goes through one step, wherever it was found. In order: a link is never followed (see
#     below); a FIFO, socket or device is named and never opened; a file that cannot be read is named;
#     a binary file is searched as raw bytes and named; any other file is searched. Only git's object
#     files (regular loose objects, and packs with their .idx), read through git cat-file, skip that
#     step. A loose-object file git cannot read is then searched as raw bytes through the step too.
#     A store with anything but regular files among its objects is not given to git cat-file (git
#     would block on a FIFO there); the store is named.
#   - The check. `find` (a different program; links not followed) lists the disk twice: every entry,
#     and every entry that is not a folder. The first list is compared with the paths whose name was
#     matched; the second with the paths whose bytes were searched or that were named. Both ways, on
#     exact paths. The records are made where the action happens, never from a label. A WARNING line
#     lists every difference; WARNING is used for nothing else.
#   - A folder that cannot be read, or can be listed but not entered, is named, and its name is
#     matched. A "Not readable:" line lists it: the entries inside are neither searched nor named.
#
# Where it looks.
#   1. The working tree is what `git ls-files --cached --others` lists: tracked, new and ignored files.
#      This is done in Permanence and in each nested repository (a gitlink, an untracked repository, a
#      worktree, or one inside a tracked folder), each run as its own working tree. Ignored files are
#      searched like any other: there is no exception by name, suffix or kind (.DS_Store, *.lock,
#      __pycache__/ and *.pyc included).
#   2. Every git folder on disk: each .git folder, each bare repository (such as x.git/) and each store
#      under .git/modules/ (a submodule, even one deinitialised). With --history:
#      - every object in its store, from `git cat-file --batch-all-objects`. That is every file version,
#        every name in every folder listing (old names too), every commit (message, author and
#        committer lines), stash, reflog-only and dangling objects;
#      - every other file in the git folder, through the one step, its name too: config, packed-refs,
#        refs/, logs/, COMMIT_EDITMSG, MERGE_MSG, SQUASH_MSG, description, hooks/, info/, index,
#        worktrees/ and the rest.
#      Without --history, the files in git folders are named as one counted line, and none is opened;
#      each one's name is still matched (branch, tag, stash and worktree names among them).
#      With --history, git's object files are named on one counted line per store: git cat-file reads
#      every object in them, but not the files' own bytes. A pack git cannot fully read is also
#      searched as raw bytes.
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
#   - words joined by any run of joiners: whitespace (a line break and a non-breaking space too), any
#     punctuation character ("-", "_", "/", ".", "—", "·" and every other in Unicode category P),
#     and any other ASCII character that is not a letter or digit ("+", "|", "~"). One rule, in file
#     contents and file names alike, so a name in a link or a path ("[notes](alice-smith.md)") is found;
#   - words joined by whitespace in JSON's escaped form: a backslash, then n, r, t, f, or the \uXXXX
#     form of a whitespace character in either case of hex (the non-breaking space is u00a0 or u00A0
#     after the backslash). JSON inside a JSON string puts more backslashes first; any number match;
#   - words joined by a line break and the line-number prefix of Claude Code's file-read output (spaces,
#     the line number, then a TAB, or "→" in older versions). The line break, the TAB and the arrow may
#     each be raw or JSON-escaped. So a name that wraps in a note is found where a file-read output of
#     that note was saved;
#   - a straight apostrophe or a curly one.
#   Whole words: a match may not touch an ASCII letter or digit. Everything else is a word edge,
#   "_" and non-ASCII letters included. So "Al" matches in "Al_x" and in "caféAl", but not in "also"
#   or "Al2". A JSON escape (a backslash, then b, f, n, r or t, or u and four hex digits) is a word
#   edge too, though it ends in a letter or digit: it stands for one character that is not an ASCII
#   letter. So a name at the start of a line in a JSON string matches. This can over-match: a Latin subject next to an accented letter matches too
#   ("Jo" matches in "Joëlle"). It never hides a match.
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
#   - everything outside ~/permanence.
# The heading counts the items that were not searched. A binary file, and a file git does not list, is
# searched and also named: the heading counts those apart ("searched and also named").
# Flagged for the erasure tool: matched files with NUL bytes (they need whole-file removal), matches in
# file names (they need a path rename), and every nested repository, worktree and git store.
# File names: when a folder's own name matches, every path inside it matches too. Such a path is not
# listed one by one: the folder's line counts them. A path whose own name (its last part) holds a term
# is always listed on its own line, in both name lists.
#
# The rule for changing this script: a change may add matches, never lose one. The guard tests
# (test_guard_*) and the completeness tests hold every case and every shape it has learned.
#
# What it cannot find: a person it was not told about; a description that identifies someone without
# naming them; anything outside ~/permanence; text inside compressed files; a name split by anything but
# whitespace, raw or JSON-escaped, or a file-read line prefix (a hyphen at a line break, a markdown quote
# marker); a name in another encoding (UTF-32, Shift-JIS, ...) or escaped another way (HTML entities
# such as &eacute; or &nbsp;, %-encoding such as %C3%A9 or %20).
#
# Read-only; changes no file. Exit 0, or 2 for a usage error.

PERMA="${PERMA_DIR:-$HOME/permanence}"
HERE="$(cd "$(dirname "$0")" && pwd)"

if [ ! -d "$PERMA" ]; then echo "No Permanence at $PERMA."; exit 0; fi
command -v python3 >/dev/null 2>&1 || { echo "perma-find: python3 is missing." >&2; exit 0; }

# The script reaches Python on its standard input, so the caller's standard input (where terms typed
# at the prompt, or piped in, arrive) is handed over as file descriptor 3. A closed one gives no terms.
if [ -e /dev/fd/0 ]; then exec 3<&0; else exec 3</dev/null; fi  # bash checks file descriptor 0 itself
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
history = partial = people = show_all = from_stdin = False
terms = []
for a in args:
    if a == "-":
        from_stdin = True
    elif a == "--history":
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


def read_terms():
    """Terms not given on the command line, so they stay out of shell history. At a terminal: a prompt,
    one term per line, and a blank line ends. With "-": one term per line from standard input, to its
    end. Otherwise none: standard input is never waited on unasked (a caller's pipe may never close)."""
    try:
        f = os.fdopen(3, encoding="utf-8", errors="replace")
    except OSError:
        return []
    tty = f.isatty()
    if not tty and not from_stdin:
        return []
    if tty:
        print("perma-find: type each name or term on its own line; a blank line starts the search.",
              file=sys.stderr)
    out = []
    while True:
        if tty:
            print("term: ", end="", file=sys.stderr, flush=True)
        line = f.readline()
        if not line or (tty and not line.strip()):
            return out
        if line.strip():
            out.append(unicodedata.normalize("NFC", line.strip()))


if not people and (not terms or from_stdin):
    read = read_terms()
    if any("�" in t for t in read):  # input that is not UTF-8 would become a term that matches nothing
        print("perma-find: a term read from standard input is not valid UTF-8; nothing was searched.",
              file=sys.stderr)
        sys.exit(2)
    terms += [t for t in read if t not in terms]  # with "-", these add to the command-line terms

PRECHECK = os.environ.get("PERMA_FIND_NO_PRECHECK") != "1"
TOP = os.path.realpath(PERMA)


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
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
            lines = as_text(data).splitlines()
        else:  # line by line, so one Latin-1 line does not garble the rest
            lines = [as_text(ln) for ln in data.splitlines()]
        for i, ln in enumerate(map(nfc, lines), 1):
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
    print("usage: perma-find.sh [--history] [--partial] [--all] [<subject> [alias ...] | -]   |   perma-find.sh --people\n"
          "  With no subject, a terminal asks for the terms; with -, they are read one per line from standard input.",
          file=sys.stderr)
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
# What may join two words of a subject, in contents and in names alike: any whitespace character, any
# punctuation character (Unicode category P: "-", "_", "/", ".", "—", "·" and the rest), and any other
# ASCII character that is not a letter or digit ("+", "|", "~" ...). A rule, not a list of cases.
JOINERS = sorted(set(SPACES) | {c for c in ALL if unicodedata.category(c).startswith("P")}
                 | {chr(i) for i in range(32, 127) if not chr(i).isalnum()})
# JSON's escaped form of each whitespace character and each non-ASCII joiner, as it follows the backslash:
# n, r, t, f, and the \uXXXX form in lower- or upper-case hex (a character above U+FFFF as a surrogate
# pair, 🐀). json.dumps writes every non-ASCII character so by default: "Zed—Quorn" holds
# "Zed Quorn" (v1.17.2 PR review). JSON inside a JSON string has more backslashes before it.
def _json_u(c, h):
    u = c.encode("utf-16-be")
    return "u" + "\\u".join(h % int.from_bytes(u[i:i + 2], "big") for i in range(0, len(u), 2))


ESCAPES = sorted({"n", "r", "t", "f"} | {_json_u(c, h) for c in set(SPACES) | {c for c in JOINERS if not c.isascii()}
                                         for h in ("%04x", "%04X")})
ARROW = "→"  # Claude Code's file-read output: spaces, the line number, then a TAB (today) or this arrow (older)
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


def alt(strings, enc):
    """One regex group for any of the strings, in this encoding (None if it can write none of them)."""
    forms = sorted({encode(s, enc) for s in strings} - {None}, key=lambda b: (-len(b), b))
    return b"(?:" + b"|".join(map(re.escape, forms)) + b")" if forms else None


def joins(seps, enc):
    """What may join two words, in this encoding: a run of any of these, mixed.
    - A joiner (JOINERS): whitespace, punctuation, or an ASCII character that is not a letter or digit. A
      backslash joins only where it does not start a JSON escape.
    - JSON-escaped whitespace or non-ASCII punctuation: a backslash, then an escape from ESCAPES. More backslashes before it (JSON
      inside JSON) are joiners themselves, so a run of backslashes can be read only one way: with "one
      or more" here as well, a long run could be split in exponentially many ways (a hang, v1.17.2 review).
    - A line break, then the line-number prefix of Claude Code's file-read output: spaces, digits, then
      a TAB or the arrow. The line break, the TAB and the arrow may each be raw or JSON-escaped."""
    one = re.escape(encode("\\", enc))
    # A backslash on its own joins only where it does not start a JSON escape (b, f, n, r, t, or u and four
    # hex digits, as in edge_before). Else in "Bo\tom" the backslash would join and the escape's letter would
    # start the next word ("Bo Tom", v1.17.2 PR review). Fixed width, so a backslash run is still read one way.
    lone = (one + b"(?!" + alt("bfnrt", enc) + b"|" + alt(["u"], enc) + alt("0123456789abcdefABCDEF", enc)
            + b"{4})")
    raw = b"|".join([re.escape(b) for b in sorted({encode(s, enc) for s in seps if s != "\\"} - {None})]
                    + [lone])
    bs = b"(?:" + one + b")+"  # only after the digits of a prefix, where no other joiner can start
    arrow = b"|".join(x for x in (alt([ARROW, "\t"], enc), bs + alt(["u%04x" % ord(ARROW), "t", "u0009"], enc)) if x)
    prefix = (b"(?:" + alt(["\n"], enc) + b"|" + one + alt(["n"], enc) + b")" + alt([" "], enc) + b"*"
              + alt("0123456789", enc) + b"+(?:" + arrow + b")")
    return b"(?:" + raw + b"|" + one + alt(ESCAPES, enc) + b"|" + prefix + b")+"


def edge_before(k, enc):
    """Where a word may start: not right after an ASCII letter or digit, unless that letter or digit
    ends a JSON escape (a backslash, then b, f, n, r or t, or u and four hex digits). The escape stands
    for one character that is not an ASCII letter, so it is a word edge: "...\\nAlice" holds "Alice"."""
    unit = (b"%s", b"%s\\x00", b"\\x00%s")[(k > 1) + (k > 2)]
    letter, hexd = unit % b"[A-Za-z0-9]", unit % b"[0-9A-Fa-f]"
    bs = re.escape(encode("\\", enc))
    return (b"(?:(?<!" + letter + b")|(?<=" + bs + alt("bfnrt", enc) + b")|(?<=" + bs + alt(["u"], enc)
            + hexd * 4 + b"))")


CAP = 16  # the most pre-check pieces per encoding
_FORMS = {f for c in JOINERS for enc, _ in ENCODINGS for f in [encode(c, enc)] if f}
ONEBYTE = {f for f in _FORMS if len(f) == 1}
JOINFORMS = {f for f in _FORMS if len(f) > 1}  # 2 to 4 bytes each


def covering(data, i):
    """The start and end of a whole multi-byte joiner form (any encoding) that holds the byte at i, or
    None. It may start before i: a single-byte step can leave the edge inside a joiner ("…" is E2 80 A6
    in UTF-8, and 80 is a one-byte joiner elsewhere), so the step looks around i, not only from it."""
    for k in (4, 3, 2):
        for s in range(max(0, i - k + 1), i + 1):
            if data[s:s + k] in JOINFORMS:
                return s, s + k
    return None


def widen(data, a, b, sepbytes):
    """a moved back and b moved forward over any run of joiners: a whole multi-byte joiner form that
    holds the next byte (tried first), or a byte in sepbytes. Never narrower than v1.17.1's window,
    which stepped over sepbytes alone."""
    while a > 0:
        c = covering(data, a - 1)
        if c:
            a = c[0]
        elif data[a - 1] in sepbytes:
            a -= 1
        else:
            break
    n = len(data)
    while b < n:
        c = covering(data, b)
        if c:
            b = c[1]
        elif data[b] in sepbytes:
            b += 1
        else:
            break
    return a, b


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

    def __init__(self, text):
        self.text, self.words = text, text.split()
        seps = JOINERS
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
            sep = joins(seps, enc)
            body = sep.join(b"".join(b"(?:" + b"|".join(map(re.escape, a)) + b")" for a in word) for word in alts)
            if not partial:
                letter = (b"[A-Za-z0-9]", b"[A-Za-z0-9]\\x00", b"\\x00[A-Za-z0-9]")[(k > 1) + (k > 2)]
                body = edge_before(k, enc) + body + b"(?!" + letter + b")"
            branches.append(b"(?P<e%d>%s)" % (k, body))
            self.reach = max([self.reach] + [sum(len(a[0]) for a in word) for word in alts])
            p = piece(alts)
            self.pieces = None if p is None or self.pieces is None else self.pieces | p
        self.rx = re.compile(b"|".join(branches)) if branches else None
        # The bytes a window widens over, one at a time (v1.17.1's set, kept so no window shrinks), plus
        # every one-byte form of a joiner. Longer forms of a joiner are stepped over whole (JOINFORMS):
        # their single bytes include letters, which would widen a window over all text.
        old = SPACES + ["_", ".", "-", "\\", "0123456789", ARROW] + ESCAPES
        self.sepbytes = frozenset([b for x in old for enc, _ in ENCODINGS for b in (encode(x, enc) or b"")]
                                  + [f[0] for f in ONEBYTE])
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
            a, b = widen(data, max(0, a - subj.reach), min(n, b + subj.reach), subj.sepbytes)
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


TEXT = [Subject(t) for t in terms]
NAME = TEXT  # one rule for contents and names (v1.17.2)


def all_matches(data, names=False):
    """Every match in raw bytes. names is kept for callers; contents and names share one rule now."""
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


def line_breaks(data, enc, unit, off):
    """Every line break (LF, CRLF or a lone CR) as (start, end), at the byte offset off modulo unit."""
    def at(b):
        out, i = set(), data.find(b)
        while i != -1:
            if i % unit == off:
                out.add(i)
            i = data.find(b, i + 1)
        return out
    cr, lf = "\r".encode(enc), "\n".encode(enc)
    lfs, crs = at(lf), at(cr)
    return sorted([(i, i + len(lf)) for i in lfs] + [(i, i + len(cr)) for i in crs if i + len(cr) not in lfs])


def lines_of(data, found):
    """{line number: snippet} for match objects, one entry per line, in each match's own encoding."""
    out, breaks = {}, {}
    for m in sorted(found, key=lambda m: m.start()):
        enc, unit = ENCODINGS[int(m.lastgroup[1:])]
        key = (enc, m.start() % unit)
        if key not in breaks:
            breaks[key] = line_breaks(data, enc, unit, key[1])
        br = breaks[key]
        st = [0] + [e for _, e in br]
        i = bisect.bisect_right(st, m.start())
        if i in out:
            continue
        j = bisect.bisect_right(st, max(m.start(), m.end() - 1))  # the line the match ends on
        end = br[j - 1][0] if j - 1 < len(br) else len(data)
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


# ---- The records: three sets, each filled where the action happens. The check compares them with find

name_seen = set()     # every path whose name was matched (filled only in match_name)
content_seen = set()  # every path whose bytes the matcher ran on (filled only in scan)
named_seen = set()    # every path named, one by one or as a member of a counted line (filled only in name_one)
named = []            # (kind, item): named, not searched (or not only searched)
named_rels = {}       # index in named -> the paths that item names (only items named through name_one)
names = []            # every "File names that match" line (filled only in match_name)
own_names = set()     # every matching path whose own name (its last part) holds a term
name_dirs = set()     # every matching path that is a folder (a link is not one)
target_lines = set()  # every "path → target" line: a link whose target text holds a term


def rel_of(full):
    return os.path.relpath(full, TOP).replace(os.sep, "/")


def match_name(rel, full):
    """The one place an entry's name is matched. Every entry on disk comes here first, before any other
    test: files, folders, links and special files, .git folders included, with or without --history.
    A link's target text is matched too. rel is the entry's exact path (no Unicode normalisation)."""
    name_seen.add(rel)
    if name_matches(os.fsencode(rel)):
        names.append(rel)
        if name_matches(os.fsencode(rel.rsplit("/", 1)[-1])):
            own_names.add(rel)
        if os.path.isdir(full) and not os.path.islink(full):
            name_dirs.add(rel)
    if os.path.islink(full):
        try:
            text = os.readlink(full)
        except OSError:
            return
        if name_matches(os.fsencode(text)):
            names.append("%s → %s" % (rel, text))
            target_lines.add(names[-1])


def name_one(kind, rels, show=None):
    """The one place a file is named. rels: one path, or the members of a group named on one counted
    line (show says how many and where; kind says why their contents were not searched)."""
    rels = [rels] if isinstance(rels, str) else rels
    named_seen.update(rels)
    named.append((kind, show if show is not None else rels[0]))
    named_rels[len(named) - 1] = rels


def scan(rel, data, names=False):
    """The one call that runs the matcher on a file's bytes. It records the file's exact path."""
    content_seen.add(rel)
    return all_matches(data, names)


# ---- The listing: every entry on disk, from os.walk ------------------------------------------------


def git_at(gd, *a):
    p = subprocess.run(["git", "--git-dir=" + gd, *a], capture_output=True)
    return p.stdout if p.returncode == 0 else None


unreadable_dirs = set()  # folders that cannot be listed or entered: name-matched, and named


def walk_error(e):
    unreadable_dirs.add(rel_of(e.filename))


disk, gitdirs = [], []  # (rel, full) of every entry that is not a folder; every git folder
for d, dirs, fs in os.walk(TOP, onerror=walk_error):
    if d != TOP and not os.access(d, os.X_OK):  # listed but cannot be entered: its files cannot be read
        unreadable_dirs.add(rel_of(d))
    if (os.path.isfile(os.path.join(d, "HEAD")) and os.path.isdir(os.path.join(d, "objects"))
            and git_at(d, "rev-parse", "--git-dir") is not None):
        gitdirs.append(d)
    for n in sorted(dirs + fs):
        full = os.path.join(d, n)
        rel = rel_of(full)
        match_name(rel, full)
        if n in fs or os.path.islink(full):  # a link to a folder is not followed: it is an entry like a file
            disk.append((rel, full))

# ---- What git lists: the working trees, nested repositories, and which files are ignored -----------


def own_repo(full):
    if not os.path.lexists(os.path.join(full, ".git")):
        return False
    top = git(full, "rev-parse", "--show-toplevel")
    return top is not None and os.path.realpath(os.fsdecode(top.strip())) == os.path.realpath(full)


repos = []      # (work-tree folder, how it is held)
checked = set()  # folders already checked for a repository of their own
listed = {}     # NFC path -> ignored?  Every path git lists (NFC only to join git's list to the disk)


def ls(repo, *opts):
    return [p for p in (git(repo, "ls-files", "-z", *opts) or b"").split(b"\0") if p]


def walk(repo, how):
    repos.append((repo, how))
    for ignored, kind, opts in ((False, "a gitlink", ("--cached",)),
                                (False, "an untracked repository", ("--others", "--exclude-standard")),
                                (True, "an ignored repository", ("--others", "--ignored", "--exclude-standard"))):
        for raw_rel in ls(repo, *opts):
            full = os.path.join(repo, os.fsdecode(raw_rel)).rstrip("/")
            rel = rel_of(full)
            if nfc(rel) in listed or not os.path.lexists(full):
                continue  # listed twice (a merge conflict), or tracked but deleted from disk
            listed[nfc(rel)] = ignored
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


walk(TOP, "Permanence")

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


def regular(full):
    try:
        return stat.S_ISREG(os.lstat(full).st_mode)
    except OSError:
        return False


# ---- The one step: every file that is not one of git's object files --------------------------------

hits = {}      # rel -> ({line: snippet}, number of matches)
raw = {}       # rel -> [exact bytes matched]  (perma-forget, planned, erases exactly these)
nul_files = []
ign = set()
past = []      # (store label, sort key, line, exact bytes): what git history holds


def a_link(rel, full):
    """A link is never followed (match_name has matched its target text). A target outside Permanence
    or a missing one is named; a target inside is searched where it sits, and the link is named."""
    text = os.readlink(full)
    target = os.path.realpath(full)
    if not os.path.exists(target):
        name_one("links to nothing", rel, "%s → %s" % (rel, text))
    elif target != TOP and not target.startswith(TOP + os.sep):
        name_one("links that lead outside Permanence", rel, "%s → %s" % (rel, target))
    else:
        name_one("links to something inside Permanence, not followed (it is searched where it sits)", rel,
                 "%s → %s" % (rel, text))


def account(rel, full, ignored=False, why=None, store=None, inside=None):
    """The one step every file goes through, wherever it was found (working tree, ignored, git folder,
    not listed by git). Only git's object files, read through git cat-file, skip it.
    In order: a link (never followed); not a regular file (never opened); cannot be read; binary
    (raw bytes searched and named); otherwise searched. store: the git folder it sits in, if any."""
    if os.path.islink(full):
        return a_link(rel, full)
    try:
        is_regular = stat.S_ISREG(os.lstat(full).st_mode)
    except OSError:
        is_regular = True  # read_bytes below names it as unreadable
    if not is_regular:
        return name_one("not regular files (FIFOs, sockets, devices), never opened", rel)
    data = read_bytes(full)
    if data is None:
        return name_one("files that could not be read", rel)
    if binary(data):
        name_one(BINARY, rel)
    if why:
        name_one(why, rel)
    if store is not None:  # a file in a git folder: listed with that store's history
        found = scan(rel, data, names=True)
        if found:
            n = len({m.span() for m in found})
            show = "%s/%s" % (os.path.basename(store), inside)
            past.append((stores[store][0], (4, show), "%s: %s" % (show, plural(n, "match", "matches")),
                         [m.group() for m in found]))
        return
    found = scan(rel, data)
    if found:
        hits[rel] = (lines_of(data, found), len({m.span() for m in found}))
        raw[rel] = [m.group() for m in found]
        if b"\0" in data:
            nul_files.append(rel)
        if ignored:
            ign.add(rel)


# git cat-file opens every file among a store's objects itself, and would block on a FIFO there. So a
# store with anything but regular files among its objects is not given to git: it is named instead.
unsafe = {gd for gd in gitdirs for rel, full in disk
          if full.startswith(os.path.join(gd, "objects") + os.sep) and store_of(full) == gd and not regular(full)}
for gd in sorted(unsafe):
    named.append(("git stores not read: something other than a regular file sits among the objects",
                  stores[gd][0]))

in_git = set()   # every file in a git folder
not_opened = []  # without --history: every file in a git folder (one counted line)
objfiles = {}    # git folder -> [(rel, path inside it, full)]: git's object files, read through git cat-file
gitfiles = {}    # git folder -> [(rel, path inside it, full)]: every other file in it
for rel, full in disk:
    gd = store_of(full)
    if nfc(rel) in listed:  # git lists it in a working tree (a bare repository's files too): searched as such
        account(rel, full, listed[nfc(rel)])
    elif gd:
        in_git.add(rel)
        inside = os.path.relpath(full, gd).replace(os.sep, "/")
        loose = re.fullmatch(r"objects/[0-9a-f]{2}/[0-9a-f]{38,62}", inside)
        packed = re.fullmatch(r"objects/pack/pack-[0-9a-f]+\.pack", inside) and os.path.isfile(full[:-5] + ".idx")
        if not history:
            not_opened.append(rel)
        elif (loose or packed) and regular(full):  # git cat-file reads these; a FIFO or link goes to the one step
            objfiles.setdefault(gd, []).append((rel, inside, full))
        else:
            gitfiles.setdefault(gd, []).append((rel, inside, full))
    else:  # on disk, but git lists it in no working tree
        account(rel, full, why="files git does not list (raw bytes searched)")
if not_opened:
    name_one("git stores and .git folders, not searched (add --history)", not_opened,
             "%s in %s" % (plural(len(not_opened), "file"), plural(len(gitdirs), "git folder")))

# ---- With --history: every object in each git store, and every other file in each git folder -------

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
    mine = sorted(objfiles.get(gd, []))
    if mine:
        name_one("git object files not given to git (see the store named above)" if gd in unsafe else
                 "git object files, read through git cat-file (each object is searched; the file's own bytes are not)",
                 [rel for rel, _, _ in mine], "%s in %s" % (plural(len(mine), "file"), where))
    if problems:
        named.append(("git stores only partly read", "%s: %s" % (where, "; ".join(problems[:3]))))
    missing = {m.group(1) for m in (re.match(r"^([0-9a-f]{40,64}) missing$", pr) for pr in problems) if m}
    whole = any(not re.match(r"^[0-9a-f]{40,64} missing$", pr) for pr in problems)
    for rel, inside, full in mine:  # what git could not read: its raw bytes go through the one step too
        oid = inside[8:10] + inside[11:] if inside.startswith("objects/") and inside[10:11] == "/" else None
        if oid in missing or (whole and inside.endswith(".pack")):
            account(rel, full, store=gd, inside=inside)
    for rel, inside, full in sorted(gitfiles.get(gd, [])):
        account(rel, full, store=gd, inside=inside)


if history:
    for gd in gitdirs:
        search_store(gd)

# ---- The check: find, a different program, lists every entry on disk; compared both ways -----------


def find_list(*expr):
    """The exact paths find lists under Permanence (links not followed), or None if it cannot run."""
    try:
        p = subprocess.run(["find", TOP, *expr, "-print0"], capture_output=True)
    except OSError:
        return None
    for ln in p.stderr.decode("utf-8", errors="replace").splitlines():
        m = re.match(r"^find: [‘'`]?(.+?)[’']?: ", ln)
        if m:
            unreadable_dirs.add(rel_of(m.group(1)))
    return {rel_of(os.fsdecode(x)) for x in p.stdout.split(b"\0") if x and os.fsdecode(x) != TOP}


find_names = find_list("-mindepth", "1")
find_files = find_list("!", "-type", "d")
if find_names is not None:
    find_names |= unreadable_dirs
for d in sorted(unreadable_dirs):
    named.append(("folders that could not be read or entered (find does not count the files inside)", d))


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


def name_lines():
    """The "File names that match" lines, and how many paths are not listed one by one. A path inside a
    matching folder whose own name (its last part) holds no term matches only through that folder: it
    is not listed on its own, and each matching folder's line says how many such paths are inside it.
    Every path whose own name holds a term, and every link target line, keeps a line of its own."""
    def folders_above(r):
        parts = r.split("/")
        return ["/".join(parts[:i]) for i in range(1, len(parts))]
    hidden = {r for r in names if r not in target_lines and r not in own_names
              and any(up in name_dirs for up in folders_above(r))}
    inside = {}
    for r in hidden:
        for up in folders_above(r):
            if up in name_dirs:
                inside[up] = inside.get(up, 0) + 1
    out = []
    for r in sorted(set(names) - hidden):
        out.append(r if r not in inside else "%s\n      + %s inside it, not listed one by one (their own names hold"
                   " no term)" % (r, plural(inside[r], "entry", "entries")))
    return out, len(hidden)


named_searched = sum(1 for i in range(len(named)) if named_rels.get(i) and set(named_rels[i]) <= content_seen)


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

name_shown, name_inside = name_lines()
if names:
    print("\nFile names that match: %d%s" % (len(names), (" (%d of them not listed one by one: they are counted under a matching folder)"
                                                          % name_inside) if name_inside else ""))
    listing(name_shown, "    ")

if history:
    print("\nIn git history: %s" % (plural(len(past), "item") if past else "no matches."))
    for gd in gitdirs:
        where = stores[gd][0]
        mine = sorted((p for p in past if p[0] == where), key=lambda p: p[1])
        if mine:
            print("  %s — %s" % (where, plural(len(mine), "item")))
            listing([p[2] for p in mine], "    ")

if named:  # an item is counted as searched only if every path it names was searched
    print("\nNamed, not searched: %d%s" % (len(named) - named_searched,
                                           ("; searched and also named: %d" % named_searched) if named_searched else ""))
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
        print("  Names that match (a path rename): %d%s" % (len(names) + len(hist_names), (
            " (%d of them counted under a matching folder: renaming the folder renames them)" % name_inside) if name_inside else ""))
        listing(name_shown + ["%s: %s" % (p[0], p[2]) for p in hist_names], "    ")
    if nested:
        print("  Nested repositories (each has its own history): %d" % len(nested))
        listing(nested, "    ")

total = count(current) + count(local)
print("\nTotal: %s in files%s." % (plural(total, "match", "matches"),
                                   (", %s in git history" % plural(len(past), "item")) if history
                                   else " (add --history to search git history too)"))
print("Searched: %s in %s%s; %s named, not searched." % (
    plural(len(content_seen - in_git), "file"), plural(len(repos), "working tree"),
    (", %s in %s and %s in git folders" % (plural(objects, "object"), plural(len(gitdirs), "git store"),
                                           plural(len(content_seen & in_git), "other file"))) if history
    else " (not git history)",
    plural(len(named) - named_searched, "item")))
# The check: find's lists against the records, both ways, on exact paths. Names: every entry, folders
# included, against the paths match_name saw. Content: every entry that is not a folder, against the
# paths scan read and the paths name_one named. No label counts; only these records do.
accounted = content_seen | named_seen
if find_names is None or find_files is None:
    print("WARNING: `find` could not run, so the entries on disk were not counted a second way.")
else:
    print("On disk (counted by find): %s, every name matched; %s that %s not folders = %d searched"
          " + %d searched and named + %d named." % (
              plural(len(find_names), "entry", "entries"), plural(len(find_files), "file"),
              "is" if len(find_files) == 1 else "are", len(content_seen - named_seen),
              len(content_seen & named_seen), len(named_seen - content_seen)))
    for paths, what, why in ((find_names - name_seen, ("entry", "entries"), "on disk, but its name was not matched"),
                             (name_seen - find_names, ("entry", "entries"), "name matched, but find does not see it on disk"),
                             (find_files - accounted, ("file", "files"), "on disk, but neither searched nor named"),
                             (accounted - find_files, ("file", "files"), "searched or named, but find does not see it on disk")):
        if paths:
            print("WARNING: %s %s: %s" % (plural(len(paths), *what), why, ", ".join(sorted(paths))))
if unreadable_dirs:
    print("Not readable: %s (the entries inside are neither searched nor named): %s" % (
        plural(len(unreadable_dirs), "folder"), ", ".join(sorted(unreadable_dirs))))
PY
