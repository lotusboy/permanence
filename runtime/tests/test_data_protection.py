"""Data protection: runtime/perma-find.sh (v1.17.0, where a person appears), runtime/perma-dp-check.sh
(v1.16.0, the technical measures on this machine) and the optional "Data protection:" line in
PROJECT.md. Both scripts are read-only. Standard library only; a scratch Permanence in its own git repo. The
dp-check tests run with a minimal PATH and stub commands (fdesetup, lsblk, findmnt, manage-bde,
git-filter-repo), so they behave the same on every machine."""
import gzip
import os
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "runtime"
FIND = RUNTIME / "perma-find.sh"
CHECK = RUNTIME / "perma-dp-check.sh"
TOOLS = ("bash", "python3", "git", "find", "sed", "grep", "sort", "dirname", "cat", "head", "tr", "uname",
         "mkdir", "env", "wc", "ls")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(os.path.realpath(self.tmp.name))
        self.home = self.base / "home"
        self.home.mkdir()
        self.make_perma(self.home / "permanence")

    def tearDown(self):
        self.tmp.cleanup()

    def make_perma(self, path):
        self.perma = path
        (path / "_meta").mkdir(parents=True)
        (path / "_meta" / "PROJECT.md").write_text("# meta\n")
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "PERMA_DIR": str(path)}
        self.git("init", "-q")
        self.git("config", "user.name", "CI")
        self.git("config", "user.email", "ci@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "/dev/null")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.perma), *args], check=True, capture_output=True, env=self.env)

    def write(self, rel, text):
        p = self.perma / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg="c"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg)

    def run_script(self, script, *args, env=None, cwd=None, input=""):
        # input: the script's standard input, never the terminal the tests run in (perma-find reads
        # its terms there when none are given, v1.17.1)
        p = subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=env or self.env, cwd=cwd,
                           input=input)
        return p.returncode, p.stdout, p.stderr


GIT_ID = ["-c", "user.name=CI", "-c", "user.email=ci@example.com", "-c", "commit.gpgsign=false"]


class Find(Base):
    def find(self, *args, env=None):
        code, out, err = self.run_script(FIND, *args, env=env)
        self.assertEqual((code, err), (0, ""))
        return out

    def section(self, out, title):
        """One output section: from its title line to the next blank line."""
        start = out.find("\n" + title)
        self.assertNotEqual(start, -1, out)
        end = out.find("\n\n", start + 1)
        return out[start + 1:end if end != -1 else len(out)]

    def nested(self, rel, commit=True):
        d = self.perma / rel
        d.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        if commit:
            subprocess.run(["git", "-C", str(d), "add", "-A"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(d), *GIT_ID, "commit", "-q", "--allow-empty", "-m", "s"], check=True,
                           capture_output=True)

    # -- restored from the v1.16.0 draft (61e1b9e), unchanged --

    def test_every_file_type_grouped_by_stream(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "## 2026-06-01\n\nMet Alice Smith about the order.\n")
        self.write("acme/shop/PEOPLE.md", "## Alice Smith — supplier lead\n")
        self.write("acme/shop/design/notes.md", "AS agreed the price.\n")
        self.write("solo/PROJECT.md", "# p\n")
        self.write("solo/QUESTIONS.md", "- Ask alice smith about delivery\n")
        self.write("LOG.md", "## 2026-06-02\n\nA note about Alice Smith.\n")
        self.write("_personal/words.txt", "Alice Smith\n")
        self.commit()
        out = self.find("Alice Smith", "AS")
        self.assertIn("In Permanence's files: 6 matches in 6 files, 4 places", out)
        self.assertIn("  acme/shop — 3 matches in 3 files", out)
        self.assertIn("    acme/shop/design/notes.md: 1 match\n      1  AS agreed the price.", out)
        self.assertIn("  perma-meta — 1 match in 1 file\n    LOG.md: 1 match", out)
        self.assertIn("  solo — 1 match in 1 file", out)
        self.assertTrue(out.index("  solo —") < out.index("  not in a stream — 1 match in 1 file"))

    def test_whole_words_case_and_partial(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "Al met someone\nalice was here\nAlso noted\nALICE again\n")
        self.commit()
        self.assertIn("2 matches", self.find("alice").split("\n")[2])
        self.assertIn("acme/shop/LOG.md: 1 match\n      1  Al met someone", self.find("Al"))
        self.assertIn("acme/shop/LOG.md: 4 matches", self.find("--partial", "Al"))

    def test_local_files_git_ignores(self):
        self.write(".gitignore", "_meta/events.jsonl\n.consolidation/\nCONTENTS.md\n")
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit()
        self.write("_meta/events.jsonl", '{"message": "ask Alice about it"}\n')
        self.write(".consolidation/REPORT-1.md", "Alice is mentioned here.\n")
        self.write("acme/shop/CONTENTS.md", "- notes on Alice\n")
        out = self.find("Alice")
        self.assertIn("In Permanence's files: no matches.", out)
        self.assertIn("In local files git ignores (never in history, but on this disk): 3 matches in 3 files", out)
        self.assertIn("_meta/events.jsonl: 1 match", out)

    def test_an_uncommitted_new_file_is_found(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit()
        self.write("acme/shop/LOG.md", "Alice, not committed yet.\n")
        self.assertIn("acme/shop/LOG.md: 1 match", self.find("Alice"))

    def test_people(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/PEOPLE.md", "# PEOPLE\n\n## <Name> — <role>\n\n## Alice Smith — supplier lead\n\n## Bob\n")
        self.commit()
        out = self.find("--people")
        self.assertIn("People named in PEOPLE.md files: 2", out)
        self.assertIn("  acme/shop · PEOPLE.md:5 · Alice Smith — supplier lead", out)
        self.assertIn("  acme/shop · PEOPLE.md:7 · Bob", out)

    def test_no_match_and_read_only(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "Nothing personal.\n")
        self.commit()
        before = (self.perma / "acme/shop/LOG.md").stat().st_mtime_ns
        out = self.find("--history", "Nobody")
        self.assertIn("In Permanence's files: no matches.", out)
        self.assertIn("Total: 0 matches in files", out)
        status = subprocess.run(["git", "-C", str(self.perma), "status", "--porcelain"], capture_output=True,
                                text=True).stdout
        self.assertEqual(status, "")
        self.assertEqual((self.perma / "acme/shop/LOG.md").stat().st_mtime_ns, before)

    def test_the_cap_and_all(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "".join("Alice line %d\n" % i for i in range(20)))
        for i in range(20):
            self.write("acme/shop/notes/n%02d.md" % i, "Alice\n")
        self.commit()
        out = self.find("Alice")
        self.assertIn("acme/shop/LOG.md: 20 matches\n      1  Alice line 0\n      2  Alice line 1\n      …", out)
        self.assertIn("… and 6 more files (--all lists every match)", out)
        full = self.find("--all", "Alice")
        self.assertNotIn("more files", full)
        self.assertIn("      20  Alice line 19", full)
        self.assertIn("acme/shop/notes/n19.md: 1 match", full)

    def test_usage_and_missing_permanence(self):
        code, out, err = self.run_script(FIND)
        self.assertEqual(code, 2)
        self.assertIn("usage: perma-find.sh", err)
        code, out, err = self.run_script(FIND, "--bogus", "x")
        self.assertEqual(code, 2)
        env = dict(self.env, PERMA_DIR=str(self.base / "missing"))
        code, out, err = self.run_script(FIND, "Alice", env=env)
        self.assertEqual((code, out), (0, "No Permanence at %s.\n" % (self.base / "missing")))

    def test_names_split_or_spelled_another_way(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "Met Alice\nSmith today.\nAlso Alice Smith.\nSaw Pat O’Brien.\n")
        self.write("acme/shop/WIP.md", unicodedata.normalize("NFD", "Renée called.\n"))
        self.commit()
        out = self.find("Alice Smith")
        self.assertIn("acme/shop/LOG.md: 2 matches\n      1  Met Alice Smith today.\n      3  Also Alice", out)
        self.assertIn("acme/shop/LOG.md: 1 match\n      4  Saw Pat O’Brien.", self.find("O'Brien"))
        self.assertIn("acme/shop/WIP.md: 1 match", self.find("Renée"))

    def test_nested_repo_file_names_and_ignored_folders(self):
        self.write(".gitignore", ".claude/\n__pycache__/\n")
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/people/alice-smith.md", "No name in here.\n")
        self.commit()
        self.write("acme/shop/clone/README.md", "Alice Smith owns this.\n")
        subprocess.run(["git", "init", "-q", str(self.perma / "acme/shop/clone")], check=True)
        self.write(".claude/settings.local.json", '{"note": "Alice Smith"}\n')
        self.write("runtime/__pycache__/x.pyc", "Alice Smith\n")
        out = self.find("Alice Smith")
        self.assertIn("acme/shop/clone/README.md: 1 match", out)
        # v1.17.0 round 4: no cache rule; an ignored .pyc is searched like any file
        self.assertIn("In local files git ignores (never in history, but on this disk): 2 matches in 2 files\n"
                      "    .claude/settings.local.json: 1 match", out)
        self.assertIn("    runtime/__pycache__/x.pyc: 1 match", out)
        self.assertIn("File names that match: 1\n    acme/shop/people/alice-smith.md", out)

    # -- restored from 61e1b9e, changed on purpose in v1.17.0 (each says what changed) --

    def test_a_word_edge_is_anything_but_an_ascii_letter_or_digit(self):
        # 61e1b9e: "Anné" did not match "Ann" (é counted as a letter). Now it does: an added match.
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "Anné called.\n")
        self.commit()
        self.assertIn("acme/shop/LOG.md: 1 match", self.find("Ann"))

    def test_utf16_and_files_with_nul_bytes_are_searched(self):
        # 61e1b9e named scan.bin "binary" and did not search it. Now it is searched and flagged.
        self.write("acme/shop/PROJECT.md", "# p\n")
        (self.perma / "acme/shop/notes.txt").write_bytes("Alice wrote this.\n".encode("utf-16"))
        (self.perma / "acme/shop/scan.bin").write_bytes(b"\0\0Alice")
        self.commit()
        out = self.find("Alice")
        self.assertIn("acme/shop/notes.txt: 1 match\n      1  Alice wrote this.", out)
        self.assertIn("acme/shop/scan.bin: 1 match", out)
        self.assertIn("Matched files with NUL bytes (whole-file removal): 2\n    acme/shop/notes.txt\n"
                      "    acme/shop/scan.bin", out)

    def test_latin1_unreadable_and_links_are_named(self):
        # 61e1b9e: "1 link to folders outside Permanence, not followed". Now every list has a count.
        self.write("acme/shop/PROJECT.md", "# p\n")
        (self.perma / "acme/shop/old.txt").write_bytes("Zoë called.\n".encode("latin-1"))
        outside = self.base / "elsewhere"
        outside.mkdir()
        (self.perma / "acme/shop/archive").symlink_to(outside)
        self.commit()
        locked = self.perma / "acme/shop/locked.md"
        locked.write_text("Zoë\n")
        locked.chmod(0)
        try:
            out = self.find("Zoë")
        finally:
            locked.chmod(0o644)
        self.assertIn("acme/shop/old.txt: 1 match", out)
        if os.geteuid() != 0:  # root reads any file
            self.assertIn("  Files that could not be read: 1\n    acme/shop/locked.md", out)
        self.assertIn("  Links that lead outside Permanence: 1\n    acme/shop/archive → %s" % outside, out)

    def test_a_link_to_a_file_outside_is_named_not_searched(self):
        # 61e1b9e searched a linked file outside Permanence. The owner chose (2026-12-01): every link
        # follows one rule. It is never followed; one that leads outside is named.
        self.write("acme/shop/PROJECT.md", "# p\n")
        outside = self.base / "elsewhere.md"
        outside.write_text("Call Yolanda Brisk.\n")
        self.write("acme/shop/target.md", "Yolanda Brisk, inside.\n")
        (self.perma / "acme/shop/notes.md").symlink_to(outside)
        (self.perma / "acme/shop/inside.md").symlink_to(self.perma / "acme/shop/target.md")
        (self.perma / "acme/shop/gone.md").symlink_to(self.base / "missing.md")
        os.symlink("../tobiah-wexford-old.md", self.perma / "acme/shop/old.md")  # its target text names someone
        self.commit()
        self.assertIn("File names that match: 1\n    acme/shop/old.md → ../tobiah-wexford-old.md",
                      self.find("Tobiah Wexford"))
        out = self.find("Yolanda Brisk")
        self.assertIn("In Permanence's files: 1 match in 1 file", out)
        self.assertIn("acme/shop/target.md: 1 match", out)  # an inside target is searched where it sits
        self.assertIn("  Links that lead outside Permanence: 1\n    acme/shop/notes.md → %s" % outside, out)
        self.assertIn("  Links to nothing: 2\n    acme/shop/gone.md → %s\n" % (self.base / "missing.md"), out)

    # -- new in v1.17.0 --

    # v1.17.1: words joined by whitespace written another way (JSON-escaped, once or more; a line break
    # with the line-number prefix of Claude Code's file-read output), and a word right after a JSON
    # escape. (shape, file, bytes, subject). Both guard tests below hold every row.
    ESCAPED_ROWS = [
        ("JSON: an escaped line break", "acme/esc/nl.jsonl", b'{"t": "met Ari\\nEscnl"}\n', "Ari Escnl"),
        ("JSON: escaped twice", "acme/esc/nl2.jsonl", b'{"t": "{\\"u\\": \\"met Bex\\\\nEsctwice\\"}"}\n',
         "Bex Esctwice"),
        ("JSON: an escaped CR LF and tab", "acme/esc/crtab.jsonl", b'{"t": "Cai\\r\\n\\tEsccr"}\n', "Cai Esccr"),
        ("JSON: an escaped space", "acme/esc/sp.jsonl", b'{"t": "Dov\\u0020Escsp"}\n', "Dov Escsp"),
        ("JSON: an escaped NBSP, lower-case hex", "acme/esc/nbsp.jsonl", b'{"t": "Eda\\u00a0Escnb"}\n', "Eda Escnb"),
        ("JSON: an escaped NBSP, upper-case hex", "acme/esc/nbsp-up.jsonl", b'{"t": "Fay\\u00A0Escnbup"}\n',
         "Fay Escnbup"),
        ("file-read lines", "acme/esc/read.txt", "    12→met Gus\n    13→Escread\n".encode(), "Gus Escread"),
        ("file-read lines in JSON", "acme/esc/read.jsonl", '{"t": "    12→met Hob\\n    13→Escreadj"}\n'.encode(),
         "Hob Escreadj"),
        ("file-read lines in JSON, arrow escaped", "acme/esc/read-a.jsonl",
         b'{"t": "    12\\u2192met Ina\\n    13\\u2192Escreada"}\n', "Ina Escreada"),
        ("a word right after an escaped line break", "acme/esc/edge.jsonl", b'{"t": "first\\nJem Escedge"}\n',
         "Jem Escedge"),
        ("a word right after an escaped quote mark", "acme/esc/quote.jsonl",
         b'{"t": "said \\u201cKip Escquote\\u201d"}\n', "Kip Escquote"),
        ("UTF-16: an escaped line break", "acme/esc/nl16.txt", '{"t": "met Lev\\nEscsixteen"}\n'.encode("utf-16"),
         "Lev Escsixteen"),
        ("UTF-16: file-read lines", "acme/esc/read16.txt", "    12→met Mae\n    13→Escreadsix\n".encode("utf-16"),
         "Mae Escreadsix"),
        ("Latin-1: an escaped line break", "acme/esc/nl-latin1.txt",
         '{"t": "met Nél\\nEsclätin"}\n'.encode("cp1252"), "Nél Esclätin"),
        ("Latin-1: file-read lines, arrow escaped", "acme/esc/read-latin1.txt",
         '{"t": "12\\u2192met Öda\\n    13\\u2192Escreadlat"}\n'.encode("cp1252"), "Öda Escreadlat"),
        # Claude Code's file-read prefix today ends in a TAB, not the arrow.
        ("file-read lines, TAB", "acme/esc/readtab.txt", b"    12\tmet Pia\n    13\tEsctab\n", "Pia Esctab"),
        ("file-read lines in JSON, TAB escaped", "acme/esc/readtab.jsonl",
         b'{"t": "    12\\tmet Quin\\n    13\\tEsctabj"}\n', "Quin Esctabj"),
        ("file-read lines, TAB, CR LF", "acme/esc/readtab-crlf.txt", b"    12\tmet Rue\r\n    13\tEsctabcr\r\n",
         "Rue Esctabcr"),
        ("file-read lines in JSON, TAB as \\u0009", "acme/esc/readtab-u.jsonl",
         b'{"t": "    12\\u0009met Sid\\n    13\\u0009Esctabu"}\n', "Sid Esctabu"),
        ("UTF-16: file-read lines, TAB", "acme/esc/readtab16.txt",
         "    12\tmet Tam\n    13\tEsctabsix\n".encode("utf-16"), "Tam Esctabsix"),
        ("Latin-1: file-read lines in JSON, TAB escaped", "acme/esc/readtab-latin1.txt",
         '{"t": "12\\tmet Tèo\\n    13\\tEsctablat"}\n'.encode("cp1252"), "Tèo Esctablat"),
        # v1.17.2: words joined by punctuation or an ASCII symbol, in contents as in names (one rule).
        ("a link to a file named with a dash", "acme/join/link.md", b"see [notes](uma-escdash-notes.md)\n",
         "Uma Escdash"),
        ("a folder path with an underscore", "acme/join/path.md", b"in /x/vic_escunder/y\n", "Vic Escunder"),
        ("a path with a slash", "acme/join/slash.md", b"at wes/escslash/z\n", "Wes Escslash"),
        ("a dot, as in an address", "acme/join/dot.md", b"mail to xia.escdot today\n", "Xia Escdot"),
        ("a plus", "acme/join/plus.md", b"with Yul+Escplus\n", "Yul Escplus"),
        ("a pipe", "acme/join/pipe.md", b"| Dax|Escpipe |\n", "Dax Escpipe"),
        ("an em dash", "acme/join/uni.md", "Zed—Escemdash\n".encode(), "Zed Escemdash"),
        ("a middle dot", "acme/join/mid.md", "Fen·Escmiddot\n".encode(), "Fen Escmiddot"),
        ("UTF-16: an em dash", "acme/join/uni16.txt", "Abe—Escemsix\n".encode("utf-16"), "Abe Escemsix"),
        ("Latin-1: an en dash", "acme/join/uni-latin1.txt", "Bo–Escendash\n".encode("cp1252"), "Bo Escendash"),
        ("JSON: a dash right after an escaped line break", "acme/join/esc.jsonl",
         b'{"t": "x\\nCy-Escjson"}\n', "Cy Escjson"),
        # v1.17.2 PR review: JSON-escaped punctuation joins too (json.dumps writes non-ASCII so by default).
        ("JSON: an escaped em dash", "acme/join/escdash.jsonl", b'{"t": "Ivo\\u2014Escjsondash"}\n',
         "Ivo Escjsondash"),
        ("JSON: an escaped curly apostrophe", "acme/join/escapos.jsonl", b'{"t": "Jem\\u2019Escjsonapos"}\n',
         "Jem Escjsonapos"),
        ("JSON: escaped punctuation above U+FFFF (a surrogate pair, upper-case hex)", "acme/join/escastral.jsonl",
         b'{"t": "Kai\\uD800\\uDD00Escjsonastral"}\n', "Kai Escjsonastral"),
    ]

    def test_guard_working_tree_every_shape_in_every_place(self):
        """The rule for perma-find: a change may add matches, never lose one. One subject per shape and
        per place any round has handled, so a change that replaces a working path names the row here.
        Add a row whenever perma-find learns a new case."""
        outside = self.base / "elsewhere"
        outside.mkdir()
        (outside / "linked.md").write_text("Ulla Linkfile\n")
        table = [  # (shape or place, file, bytes, subject); committed unless the place says otherwise
            ("plain", "acme/shop/LOG.md", b"Met Aaron Abbot.\n", "Aaron Abbot"),
            ("capitals", "acme/shop/case.md", b"ADA BYRON called.\n", "Ada Byron"),
            ("an email", "acme/shop/email.md", b"Mail ci@example.com today.\n", "ci@example.com"),
            ("a line break", "acme/shop/wrap.md", b"Met Bea\nBroken today.\n", "Bea Broken"),
            ("a non-breaking space", "acme/shop/nbsp.md", "Cy Nbsp".encode() + b"\n", "Cy Nbsp"),
            ("a curly apostrophe", "acme/shop/curly.md", "Dee O’Curly".encode() + b"\n", "Dee O'Curly"),
            ("decomposed (NFD)", "acme/shop/nfd.md", unicodedata.normalize("NFD", "René Nfd").encode() + b"\n",
             "René Nfd"),
            ("UTF-8 accent", "acme/shop/utf8.md", "Zoë Utf\n".encode(), "Zoë Utf"),
            ("UTF-16", "acme/shop/utf16.txt", "Eve Sixteen\n".encode("utf-16"), "Eve Sixteen"),
            ("Latin-1", "acme/shop/latin1.txt", "Flo Lätin\n".encode("latin-1"), "Flo Lätin"),
            ("UTF-8 with one bad byte", "acme/shop/mixed.md", "Gil Mïxed\n".encode() + b"cut: caf\xc3\n",
             "Gil Mïxed"),
            ("a hidden folder", "acme/shop/.hidden/notes.md", b"Hal Hidden\n", "Hal Hidden"),
            ("no stream", "_personal/notes.md", b"Ida Personal\n", "Ida Personal"),
            ("an untracked repository", "acme/shop/clone/README.md", b"Jo Untracked\n", "Jo Untracked"),
            ("a gitlink", "acme/shop/sub/README.md", b"Kim Gitlink\n", "Kim Gitlink"),
            ("uncommitted", "acme/shop/new.md", b"Lu Uncommitted\n", "Lu Uncommitted"),
            ("ignored: the outbox", "_meta/events.jsonl", b'{"message": "Mo Outbox"}\n', "Mo Outbox"),
            ("ignored: CONTENTS.md", "acme/shop/CONTENTS.md", b"- Ned Contents\n", "Ned Contents"),
            ("ignored: .claude/", ".claude/settings.local.json", b'{"note": "Oli Claude"}\n', "Oli Claude"),
        ] + self.ESCAPED_ROWS
        late = {"acme/shop/new.md", "_meta/events.jsonl", "acme/shop/CONTENTS.md", ".claude/settings.local.json"}
        self.write(".gitignore", "_meta/events.jsonl\nCONTENTS.md\n.claude/\n")
        self.write("acme/shop/PROJECT.md", "# p\n")
        for _, rel, data, _ in table:
            if rel not in late:
                (self.perma / rel).parent.mkdir(parents=True, exist_ok=True)
                (self.perma / rel).write_bytes(data)
        (self.perma / "acme/shop/linked.md").symlink_to(outside / "linked.md")
        self.nested("acme/shop/sub")
        self.git("add", "acme/shop/sub")
        self.commit("tracked rows")  # acme/shop/sub is now a gitlink; clone/ is not yet a repo
        subprocess.run(["git", "init", "-q", str(self.perma / "acme/shop/clone")], check=True)
        for _, rel, data, _ in table:
            if rel in late:
                (self.perma / rel).parent.mkdir(parents=True, exist_ok=True)
                (self.perma / rel).write_bytes(data)
        self.write("acme/shop/people/pia-filename.md", "nothing\n")
        out = self.find("--all", *[row[3] for row in table], "Ulla Linkfile", "Pia Filename")
        missed = [(shape, rel) for shape, rel, _, _ in table if not re.search(r"^ +%s: \d+ match" % re.escape(rel), out, re.M)]
        self.assertEqual(missed, [], out)
        self.assertIn("File names that match: 1\n    acme/shop/people/pia-filename.md", out)
        # a link to a file outside: named, not searched (the owner's choice, 2026-12-01)
        self.assertIn("  Links that lead outside Permanence: 1\n    acme/shop/linked.md → ", out)
        self.assertNotIn("Ulla", out.replace('"Ulla Linkfile"', ""))

    def test_guard_history_every_shape_kept_only_in_history(self):
        """13 shapes that live only in git history. 61e1b9e's history search found 5 and missed 8 silently.
        Each row: (shape, subject, what the history list must show). v1.17.1 adds every ESCAPED_ROWS shape."""
        g = self.git
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit("start")
        shapes = [  # committed, then deleted from the working tree
            ("a line break", "wrap.md", b"Met Hana\nHistwrap today.\n"),
            ("a non-breaking space", "nbsp.md", "Ivo Histnbsp\n".encode()),
            ("decomposed (NFD)", "nfd.md", unicodedata.normalize("NFD", "Józef Histnfd\n").encode()),
            ("UTF-16", "utf16.txt", "Kai Histsixteen\n".encode("utf-16")),
            ("Latin-1", "latin1.txt", "Lea Histlätin\n".encode("latin-1")),
            ("binary (NUL bytes)", "scan.bin", b"\0\0Max Histbinary\0"),
            ("plain", "plain.md", b"Tia Histplain\n"),
        ] + [(shape, "esc-" + os.path.basename(rel), data) for shape, rel, data, _ in self.ESCAPED_ROWS]
        for _, name, data in shapes:
            (self.perma / "acme/shop" / name).write_bytes(data)
        self.write("acme/shop/people/rex-histname.md", "nothing\n")
        self.write("acme/shop/sam-histold.md", "nothing either\n")
        self.commit("add")
        g("mv", "acme/shop/sam-histold.md", "acme/shop/renamed.md")
        for _, name, _ in shapes:
            (self.perma / "acme/shop" / name).unlink()
        (self.perma / "acme/shop/people/rex-histname.md").unlink()
        self.commit("remove")
        self.write("acme/shop/staged.md", "Nia Histstaged\n")  # staged, never committed
        g("add", "acme/shop/staged.md")
        g("rm", "-q", "--cached", "acme/shop/staged.md")
        (self.perma / "acme/shop/staged.md").unlink()
        subprocess.run(["git", "-C", str(self.perma), "hash-object", "-w", "--stdin"], input=b"Oda Histdangling\n",
                       check=True, capture_output=True)
        self.write("acme/shop/PROJECT.md", "# p\nPat Histstash\n")
        g("stash", "-q")
        g("commit", "-q", "--allow-empty", "-m", "A note on Quin Histreset")
        g("reset", "-q", "--hard", "HEAD~1")
        table = [  # (shape, subject, what the history list shows)
            ("a line break", "Hana Histwrap", "blob"), ("a non-breaking space", "Ivo Histnbsp", "blob"),
            ("decomposed (NFD)", "Józef Histnfd", "blob"), ("UTF-16", "Kai Histsixteen", "has NUL bytes"),
            ("Latin-1", "Lea Histlätin", "blob"), ("binary (NUL bytes)", "Max Histbinary", "has NUL bytes"),
            ("uncommitted (staged only)", "Nia Histstaged", "(in no folder listing)"),
            ("a dangling blob", "Oda Histdangling", "(in no folder listing)"),
            ("stash", "Pat Histstash", "blob"),
            ("a commit message only in the reflog", "Quin Histreset", "commit"),
            ("a file name", "Rex Histname", "holds the name rex-histname.md"),
            ("an old file name after a rename", "Sam Histold", "holds the name sam-histold.md"),
            ("plain", "Tia Histplain", "blob"),
        ] + [(shape, subject, "blob") for shape, _, _, subject in self.ESCAPED_ROWS]
        now = self.find("--all", *[row[1] for row in table])
        self.assertIn("In Permanence's files: no matches.", now)
        self.assertNotIn("File names that match", now)
        missed = []
        for shape, subject, shows in table:
            out = self.find("--history", "--all", subject)
            if shows not in self.section(out, "In git history:"):
                missed.append((shape, out))
        self.assertEqual(missed, [])
        self.assertIn(".git/logs/HEAD", self.find("--history", "Quin Histreset"))

    def test_the_pre_check_never_loses_a_match(self):
        """The pre-check runs the full pattern only around a short piece of the subject. This compares
        both ways over every shape here, history too: the output must be the same."""
        self.write("acme/shop/PROJECT.md", "# p\n")
        greek, cjk = "Ζωή Ξενάκη", "王小明"
        files = {
            "greek.md": ("Met %s today.\n" % greek).encode(),
            "greek-upper.md": ("%s\n" % greek.upper()).encode(),
            "greek-nfd.md": unicodedata.normalize("NFD", greek).encode(),
            "greek16be.txt": ("x %s y" % greek).encode("utf-16-be"),  # no byte-order mark
            "cjk.md": ("Call %s now.\n" % cjk).encode(),
            "cjk16.txt": cjk.encode("utf-16-le"),
            "far.md": b"Met Bea" + b" \n" * 300 + b"Broken, after a long gap.\n",
            "far2.md": b"Broken" + b" \n" * 300 + b"Bea, the piece first.\n",
            "jo.md": b"join major Jo\n\nQx jojo Jo  Qx\n" * 50,
            "edge.md": b"\0Ann\0 xAnn Ann_ (ANN)\n",
        }
        for name, data in files.items():
            (self.perma / "acme/shop" / name).write_bytes(data)
        self.commit("add")
        for name in files:
            (self.perma / "acme/shop" / name).unlink()
        self.commit("remove " + greek)
        self.write("acme/shop/LOG.md", "Still here: %s, %s, Bea\n\n\nBroken, Jo Qx, Ann.\n" % (greek, cjk))
        subjects = ["--history", "--all", greek, cjk, "Bea Broken", "Broken Bea", "Jo Qx", "Ann"]
        fast = self.find(*subjects)
        full = self.find(*subjects, env=dict(self.env, PERMA_FIND_NO_PRECHECK="1"))
        self.assertEqual(fast, full)
        self.assertIn("acme/shop/LOG.md: 5 matches", fast)
        history = self.section(fast, "In git history:")
        self.assertEqual(history.count("blob "), len(files), history)
        self.assertIn("commit ", history)  # the commit message names the Greek subject

    def test_word_edges_on_raw_bytes_both_ways(self):
        """A word edge is anything but an ASCII letter or digit ("_" and non-ASCII letters included)."""
        self.write("acme/shop/PROJECT.md", "# p\n")
        lines = ["Al_x", "caféAl", "(Al)", "also", "Al2", "xAl"]
        self.write("acme/shop/LOG.md", "\n".join(lines) + "\n")
        (self.perma / "acme/shop/wide.txt").write_bytes("\n".join(lines).encode("utf-16"))
        self.commit()
        out = self.find("--all", "Al")
        for rel in ("acme/shop/LOG.md", "acme/shop/wide.txt"):
            self.assertIn("%s: 3 matches\n      1  Al_x\n      2  caféAl\n      3  (Al)\n" % rel, out)
        self.assertIn("acme/shop/LOG.md: 6 matches", self.find("--partial", "Al"))
        self.assertIn("In Permanence's files: no matches.", self.find("Al Al2"))

    def test_named_not_searched_and_the_ledger(self):
        self.write(".gitignore", "__pycache__/\n")
        self.write("acme/shop/PROJECT.md", "# p\n")
        (self.perma / "acme/shop/scan.pdf").write_bytes(b"%PDF-1.4 Una Packed\n")
        (self.perma / "acme/shop/notes.gz").write_bytes(gzip.compress(b"Una Packed"))
        (self.perma / "acme/shop/gone.md").symlink_to(self.base / "missing.md")
        self.commit()
        self.write("runtime/__pycache__/x.pyc", "Una Packed\n")
        self.write("runtime/__pycache__/y.pyc", "\n")
        out = self.find("Una Packed")
        self.assertIn("acme/shop/scan.pdf: 1 match", out)  # its raw bytes are searched
        # v1.17.1: the heading counts the 2 items not searched, and the 2 binary files (searched) apart
        self.assertIn("Named, not searched: 2; searched and also named: 2\n"
                      "  Binary files (raw bytes searched; compressed content not seen): 2\n"
                      "    acme/shop/notes.gz\n    acme/shop/scan.pdf\n"
                      "  Git stores and .git folders, not searched (add --history): 1\n    ", out)
        self.assertIn("  Links to nothing: 1\n    acme/shop/gone.md → %s\n" % (self.base / "missing.md"), out)
        # v1.17.0 round 4: no cache rule; both .pyc files are searched
        self.assertIn("runtime/__pycache__/x.pyc: 1 match", out)
        self.assertIn("\nSearched: 7 files in 1 working tree (not git history); 2 items named, not searched.\n", out)
        # every entry on disk is name-matched, and every file is searched or named; the parts add up
        ledger = re.search(r"On disk \(counted by find\): (\d+) entries, every name matched; (\d+) files that are "
                           r"not folders = (\d+) searched \+ (\d+) searched and named \+ (\d+) named\.", out)
        n = [int(x) for x in ledger.groups()]
        entries = list(self.perma.rglob("*"))
        self.assertEqual((n[0], n[1], sum(n[2:]), n[2] + n[3]),
                         (len(entries), len([p for p in entries if not p.is_dir() or p.is_symlink()]), n[1], 7))
        self.assertNotIn("WARNING", out)
        self.assertRegex(self.find("--history", "Una Packed"), r"\nSearched: 7 files in 1 working tree, \d+ objects in 1 git store and ")

    def test_flags_for_the_erasure_tool(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        (self.perma / "acme/shop/scan.bin").write_bytes(b"\0Vic Flag\0")
        self.write("acme/shop/people/vic-flag.md", "x\n")
        self.write("work/inner/README.md", "x\n")
        self.nested("work/sub")
        self.git("add", "work/sub")
        self.commit()
        subprocess.run(["git", "init", "-q", str(self.perma / "work/inner")], check=True)  # inside a tracked folder
        self.nested("work/clone")  # untracked
        out = self.find("--history", "Vic Flag")
        flags = self.section(out, "For the erasure tool")
        self.assertIn("Matched files with NUL bytes (whole-file removal): 2\n    acme/shop/scan.bin\n"
                      "    Permanence: blob ", flags)
        self.assertIn("Names that match (a path rename): 2\n    acme/shop/people/vic-flag.md\n"
                      "    Permanence: tree ", flags)
        self.assertIn("Nested repositories (each has its own history): 3\n"
                      "    work/clone (an untracked repository)\n"
                      "    work/inner (a repository inside a tracked folder)\n"
                      "    work/sub (a gitlink)", flags)
        self.assertIn("in 4 working trees", out)

    def test_history_lists_are_complete_and_counted(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit("start")
        for i in range(20):
            env = dict(self.env, GIT_COMMITTER_DATE="2026-06-%02dT12:00:00" % (i + 1),
                       GIT_AUTHOR_DATE="2026-06-%02dT12:00:00" % (i + 1))
            subprocess.run(["git", "-C", str(self.perma), "commit", "-q", "--allow-empty", "-m",
                            "note %02d about Wes Count" % i], check=True, env=env)
        nested = self.perma / "work/beta"
        nested.mkdir(parents=True)
        (nested / "PROJECT.md").write_text("Met Wes Count today.\n")
        self.nested("work/beta")
        out = self.find("--history", "Wes Count")
        self.assertIn("In git history: 24 items\n  Permanence — 23 items\n", out)
        self.assertLess(out.index("note 19 about"), out.index("note 18 about"))  # newest first
        self.assertIn("    … and 8 more (--all lists them all)\n  work/beta — 1 item\n", out)
        full = self.find("--history", "--all", "Wes Count")
        self.assertNotIn("more (--all", full)
        self.assertTrue(all("note %02d about Wes Count" % i in full for i in range(20)))
        self.assertIn("    .git/COMMIT_EDITMSG: 1 match\n    .git/logs/HEAD: 20 matches\n", full)
        self.assertIn("Total: 1 match in files, 24 items in git history.", full)


    # -- fix round 1: completeness (every file on disk is searched or named) --

    def submodule(self, rel, subject):
        """A submodule at rel whose history names subject, then deinitialised: its store stays in .git/modules."""
        src = self.base / ("src-" + rel.replace("/", "-"))
        src.mkdir()
        (src / "n.md").write_text(subject + "\n")
        subprocess.run(["git", "init", "-q", str(src)], check=True)
        subprocess.run(["git", "-C", str(src), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(src), *GIT_ID, "commit", "-q", "-m", "about " + subject], check=True)
        self.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(src), rel)
        self.commit("sub")
        self.git("submodule", "deinit", "-q", "-f", rel)
        return src

    def test_completeness_every_odd_shape_is_found_or_named(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit("start")
        src = self.submodule("acme/shop/mod", "Quentin Zorbas")
        subprocess.run(["git", "clone", "-q", "--bare", str(src), str(self.perma / "acme/shop/archive.git")], check=True)
        subprocess.run(["git", "-C", str(src), "bundle", "create", "-q", str(self.perma / "acme/shop/backup.bundle"),
                        "--all"], check=True, capture_output=True)
        (self.perma / "acme/shop/blob.z").write_bytes(__import__("zlib").compress(b"Quentin Zorbas"))
        self.git("tag", "sigrun-vashti-tag")
        self.git("pack-refs", "--all")
        self.git("config", "remote.origin.url", "https://example.com/sigrun-vashti.git")
        gd = self.perma / ".git"
        (gd / "SQUASH_MSG").write_text("draft about Ulf Squash\n")
        (gd / "description").write_text("Vera Description\n")
        loose = sorted(p for p in (gd / "objects").glob("??/*"))[0]
        loose.chmod(0o644)
        loose.write_bytes(b"garbage")
        out = self.find("--history", "--all", "Quentin Zorbas", "Sigrun Vashti", "Ulf Squash", "Vera Description")
        history = self.section(out, "In git history:")
        named = self.section(out, "Named, not searched:")
        for shape, place, shows in [
                ("a bare repository", history, "acme/shop/archive.git — "),
                ("a bare repository's objects", named, "    acme/shop/archive.git/objects/"),
                ("a git bundle", named, "    acme/shop/backup.bundle"),
                ("a zlib file", named, "    acme/shop/blob.z"),
                ("a deinitialised submodule", history, ".git/modules/acme/shop/mod — "),
                (".git/config", history, ".git/config: 1 match"),
                ("a lightweight tag, packed", history, ".git/packed-refs: 1 match"),
                ("SQUASH_MSG", history, ".git/SQUASH_MSG: 1 match"),
                ("description", history, ".git/description: 1 match"),
                ("a corrupt loose object", named, "Git stores only partly read: 1\n    Permanence: ")]:
            self.assertIn(shows, place, shape)
        self.assertIn("    .git/modules/acme/shop/mod (a submodule store in .git/modules)\n", out)
        self.assertIn("    acme/shop/archive.git (a bare repository)\n", out)
        self.assertNotIn("WARNING", out)
        quiet = self.find("Quentin Zorbas")  # without --history, the git folders are one counted line
        self.assertIn("  Git stores and .git folders, not searched (add --history): 1\n", quiet)

    def test_every_file_in_a_git_folder_is_searched(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit("start")
        texts = ["MERGE_MSG", "SQUASH_MSG", "COMMIT_EDITMSG", "TAG_EDITMSG", "FETCH_HEAD", "description",
                 "info/exclude", "hooks/post-commit", "rebase-merge/message", "sequencer/todo", "objects/info/note"]
        subjects = []
        for i, rel in enumerate(texts):
            subject = "Wren Gitfile%s" % chr(ord("a") + i)
            subjects.append(subject)
            p = self.perma / ".git" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("a note on %s\n" % subject)
        out = self.find("--history", "--all", *subjects)
        missed = [rel for rel in texts if ".git/%s: 1 match" % rel not in out]
        self.assertEqual(missed, [], out)

    def test_a_file_dropped_anywhere_is_found_or_named(self):
        self.write(".gitignore", "__pycache__/\n")
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit("start")
        self.submodule("acme/shop/mod", "Someone Else")
        self.nested("work/sub")
        places = {  # where the file is dropped -> what the output shows
            ".git/stray.txt": ".git/stray.txt: 1 match",
            ".git/refs/stray": ".git/refs/stray: 1 match",
            ".git/objects/info/stray": ".git/objects/info/stray: 1 match",
            ".git/modules/acme/shop/mod/stray": "mod/stray: 1 match",
            "work/sub/.git/stray": "  work/sub — 1 item\n    .git/stray: 1 match",
            "acme/shop/mod/stray.md": "Files git does not list (raw bytes searched): 1\n    acme/shop/mod/stray.md",
        }
        for rel in places:
            (self.perma / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.perma / rel).write_text("Xan Dropped\n")
        self.write("runtime/__pycache__/stray.pyc", "Xan Dropped\n")
        out = self.find("--history", "--all", "Xan Dropped")
        self.assertEqual([rel for rel, shows in places.items() if shows not in out], [], out)
        self.assertIn("acme/shop/mod/stray.md: 1 match", out)
        self.assertIn("runtime/__pycache__/stray.pyc: 1 match", out)  # round 4: no cache rule
        self.assertNotIn("WARNING", out)

    def test_json_escapes_are_matched(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("_meta/events.jsonl", '{"note": "Zo\\u00eb Esc"}\n{"note": "ZO\\u00CB ESC"}\n')
        self.commit()
        self.assertIn("_meta/events.jsonl: 2 matches", self.find("Zo\u00eb Esc"))


    # -- fix round 2: an independent disk count, and one step for every file --

    def test_the_disk_count_is_checked_by_find_and_can_warn(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit()
        out = self.find("Nobody")
        self.assertIn("On disk (counted by find): ", out)
        self.assertNotIn("WARNING", out)
        # a stand-in `find` that hides one real file and reports one that is not there: both must warn
        stub = self.base / "bin"
        stub.mkdir()
        (stub / "find").write_text("#!/bin/sh\n%s \"$@\" | tr '\\0' '\\n' | grep -v '/acme/shop/PROJECT.md$' "
                                   "| tr '\\n' '\\0'\nprintf '%%s\\0' \"$PERMA_DIR/acme/ghost.md\"\n" % shutil.which("find"))
        (stub / "find").chmod(0o755)
        out = self.find("Nobody", env=dict(self.env, PATH="%s:%s" % (stub, self.env["PATH"])))
        self.assertIn("WARNING: 1 file on disk, but neither searched nor named: acme/ghost.md\n", out)
        self.assertIn("WARNING: 1 file searched or named, but find does not see it on disk: acme/shop/PROJECT.md\n", out)
        self.assertIn("WARNING: 1 entry on disk, but its name was not matched: acme/ghost.md\n", out)
        self.assertIn("WARNING: 1 entry name matched, but find does not see it on disk: acme/shop/PROJECT.md\n", out)
        if os.geteuid() != 0:  # root reads any folder
            locked = self.perma / "acme/locked"
            locked.mkdir()
            (locked / "s.md").write_text("Zed Quorra\n")
            locked.chmod(0)
            try:
                out = self.find("Zed Quorra")
            finally:
                locked.chmod(0o755)
            self.assertIn("  Folders that could not be read or entered (find does not count the files inside): 1\n    acme/locked\n", out)
            self.assertIn("Not readable: 1 folder (the entries inside are neither searched nor named): acme/locked\n",
                          out)

    def test_every_file_in_a_git_folder_goes_through_the_one_step(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit()
        gd = self.perma / ".git"
        (gd / "objects/ab").mkdir(parents=True, exist_ok=True)
        (gd / "objects/ab/tmp_obj_x").write_bytes(__import__("zlib").compress(b"Zed Quorra in tmp"))
        (gd / "objects/pack/old-copy.pack").write_bytes(b"PACK\0\0\0\2 Zed Quorra")  # no .idx
        (gd / "blob.bin").write_bytes(b"\0Zed Quorra\0")
        outside = self.base / "o.txt"
        outside.write_text("Zed Quorra\n")
        (gd / "outlink").symlink_to(outside)
        os.symlink("/nonexistent/zed-quorra", gd / "deadlink")
        os.mkfifo(gd / "fifo")
        p = subprocess.run(["bash", str(FIND), "--history", "--all", "Zed Quorra"], capture_output=True, text=True,
                           env=self.env, timeout=120)  # a FIFO that is opened would hang here
        out = p.stdout
        named = self.section(out, "Named, not searched:")
        self.assertIn("    .git/blob.bin\n    .git/index\n    .git/objects/ab/tmp_obj_x\n    .git/objects/pack/old-copy.pack\n",
                      named)  # .git/index holds NUL bytes, so it is binary too
        self.assertIn("  Links that lead outside Permanence: 1\n    .git/outlink → %s\n" % outside, named)
        self.assertIn("  Links to nothing: 1\n    .git/deadlink → /nonexistent/zed-quorra\n", named)
        self.assertIn("  Not regular files (FIFOs, sockets, devices), never opened: 1\n    .git/fifo", named)
        history = self.section(out, "In git history:")
        self.assertIn(".git/blob.bin: 1 match", history)
        self.assertIn(".git/objects/pack/old-copy.pack: 1 match", history)
        self.assertNotIn("outlink", history)  # never followed
        self.assertIn("    .git/deadlink → /nonexistent/zed-quorra", self.section(out, "File names that match:"))
        self.assertNotIn("WARNING", out)

    def test_a_worktree_inside_permanence_is_a_nested_repository(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit()
        self.git("worktree", "add", "-q", str(self.perma / "wt"))
        out = self.find("--history", "Nobody")
        self.assertIn("    wt (a worktree; its store is .git)", self.section(out, "For the erasure tool"))
        self.assertNotIn("outside Permanence", out)
        self.assertRegex(out, r"Searched: \d+ files in 2 working trees, ")


    # -- fix round 3 --

    def run_with_timeout(self, *args):
        p = subprocess.run(["bash", str(FIND), *args], capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        return p.stdout

    def test_people_reads_a_link_inside_and_names_one_outside(self):
        self.write("acme/PROJECT.md", "# p\n")
        self.write("shared/acme-people.md", "# PEOPLE\n\n## Zed Quorra — fitter\n")
        os.symlink("../shared/acme-people.md", self.perma / "acme/PEOPLE.md")
        self.write("beta/PROJECT.md", "# p\n")
        outside = self.base / "outside-people.md"
        outside.write_text("## Out Side — x\n")
        (self.perma / "beta/PEOPLE.md").symlink_to(outside)
        self.commit()
        out = self.find("--people")
        self.assertIn("  acme · PEOPLE.md:3 · Zed Quorra — fitter\n", out)
        self.assertIn("PEOPLE.md files named, not read: 1\n  beta/PEOPLE.md → %s (leads outside Permanence)" % outside, out)
        self.assertNotIn("Out Side", out)

    def test_a_fifo_among_a_stores_objects_is_named_and_never_opened(self):
        self.write("acme/PROJECT.md", "Zed Quorra\n")
        self.commit()
        (self.perma / ".git/objects/ab").mkdir(exist_ok=True)
        os.mkfifo(self.perma / ".git/objects/ab" / ("c" * 38))
        out = self.run_with_timeout("--history", "Zed Quorra")  # git cat-file would block on the FIFO
        self.assertIn("  Not regular files (FIFOs, sockets, devices), never opened: 1\n    .git/objects/ab/" + "c" * 38, out)
        self.assertIn("  Git stores not read: something other than a regular file sits among the objects: 1\n"
                      "    Permanence\n", out)
        self.assertNotIn("WARNING", out)

    def test_a_loose_object_git_cannot_read_is_searched_as_bytes(self):
        self.write("acme/PROJECT.md", "# p\n")
        self.commit()
        (self.perma / ".git/objects/ab").mkdir(exist_ok=True)
        (self.perma / ".git/objects/ab" / ("d" * 38)).write_text("Zed Quorra\n")  # not zlib: git cannot read it
        out = self.find("--history", "Zed Quorra")
        self.assertIn("    .git/objects/ab/%s: 1 match" % ("d" * 38), self.section(out, "In git history:"))
        self.assertIn("  Git stores only partly read: 1\n    Permanence: ab%s missing" % ("d" * 38), out)

    @unittest.skipIf(os.geteuid() == 0, "root enters any folder")
    def test_a_folder_that_can_be_listed_but_not_entered_is_named(self):
        self.write("acme/PROJECT.md", "# p\n")
        self.commit()
        folder = self.perma / "acme/rfolder"
        folder.mkdir()
        (folder / "s.md").write_text("Zed Quorra\n")
        folder.chmod(0o444)
        try:
            out = self.find("Zed Quorra")
        finally:
            folder.chmod(0o755)
        self.assertIn("  Folders that could not be read or entered (find does not count the files inside): 1\n"
                      "    acme/rfolder\n", out)
        self.assertIn("Not readable: 1 folder (the entries inside are neither searched nor named): acme/rfolder\n",
                      out)


    # -- fix round 4: every entry on disk is listed once, name-matched, and searched or named --

    def outcome(self, out, slot, path):
        """True when the exact path shows the outcome its slot predicts. A name: the path is a line of
        its own under "File names that match" and in the erasure tool's rename list. Content: a match
        line for that exact path (working tree, ignored files or git history)."""
        if slot == "name":
            if "\nFile names that match:" not in out or "For the erasure tool" not in out:
                return False
            line = "\n    %s\n" % path
            return (line in self.section(out, "File names that match:") + "\n"
                    and line in self.section(out, "  Names that match (a path rename):") + "\n")
        return re.search(r"^ +%s: \d+ match" % re.escape(path), out, re.M) is not None

    def test_gate_every_entry_is_listed_matched_and_searched(self):
        """The 12 shapes of the exceptions inventory (rows 1-10 here; 11-12 are the mutation runs) and
        the PR review's 4 reproductions. Each row has its own made-up subject, in a name or in content."""
        p = self.perma
        self.write(".gitignore", "__pycache__/\nruntime/search/\n.DS_Store\n*.lock\n")
        self.write("acme/PROJECT.md", "# p\n")
        self.commit("start")
        self.git("branch", "xia-branch")
        rows = [  # (row, subject, slot, exact path)
            ("1 a note in __pycache__/", "Una Hidden", "content", "notes/__pycache__/memo.md"),
            ("2 an ignored runtime/search/.index/ file", "Nia Index", "content", "runtime/search/.index/chunks.json"),
            ("3 an ignored UTF-16BE .DS_Store", "Yul Dsbe", "content", "acme/.DS_Store"),
            ("3 an ignored x.lock", "Ray Lockign", "content", "acme/x.lock"),
            ("4 a folder holding only a .DS_Store", "Qiu Onlyds", "name", "acme/qiu-onlyds"),
            ("5 lone/.git/memo.lock", "Kit Broken", "content", "lone/.git/memo.lock"),
            ("6 an empty folder", "Pim Emptydir", "name", "acme/pim-emptydir"),
            ("6 an empty folder in .git/refs/tags/", "Lia Tagdir", "name", ".git/refs/tags/lia-tagdir"),
            ("8 a branch name", "Xia Branch", "name", ".git/refs/heads/xia-branch"),
            ("9 a link in .git/refs/heads/", "Mo Link", "name", ".git/refs/heads/mo-link"),
            ("PR 1 .DS_Store", "Yan Dsstore", "content", "beta/.DS_Store"),
            ("PR 2 an ignored .lock", "Rae Lockfile", "content", "beta/app.lock"),
            ("PR 3 an empty folder", "Pia Filename", "name", "beta/pia-filename"),
            ("PR 4 a folder holding only a .DS_Store", "Quin Folder", "name", "beta/quin-folder"),
        ]
        self.write("notes/__pycache__/memo.md", "Una Hidden\n")
        self.write("runtime/search/.index/chunks.json", '{"t": "Nia Index"}\n')
        (p / "acme/.DS_Store").write_bytes("Bud1 Yul Dsbe".encode("utf-16-be"))
        self.write("acme/x.lock", "Ray Lockign\n")
        (p / "acme/qiu-onlyds").mkdir()
        (p / "acme/qiu-onlyds/.DS_Store").write_bytes(b"\0\0\0\1Bud1")
        self.write("lone/.git/memo.lock", "Kit Broken\n")
        (p / "acme/pim-emptydir").mkdir()
        (p / ".git/refs/tags/lia-tagdir").mkdir(parents=True)
        os.symlink("../../HEAD", p / ".git/refs/heads/mo-link")
        (p / "beta").mkdir()
        (p / "beta/.DS_Store").write_bytes("Yan Dsstore".encode("utf-16-be"))
        self.write("beta/app.lock", "Rae Lockfile\n")
        (p / "beta/pia-filename").mkdir()
        (p / "beta/quin-folder").mkdir()
        (p / "beta/quin-folder/.DS_Store").write_bytes(b"\0\0\0\1Bud1")
        if os.geteuid() != 0:  # root enters any folder
            rows.append(("7 an unreadable folder", "Vic Locked", "name", "acme/vic-locked"))
            (p / "acme/vic-locked").mkdir()
            (p / "acme/vic-locked").chmod(0)
        failed = []
        try:
            for opts in ((), ("--history",)):
                out = self.find(*opts, "--all", *[r[1] for r in rows])
                failed += ["%s %s" % (opts, r[0]) for r in rows if not self.outcome(out, r[2], r[3])]
                if "WARNING" in out:
                    failed.append("%s WARNING: %s" % (opts, out[out.index("WARNING"):]))
        finally:
            if (p / "acme/vic-locked").exists():
                (p / "acme/vic-locked").chmod(0o755)
        self.assertEqual(failed, [], "rows that fail: %s" % failed)
        if os.geteuid() != 0:
            self.assertIn("\nNot readable: 1 folder (the entries inside are neither searched nor named): "
                          "acme/vic-locked\n", out)

    def test_gate_two_names_that_differ_only_in_unicode_form(self):
        """Row 10: two files whose names differ only NFC/NFD are two entries, each searched."""
        a, b = unicodedata.normalize("NFC", "acme/rené.md"), unicodedata.normalize("NFD", "acme/rené.md")
        self.write("acme/PROJECT.md", "# p\n")
        self.commit()
        self.write(a, "Ona Composed\n")
        try:
            self.write(b, "Ola Decomposed\n")
        except OSError:
            self.skipTest("this file system cannot write the decomposed name")
        if len({unicodedata.normalize("NFC", n) for n in os.listdir(self.perma / "acme")} ^ set(os.listdir(self.perma / "acme"))) == 0 \
                or (self.perma / a).read_text() == (self.perma / b).read_text():
            self.skipTest("this file system keeps one name for both forms")
        out = self.find("--all", "Ona Composed", "Ola Decomposed")
        self.assertTrue(self.outcome(out, "content", a), out)
        self.assertTrue(self.outcome(out, "content", b), out)
        self.assertNotIn("WARNING", out)

    def test_people_decodes_each_line_on_its_own(self):
        """P2: one Latin-1 line does not garble the UTF-8 lines or lose a role."""
        self.write("acme/PROJECT.md", "# p\n")
        (self.perma / "acme/PEOPLE.md").write_bytes("## Zoë Quill — lead\n".encode() + "## Renée Old\n".encode("cp1252"))
        self.commit()
        out = self.find("--people")
        self.assertIn("  acme · PEOPLE.md:1 · Zoë Quill — lead\n  acme · PEOPLE.md:2 · Renée Old\n", out)

    def test_a_lone_cr_ends_a_line(self):
        """P3-1: CR-only line ends count as line breaks for line numbers and snippets, as in 61e1b9e."""
        self.write("acme/PROJECT.md", "# p\n")
        (self.perma / "acme/old.txt").write_bytes(b"one\rtwo\rMet Ada Crline here\rfour\r")
        (self.perma / "acme/wide.txt").write_bytes("one\rtwo\rMet Ada Crline here\r".encode("utf-16"))
        self.commit()
        out = self.find("Ada Crline")
        self.assertIn("acme/old.txt: 1 match\n      3  Met Ada Crline here\n", out)
        self.assertIn("acme/wide.txt: 1 match\n      3  Met Ada Crline here\n", out)

    def test_a_pack_git_cannot_fully_read_is_searched_as_bytes(self):
        """Row 18: a pack git could not fully read also goes through the one step, as raw bytes."""
        self.write("acme/PROJECT.md", "# p\n" * 50)
        self.commit()
        self.git("gc", "-q")
        pack = next((self.perma / ".git/objects/pack").glob("pack-*.pack"))
        data = bytearray(pack.read_bytes())
        data[40:56] = b" Zed Quorra 1234"  # inside the first object's compressed data: git cannot read it
        pack.chmod(0o644)
        pack.write_bytes(bytes(data))
        out = self.find("--history", "Zed Quorra")
        self.assertIn("  Git stores only partly read: 1\n", out)
        rel = pack.relative_to(self.perma).as_posix()
        self.assertIn("    %s: 1 match" % rel, self.section(out, "In git history:"))

    KINDS = ("file", "empty folder", "folder of folders", "link inside", "link outside", "broken link", "FIFO",
             "unreadable folder", "unreadable file", "nested repo", "bare repo", "file in .git", "branch",
             ".DS_Store", "x.lock", "__pycache__/", "compressed")
    NAMED_ONLY = {"FIFO": "  Not regular files (FIFOs, sockets, devices), never opened:",
                  "unreadable file": "  Files that could not be read:",
                  "compressed": "  Binary files (raw bytes searched; compressed content not seen):"}

    def plant(self, rng, seed, log):
        """One random tree. Returns [(kind, slot, subject, exact path)]: each subject is planted once, in
        one entry's name or in one file's content."""
        import gzip as gz
        p, out, made = self.perma, [], []
        root = os.geteuid() == 0
        count = iter(range(10 ** 6))

        def subject():
            i = next(count)
            tag = chr(97 + i // 26 % 26) + chr(97 + i % 26)
            return "Rq%s Wv%s%s" % (tag, tag, "é" if rng.random() < 0.3 else "")

        def form(s):
            return unicodedata.normalize(rng.choice(("NFC", "NFD")), s)

        def as_name(s):
            return form(s.lower().replace(" ", rng.choice((" ", "-", "_", "."))))

        def parent():
            return rng.choice(("", "acme/", "acme/deep/er/", ".hidden/", "two words/", "-dash/", self.cafe))

        def free(rel):
            forms = {unicodedata.normalize(f, rel) for f in ("NFC", "NFD")} | {rel}
            if any(os.path.lexists(p / f) for f in forms):
                log.append("seed %d: skipped %r (exists in another Unicode form)" % (seed, rel))
                return False
            (p / rel).parent.mkdir(parents=True, exist_ok=True)
            return True

        def content(s):
            eol = rng.choice(("\n", "\r", "\r\n"))
            text = "first line%sa note on %s here%slast" % (eol, s, eol)
            enc = rng.choice(("utf-8", "cp1252", "utf-16-le", "utf-16-be", "bom-le", "bom-be", "json"))
            if enc == "json":
                return __import__("json").dumps({"note": text}).encode()
            if enc.startswith("bom"):
                return (b"\xff\xfe" + text.encode("utf-16-le")) if enc == "bom-le" else (b"\xfe\xff" + text.encode("utf-16-be"))
            return text.encode(enc)

        def leaf():
            return form(rng.choice(("", ".", "-", "two words ", "é-")))

        def add(kind, slot, s, rel):
            out.append((kind, slot, s, rel))

        self.cafe = form("café/")
        self.write(".gitignore", "__pycache__/\n.DS_Store\n*.lock\n")
        self.write("acme/PROJECT.md", "# p\n")
        self.commit("start")
        kinds = list(self.KINDS) + ["file"] * 10
        rng.shuffle(kinds)
        for kind in kinds:
            s = subject()
            if kind == "file":
                if rng.random() < 0.5:
                    rel = parent() + leaf() + "n%d.md" % next(count)
                    if free(rel):
                        (p / rel).write_bytes(content(s))
                        add(kind, "content", s, rel)
                else:
                    rel = parent() + leaf() + as_name(s) + ".md"
                    if free(rel):
                        (p / rel).write_bytes(b"nothing\n")
                        add(kind, "name", s, rel)
            elif kind in ("empty folder", "folder of folders"):
                rel = parent() + leaf() + as_name(s)
                if free(rel):
                    (p / rel).mkdir()
                    if kind == "folder of folders":
                        (p / rel / "sub" / "deeper").mkdir(parents=True)
                        (p / rel / "sub" / "x.md").write_text("x\n")
                    add(kind, "name", s, rel)
            elif kind in ("link inside", "link outside", "broken link"):
                rel = parent() + as_name(s) + ".md"
                target = {"link inside": p / "acme/PROJECT.md", "link outside": self.base / "outside.md",
                          "broken link": self.base / "nowhere.md"}[kind]
                (self.base / "outside.md").write_text("x\n")
                if free(rel):
                    os.symlink(target, p / rel)
                    add(kind, "name", s, rel)
            elif kind == "FIFO":
                rel = parent() + as_name(s)
                if free(rel):
                    os.mkfifo(p / rel)
                    add(kind, "name", s, rel)
                    add(kind, "named", s, rel)
            elif kind == "unreadable folder":
                rel = parent() + as_name(s)
                if not root and free(rel):
                    s2 = subject()
                    (p / rel).mkdir()
                    (p / rel / "inside.md").write_text("a note on %s\n" % s2)
                    made.append(p / rel)
                    add(kind, "name", s, rel)
                    add(kind, "inside an unreadable folder", s2, rel)
            elif kind == "unreadable file":
                rel = parent() + "locked%d.md" % next(count)
                if not root and free(rel):
                    (p / rel).write_bytes(content(s))
                    made.append(p / rel)
                    add(kind, "named", s, rel)
            elif kind == "nested repo":
                rel = "nest%d/notes.md" % next(count)
                if free(rel):
                    (p / rel).write_bytes(content(s))
                    self.nested(os.path.dirname(rel), commit=rng.random() < 0.5)
                    add(kind, "content", s, rel)
            elif kind == "bare repo":
                rel = parent() + as_name(s) + ".git"
                if free(rel):
                    subprocess.run(["git", "init", "-q", "--bare", str(p / rel)], check=True)
                    s2 = subject()
                    (p / rel / "description").write_bytes(content(s2))
                    add(kind, "name", s, rel)
                    add(kind, "content", s2, rel + "/description")
            elif kind == "file in .git":
                rel = ".git/n%d.txt" % next(count)
                (p / rel).write_bytes(content(s))
                add(kind, "git content", s, rel)
            elif kind == "branch":
                name = s.lower().replace(" ", "-").replace("é", "e")
                s = name.replace("-", " ")
                self.git("branch", name)
                add(kind, "name", s, ".git/refs/heads/" + name)
            elif kind == ".DS_Store":
                rel = parent() + "box%d/.DS_Store" % next(count)
                if free(rel):
                    (p / rel).write_bytes(b"\0\0\0\1Bud1" + s.encode("utf-16-be"))
                    add(kind, "content", s, rel)
            elif kind == "x.lock":
                rel = parent() + leaf() + "x%d.lock" % next(count)
                if free(rel):
                    (p / rel).write_bytes(content(s))
                    add(kind, "content", s, rel)
            elif kind == "__pycache__/":
                rel = parent() + "__pycache__/memo%d.md" % next(count)
                if free(rel):
                    (p / rel).write_bytes(content(s))
                    add(kind, "content", s, rel)
            elif kind == "compressed":
                rel = parent() + "pack%d.gz" % next(count)
                if free(rel):
                    (p / rel).write_bytes(gz.compress(("a note on %s" % s).encode()))
                    add(kind, "named", s, rel)
        twin = "acme/twin-é.md"  # two names that differ only in Unicode form: planted where the disk keeps both
        a, b = unicodedata.normalize("NFC", twin), unicodedata.normalize("NFD", twin)
        s, s2 = subject(), subject()
        (p / a).write_text("a note on %s\n" % s)
        add("NFC/NFD twin", "content", s, a)
        # v1.17.1: exact bytes. free() also looks for the other Unicode form, which here is a itself, so
        # the twin was never planted. Where the file system keeps both forms, b is not there yet.
        if not os.path.lexists(p / b):
            (p / b).write_text("a note on %s\n" % s2)
            add("NFC/NFD twin", "content", s2, b)
        else:
            log.append("seed %d: skipped the NFC/NFD twin (this file system keeps one name for both forms)" % seed)
        return out, made

    def keeps_both_forms(self):
        """True if this file system keeps two names that differ only in Unicode form as two entries."""
        d = self.base / "form-probe"
        d.mkdir(exist_ok=True)
        for f in ("NFC", "NFD"):
            (d / unicodedata.normalize(f, "é")).write_text(f)
        return len(os.listdir(d)) == 2

    def test_random_trees_every_entry_is_found_or_named(self):
        """D: random trees of every kind of entry, names and encodings. Each planted subject is unique to
        one entry and one slot; the expected outcome follows from the entry's kind."""
        import random
        failures, kinds, log = [], set(), []
        for seed in (11, 23, 47):
            self.make_perma(self.base / ("seed%d" % seed) / "permanence")
            planted, made = self.plant(random.Random(seed), seed, log)
            kinds |= {k for k, *_ in planted}
            if self.keeps_both_forms():  # both twins are planted, and each must be found
                self.assertEqual(len([k for k, *_ in planted if k == "NFC/NFD twin"]), 2, "seed %d" % seed)
            for m in made:
                m.chmod(0)
            try:
                for opts in ((), ("--history",)):
                    code, out, err = self.run_script(FIND, *opts, "--all", *[s for _, _, s, _ in planted])
                    if (code, err) != (0, ""):
                        failures.append((seed, opts, "exit %d" % code, err))
                    if "WARNING" in out:
                        failures.append((seed, opts, "no WARNING", out[out.index("WARNING"):]))
                    for kind, slot, s, rel in planted:
                        if slot == "git content" and not opts:
                            ok = (re.search(r"^ +%s: \d+ match" % re.escape(rel), out, re.M) is None
                                  and "  Git stores and .git folders, not searched (add --history): 1\n" in out)
                            want = "named on the counted git line, not opened"
                        elif slot == "git content":
                            ok, want = self.outcome(out, "content", rel), "a match line for this path in git history"
                        elif slot == "named":
                            ok = ("\n    %s\n" % rel) in (self.section(out, self.NAMED_ONLY[kind]) + "\n")
                            want = "named under %r" % self.NAMED_ONLY[kind].strip()
                        elif slot == "inside an unreadable folder":
                            ok = ("Not readable: " in out and rel in out.split("Not readable: ")[1].split("\n")[0]
                                  and rel + "/inside.md" not in out)
                            want = "the folder on the Not readable line; nothing inside matched"
                        else:
                            ok = self.outcome(out, slot, rel)
                            want = "a name match for this path" if slot == "name" else "a match line for this path"
                        if not ok:
                            failures.append((seed, opts, kind, rel, s, want))
            finally:
                for m in made:
                    m.chmod(0o755)
        for line in log:
            print(line)
        expect = set(self.KINDS) | {"NFC/NFD twin"}
        if os.geteuid() == 0:
            expect -= {"unreadable folder", "unreadable file"}
        self.assertEqual(expect - kinds, set(), "kinds never generated")
        self.assertEqual(failures, [], "\n".join(map(str, failures)))

    # -- v1.17.1 --

    def test_escaped_forms_are_found_with_and_without_the_pre_check(self):
        """The new joins add bytes the pre-check's windows must widen over; both ways give the same output."""
        self.write("acme/PROJECT.md", "# p\n")
        for _, rel, data, _ in self.ESCAPED_ROWS:
            (self.perma / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.perma / rel).write_bytes(data * 3)
        self.commit("add")
        subjects = ["--history", "--all", *[row[3] for row in self.ESCAPED_ROWS]]
        fast = self.find(*subjects)
        self.assertEqual(fast, self.find(*subjects, env=dict(self.env, PERMA_FIND_NO_PRECHECK="1")))
        missed = [rel for _, rel, _, _ in self.ESCAPED_ROWS if "    %s: 3 matches\n" % rel not in fast]
        self.assertEqual(missed, [], fast)

    # -- v1.17.2 --

    def test_every_joiner_in_a_long_run_is_found_with_and_without_the_pre_check(self):
        """Every joiner the rule names, 12 in a row between the two words, in each encoding, and runs
        that mix escaped line breaks with a dash. The pre-check's windows must step over every one."""
        joiners = sorted({c for c in map(chr, range(0x110000)) if not 0xD800 <= ord(c) < 0xE000
                          and (c.isspace() or unicodedata.category(c).startswith("P"))}
                         | {chr(i) for i in range(32, 127) if not chr(i).isalnum()})
        self.write("acme/PROJECT.md", "# p\n")
        expect = {}
        for enc in ("utf-8", "cp1252", "utf-16-le", "utf-16-be"):
            lines = []
            for c in joiners + ["\\\\n–\\n", "\\n—\\\\\\\\n"]:
                line = "x Wyn" + (c * 12 if len(c) == 1 else c) + "Escrun x\n"
                try:
                    lines.append(line.encode(enc))
                except UnicodeEncodeError:
                    continue
            rel = "acme/run/%s.txt" % enc
            (self.perma / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.perma / rel).write_bytes(b"".join(lines))
            expect[rel] = len(lines)
        self.commit("add")
        fast = self.find("--all", "Wyn Escrun")
        self.assertEqual(fast, self.find("--all", "Wyn Escrun", env=dict(self.env, PERMA_FIND_NO_PRECHECK="1")))
        for rel, n in expect.items():
            self.assertIn("    %s: %d matches\n" % (rel, n), fast)

    def test_long_backslash_runs_finish_quickly(self):
        """A run of backslashes can be read one way only. v1.17.2's first build split it in exponentially
        many ways when the second word did not follow: 21 s on one 63-byte line, doubling per group."""
        self.write("acme/PROJECT.md", "# p\n")
        group = b"\\\\\\\\n"
        # the first word is the longer one, so the pre-check lets the file through to the full match
        self.write("acme/t/miss.jsonl", (b'{"t": "Escslowyan' + group * 40 + b'end"}\n').decode())
        self.write("acme/t/hit.jsonl", (b'{"t": "Escslowyan' + group * 40 + b'Bo"}\n').decode())
        self.commit("add")
        try:
            p = subprocess.run(["bash", str(FIND), "--all", "Escslowyan Bo"], capture_output=True, text=True,
                               env=self.env, input="", timeout=30)
        except subprocess.TimeoutExpired:
            self.fail("a backslash run made the matcher backtrack: over 30 s")
        out = p.stdout
        self.assertIn("    acme/t/hit.jsonl: 1 match\n", out)
        self.assertNotIn("miss.jsonl", out)

    def test_a_backslash_that_starts_a_json_escape_does_not_join(self):
        """A backslash on its own joins two words, but not where it starts a JSON escape: in "Bo\\tom" the
        escape's letter is not the first letter of a second word (v1.17.2 PR review). A backslash before a
        capital letter, or before another backslash (JSON inside JSON), still joins."""
        self.write("acme/PROJECT.md", "# p\n")
        rows = [  # (file, text, subject, matches)
            ("acme/bs/tab.jsonl", '{"t": "Escbo\\tescom"}\n', "Escbo Tescom", 0),
            ("acme/bs/nl.jsonl", '{"t": "Escsam\\nescancy"}\n', "Escsam Nescancy", 0),
            ("acme/bs/bsp.jsonl", '{"t": "Escbe\\bescom"}\n', "Escbe Bescom", 0),
            ("acme/bs/uni.jsonl", '{"t": "Escfu\\u0041esc"}\n', "Escfu U0041esc", 0),
            ("acme/bs/path.txt", "C:\\Escwin\\Nescpath\n", "Escwin Nescpath", 1),
            ("acme/bs/nested.jsonl", '{"t": "Escnest\\\\nNescjson"}\n', "Escnest Nescjson", 1),
        ]
        for rel, text, _, _ in rows:
            self.write(rel, text)
        self.commit("add")
        for rel, _, subject, n in rows:
            out = self.find("--all", subject)
            if n:
                self.assertIn("    %s: 1 match\n" % rel, out)
            else:
                self.assertNotIn(rel, out)

    def test_terms_on_standard_input(self):
        """With "-", the terms are read one per line from standard input, so they stay out of shell
        history. Blank lines are skipped. Terms on the command line still win."""
        self.write("acme/PROJECT.md", "# p\n")
        self.write("acme/LOG.md", "Met Yara Stdin.\n")
        self.commit()
        code, out, err = self.run_script(FIND, "-", input="Yara Stdin\n\n  \nWes Nobody\n")
        self.assertEqual((code, err), (0, ""))
        self.assertIn('perma-find: "Yara Stdin", "Wes Nobody"\n', out)
        self.assertIn("acme/LOG.md: 1 match", out)
        code, out, err = self.run_script(FIND, "--history", "-", input="Yara Stdin\n")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("acme/LOG.md: 1 match", out)
        self.assertIn("In git history: 1 item", out)
        code, out, err = self.run_script(FIND, "Wes Nobody", input="Yara Stdin\n")
        self.assertIn('perma-find: "Wes Nobody"\n', out)
        self.assertIn("In Permanence's files: no matches.", out)
        # With "-", terms from standard input add to the command-line terms; none is dropped.
        code, out, err = self.run_script(FIND, "Wes Nobody", "-", input="Yara Stdin\nWes Nobody\n")
        self.assertEqual((code, err), (0, ""))
        self.assertIn('perma-find: "Wes Nobody", "Yara Stdin"\n', out)
        self.assertIn("acme/LOG.md: 1 match", out)
        # A term that is not valid UTF-8 would match nothing: it stops the run instead.
        p = subprocess.run(["bash", str(FIND), "-"], input=b"Yara \xff\n", capture_output=True, env=self.env)
        self.assertEqual(p.returncode, 2)
        self.assertIn(b"not valid UTF-8", p.stderr)
        p = subprocess.run(["bash", "-c", 'exec <&-; bash "$0" "Yara Stdin"', str(FIND)], capture_output=True,
                           text=True, env=self.env)  # a closed standard input: terms on the command line work
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertIn("acme/LOG.md: 1 match", p.stdout)

    def test_no_terms_never_waits_on_an_open_standard_input(self):
        """With no subject, no "-" and no terminal, it prints the usage line and exits 2 at once, even when
        standard input is a pipe that stays open (ssh, a script's loop, a program's child process).
        An empty term is no term."""
        self.write("acme/PROJECT.md", "# p\n")
        self.commit()
        for extra in ([], ["--history"], [""]):
            with self.subTest(args=extra):
                p = subprocess.Popen(["bash", str(FIND), *extra], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, env=self.env)
                try:  # standard input is left open: nothing is written and it is not closed
                    code = p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
                    self.fail("perma-find waited on an open standard input")
                finally:
                    p.stdin.close()
                err = p.stderr.read()
                p.stdout.close()
                p.stderr.close()
                self.assertEqual(code, 2, err)
                self.assertIn("usage: perma-find.sh", err)

    def test_terms_at_a_prompt_in_a_terminal(self):
        """In a terminal it asks for the terms; a blank line ends them."""
        try:
            import pty
        except ImportError:
            self.skipTest("no pseudo-terminal here")
        self.write("acme/PROJECT.md", "# p\n")
        self.write("acme/LOG.md", "Met Yara Prompt.\n")
        self.commit()
        master, slave = pty.openpty()
        try:
            p = subprocess.Popen(["bash", str(FIND)], stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 env=self.env)
            os.write(master, b"Yara Prompt\n\nWes Afterblank\n")
            out, err = p.communicate(timeout=120)
        finally:
            os.close(slave)
            os.close(master)
        self.assertEqual(p.returncode, 0, err)
        self.assertIn("a blank line starts the search", err.decode())
        out = out.decode()
        self.assertIn('perma-find: "Yara Prompt"\n', out)
        self.assertIn("acme/LOG.md: 1 match", out)

    def test_a_folder_named_for_the_subject_is_listed_once_with_a_count(self):
        """A path that matches only through a matching folder above it is counted on that folder's line.
        A path whose own name holds a term keeps its own line, in both name lists."""
        self.write("acme/PROJECT.md", "# p\n")
        for i in range(20):
            self.write("acme/people/zia-folder/n%02d.md" % i, "x\n")
        self.write("acme/people/zia-folder/sub/deeper/x.md", "x\n")
        self.write("acme/people/zia-folder/sub/zia_folder-cv.md", "x\n")
        self.write("acme/zia-folder.md", "x\n")
        self.commit()
        out = self.find("Zia Folder")
        block = ("    acme/people/zia-folder\n      + 23 entries inside it, not listed one by one (their own names hold"
                 " no term)\n    acme/people/zia-folder/sub/zia_folder-cv.md\n    acme/zia-folder.md\n")
        self.assertIn("File names that match: 26 (23 of them not listed one by one: they are counted under a matching"
                      " folder)\n" + block, out)
        self.assertIn("  Names that match (a path rename): 26 (23 of them counted under a matching folder: renaming"
                      " the folder renames them)\n" + block, out)
        self.assertNotIn("n07.md", out)

    def test_the_named_heading_counts_only_what_was_not_searched(self):
        self.write("acme/PROJECT.md", "# p\n")
        (self.perma / "acme/scan.bin").write_bytes(b"\0\0Zed Binary")
        self.commit()
        out = self.find("Zed Binary")
        self.assertIn("acme/scan.bin: 1 match", out)  # searched
        self.assertIn("\nNamed, not searched: 1; searched and also named: 1\n", out)
        self.assertIn("; 1 item named, not searched.\n", out)


class Check(Base):
    def setUp(self):
        super().setUp()
        self.tools = self.base / "tools"
        self.tools.mkdir()
        for t in TOOLS:
            found = shutil.which(t)
            if found:
                (self.tools / t).symlink_to(found)
        self.stubs = self.base / "stubs"
        self.stubs.mkdir()
        self.env["PATH"] = "%s:%s" % (self.stubs, self.tools)
        self.env["PERMA_DP_OS"] = "Darwin"
        self.stub("fdesetup", "echo 'FileVault is On.'")
        self.df()
        self.diskutil()
        self.stub("ls", 'echo "drwx------  2 u  g  64 Dec  1 13:56 ${@: -1}"')  # no access-control list
        os.chmod(self.perma, 0o700)

    def stub(self, name, body, code=0):
        p = self.stubs / name
        p.write_text("#!/bin/bash\n%s\nexit %d\n" % (body, code))
        p.chmod(0o755)

    def diskutil(self, filevault=True, name="Data"):
        self.stub("diskutil", "cat <<'X'\n<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<plist version=\"1.0\"><dict>"
                  "<key>FileVault</key><%s/><key>VolumeName</key><string>%s</string></dict></plist>\nX"
                  % ("true" if filevault else "false", name))

    def df(self, device="/dev/disk3s5", mount="/System/Volumes/Data"):
        self.stub("df", "printf 'Filesystem 512-blocks Used Available Capacity Mounted on\\n%s 1 1 1 1%%%% %s\\n'"
                  % (device, mount))

    def check(self, env=None):
        code, out, err = self.run_script(CHECK, env=env)
        self.assertEqual(code, 0, err)
        return out

    def line(self, out, title):
        return next((ln for ln in out.splitlines() if (" %s:" % title) in ln), "")

    def test_disk_encryption_on_macos(self):
        self.assertEqual(self.line(self.check(), "Disk encryption"),
                         "✅ Disk encryption: FileVault is on for the volume that holds Permanence (Data, /System/Volumes/Data).")
        self.diskutil(filevault=False)
        out = self.check()
        self.assertTrue(self.line(out, "Disk encryption").startswith("❌ Disk encryption: FileVault is off for the volume"))
        self.assertIn("   Fix: System Settings → Privacy & Security → FileVault → Turn On.", out)
        (self.stubs / "diskutil").unlink()
        self.assertTrue(self.line(self.check(), "Disk encryption").startswith("❓ Disk encryption: can't tell"))

    def test_macos_checks_the_volume_that_holds_permanence(self):
        # the startup disk is encrypted (fdesetup says On), but Permanence is on an external disk that is not
        self.df("/dev/disk9s1", "/Volumes/Spare Disk")
        self.diskutil(filevault=False, name="Spare Disk")
        out = self.check()
        self.assertEqual(self.line(out, "Disk encryption"), "❌ Disk encryption: FileVault is off for the volume that "
                         "holds Permanence (Spare Disk, /Volumes/Spare Disk): a lost or stolen laptop or disk would "
                         "expose everything in it.")
        self.assertIn("Fix: Encrypt that disk (Finder: right-click it → Encrypt)", out)
        self.stub("fdesetup", "echo 'FileVault is On.'; echo 'Encryption in progress: Percent completed = 45'")
        self.diskutil(filevault=True, name="Spare Disk")
        self.assertTrue(self.line(self.check(), "Disk encryption").startswith("✅"))  # the startup disk's progress is not this disk's

    def test_disk_encryption_on_linux(self):
        self.env["PERMA_DP_OS"] = "Linux"
        self.stub("findmnt", "echo /dev/mapper/root")
        self.stub("lsblk", "printf 'crypt\\npart\\ndisk\\n'")
        self.assertEqual(self.line(self.check(), "Disk encryption"),
                         "✅ Disk encryption: Permanence is on an encrypted (LUKS) volume.")
        self.stub("lsblk", "printf 'part\\ndisk\\n'")
        self.assertTrue(self.line(self.check(), "Disk encryption").startswith("❌ Disk encryption"))
        self.stub("findmnt", "", code=1)
        self.assertTrue(self.line(self.check(), "Disk encryption").startswith("❓ Disk encryption: can't tell"))

    def test_disk_encryption_and_permissions_on_windows(self):
        # "d:/permanence", relative to self.base, stands for a Windows path on drive D:
        (self.base / "d:").mkdir()
        os.rename(self.perma, self.base / "d:" / "permanence")
        env = dict(self.env, PERMA_DP_OS="Windows", PERMA_DIR="d:/permanence")
        self.stub("manage-bde", "[ \"$2\" = D: ] && echo '    Protection Status:    Protection On' || echo 'Protection Off'")
        out = self.run_script(CHECK, env=env, cwd=self.base)[1]
        self.assertEqual(self.line(out, "Disk encryption"), "✅ Disk encryption: BitLocker protection is on for D:.")
        self.assertTrue(self.line(out, "Folder permissions").startswith("❓"))
        self.stub("manage-bde", "echo '    Protection Status:    Protection Off'")
        out = self.run_script(CHECK, env=env, cwd=self.base)[1]
        self.assertEqual(self.line(out, "Disk encryption"), "❌ Disk encryption: BitLocker protection is off for D:.")
        self.stub("manage-bde", "echo '    Conversion Status:    Encryption in Progress'; echo 'Protection Off'")
        out = self.run_script(CHECK, env=env, cwd=self.base)[1]
        self.assertEqual(self.line(out, "Disk encryption"), "⚠️ Disk encryption: BitLocker is still converting D:.")
        env["PERMA_DIR"] = str(self.base / "d:" / "permanence")  # no drive in the path: can't tell
        self.assertTrue(self.line(self.check(env), "Disk encryption").startswith("❓ Disk encryption: can't tell which drive"))

    def test_filevault_still_working_is_not_fine(self):
        self.stub("fdesetup", "echo 'FileVault is On.'; echo 'Encryption in progress: Percent completed = 45'")
        self.assertEqual(self.line(self.check(), "Disk encryption"), "⚠️ Disk encryption: FileVault is still encrypting the disk.")
        self.stub("fdesetup", "echo 'FileVault is On.'; echo 'Decryption in progress: Percent completed = 10'")
        self.assertTrue(self.line(self.check(), "Disk encryption").startswith("⚠️ Disk encryption: FileVault is being turned off"))

    def test_btrfs_subvolume_source(self):
        self.env["PERMA_DP_OS"] = "Linux"
        self.stub("findmnt", "echo '/dev/mapper/root[/home]'")
        self.stub("lsblk", "[ \"$5\" = /dev/mapper/root ] || exit 1; printf 'crypt\\npart\\n'")
        self.assertEqual(self.line(self.check(), "Disk encryption"),
                         "✅ Disk encryption: Permanence is on an encrypted (LUKS) volume.")

    def test_a_console_that_is_not_utf8(self):
        p = subprocess.run(["bash", str(CHECK)], capture_output=True, encoding="cp1252", errors="replace",
                           env=dict(self.env, PYTHONIOENCODING="cp1252"))
        out, err = p.stdout, p.stderr
        self.assertNotIn("Traceback", err)
        self.assertIn("? Disk encryption: FileVault is on for the volume", out)

    def test_cloud_synced_folders(self):
        self.assertTrue(self.line(self.check(), "Cloud-synced folder").startswith("✅"))
        for where, mark in (("Library/Mobile Documents/com~apple~CloudDocs/permanence", "⚠️"),
                            ("Dropbox/permanence", "⚠️"), ("Documents/permanence", "❓")):
            self.make_perma(self.home / where)
            self.env["PATH"] = "%s:%s" % (self.stubs, self.tools)
            self.env["PERMA_DP_OS"] = "Darwin"
            os.chmod(self.perma, 0o700)
            self.assertTrue(self.line(self.check(), "Cloud-synced folder").startswith(mark), where)

    def test_more_cloud_services_and_any_case(self):
        for where, mark in (("Nextcloud/permanence", "⚠️"), ("Box/permanence", "⚠️"), ("pCloud Drive/permanence", "⚠️"),
                            ("Sync/permanence", "⚠️"), ("MEGA/permanence", "⚠️"), ("dropbox (Personal)/permanence", "⚠️"),
                            ("documents/permanence", "❓"), ("work/permanence", "✅")):
            self.make_perma(self.home / where)
            self.env["PATH"] = "%s:%s" % (self.stubs, self.tools)
            self.env["PERMA_DP_OS"] = "Darwin"
            os.chmod(self.perma, 0o700)
            self.assertTrue(self.line(self.check(), "Cloud-synced folder").startswith(mark), where)
        self.assertIn("this check knows (iCloud, Dropbox", self.line(self.check(), "Cloud-synced folder"))

    def test_an_access_control_list_is_not_fine(self):
        self.stub("ls", 'echo "drwx------@ 2 u  g  64 Dec  1 13:56 ${@: -1}"; echo " 0: group:everyone allow list"')
        self.assertTrue(self.line(self.check(), "Folder permissions").startswith("⚠️ Folder permissions: %s has an "
                                                                                 "access-control list" % self.perma))
        self.env["PERMA_DP_OS"] = "Linux"
        self.stub("ls", 'echo "drwx------+ 2 u  g  64 Dec  1 13:56 ${@: -1}"')
        self.assertIn("has an access-control list", self.line(self.check(), "Folder permissions"))

    def test_folder_permissions(self):
        self.assertEqual(self.line(self.check(), "Folder permissions"),
                         "✅ Folder permissions: only you can open %s (mode 700, no access-control list)." % self.perma)
        os.chmod(self.perma, 0o755)
        out = self.check()
        self.assertTrue(self.line(out, "Folder permissions").startswith("⚠️ Folder permissions: other users"))
        self.assertIn("   Fix: chmod 700 %s" % self.perma, out)

    def test_remotes(self):
        self.assertTrue(self.line(self.check(), "Remotes").startswith("✅ Remotes: no remote can receive pushes"))
        self.git("remote", "add", "_machinery", "https://example.com/template.git")
        self.git("remote", "set-url", "--push", "_machinery", "DISABLED-private-notes-never-push")
        self.assertTrue(self.line(self.check(), "Remotes").startswith("✅"))
        self.git("remote", "add", "origin", "https://example.com/notes.git")
        out = self.check()
        self.assertEqual(self.line(out, "Remotes"),
                         "⚠️ Remotes: a remote can receive pushes: origin (https://example.com/notes.git). "
                         "Permanence would leave this machine.")
        self.assertIn("/perma-upgrade fetches through `_machinery` only, so removing `origin` does not affect upgrades", out)

    def test_a_stream_that_is_its_own_repository(self):
        self.write("work/alpha/PROJECT.md", "# a\n")
        beta = self.perma / "work" / "beta"
        beta.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(beta)], check=True)
        subprocess.run(["git", "-C", str(beta), "remote", "add", "origin", "https://example.com/beta.git"], check=True)
        out = self.check()
        self.assertEqual(self.line(out, "Remotes"), "⚠️ Remotes: a remote can receive pushes: work/beta: origin "
                         "(https://example.com/beta.git). Permanence would leave this machine.")
        self.assertIn("Fix: Remove it in the repository it is in: git -C %s remote remove <name>" % beta, out)

    def test_fix_commands_quote_a_path_with_a_space(self):
        self.make_perma(self.home / "my notes")
        self.env["PATH"] = "%s:%s" % (self.stubs, self.tools)
        self.env["PERMA_DP_OS"] = "Darwin"
        os.chmod(self.perma, 0o755)
        self.assertIn("   Fix: chmod 700 '%s'" % self.perma, self.check())

    def test_a_branch_that_pushes_to_an_address(self):
        self.git("config", "branch.main.pushRemote", "https://example.com/notes.git")
        self.assertIn("branch.main.pushremote (https://example.com/notes.git)", self.line(self.check(), "Remotes"))

    def test_links_out_of_permanence(self):
        self.assertTrue(self.line(self.check(), "Links out of Permanence").startswith("✅"))
        outside = self.base / "elsewhere"
        outside.mkdir()
        (self.perma / "acme").mkdir()
        (self.perma / "acme" / "shop").symlink_to(outside)
        self.assertEqual(self.line(self.check(), "Links out of Permanence"),
                         "⚠️ Links out of Permanence: 1 link inside Permanence leads outside it: acme/shop → %s. The "
                         "other checks looked at ~/permanence itself, not there." % outside)

    def test_every_push_address_and_only_the_exact_disabled_value(self):
        self.git("remote", "add", "_machinery", "https://example.com/template.git")
        self.git("remote", "set-url", "--push", "_machinery", "DISABLED-private-notes-never-push")
        self.git("remote", "set-url", "--add", "--push", "_machinery", "https://example.com/backup.git")
        self.assertIn("_machinery (https://example.com/backup.git)", self.line(self.check(), "Remotes"))
        self.git("remote", "remove", "_machinery")
        self.git("remote", "add", "archive", "https://example.com/acme/DISABLED-archive.git")
        self.assertTrue(self.line(self.check(), "Remotes").startswith("⚠️ Remotes: a remote can receive pushes: archive"))

    def test_backups(self):
        self.assertTrue(self.line(self.check(), "Backups").startswith("⚠️ Backups: no encrypted backup"))
        b = self.home / "Backups"
        b.mkdir()
        new = b / "perma-2026-12-01-1000.bundle.age"
        new.write_text("")
        self.assertIn("is not an age-encrypted file", self.line(self.check(), "Backups"))
        new.write_text("age-encryption.org/v1\n-> X25519 abc\n")
        self.assertEqual(self.line(self.check(), "Backups"), "✅ Backups: an encrypted backup from today. Only %s/perma-* "
                         "was checked: not Time Machine, and not other copies." % b)
        old = time.time() - 7.9 * 86400  # 7 days 22 hours is more than 7 days
        os.utime(new, (old, old))
        self.assertIn("the newest encrypted backup is 7 days old", self.line(self.check(), "Backups"))
        (b / "perma-2026-11-01-1000.bundle").write_text("x")
        self.assertTrue(self.line(self.check(), "Backups").startswith("⚠️ Backups: 1 unencrypted backup"))

    def test_data_protection_records(self):
        self.write("acme/shop/PROJECT.md", "# p\n\n> Last updated 2026-06-01.\n\nData protection: no third-party personal data.\n")
        self.write("acme/client/PROJECT.md", "# p\n\nData protection: <no third-party personal data. | ...>\n")
        self.write("solo/PROJECT.md", "# p\n\n**Data protection:** client personal data; authorised 2026-06-01 by the DPO; basis: contract.\n")
        out = self.check()
        self.assertEqual(self.line(out, "Data-protection records"),
                         "⚠️ Data-protection records: not yet recorded in 2 of 4 streams: perma-meta, acme/client.")
        self.write("_meta/PROJECT.md", "# meta\n\n> Data protection: no third-party personal data.\n")
        self.write("acme/client/PROJECT.md", "# p\n\nData protection: no third-party personal data.\n")
        self.assertEqual(self.line(self.check(), "Data-protection records"),
                         "✅ Data-protection records: every stream (4) records its data-protection status.")

    def test_record_forms(self):
        (self.perma / "_meta" / "PROJECT.md").unlink()  # a new install: perma-meta has no PROJECT.md
        forms = {"fenced": "```\nData protection: no third-party personal data.\n```\n",
                 "comment": "<!--\nData protection: no third-party personal data.\n-->\n",
                 "prose": "Data protection is something we take seriously.\n",
                 "quotedfence": "> ```\n> Data protection: no third-party personal data.\n> ```\n",
                 "bullet": "- Data protection: no third-party personal data.\n",
                 "boldcolon": "**Data protection**: client personal data; authorised 2026-06-01 by the DPO.\n"}
        for name, text in forms.items():
            self.write("s/%s/PROJECT.md" % name, "# p\n\n" + text)
        self.assertEqual(self.line(self.check(), "Data-protection records"),
                         "⚠️ Data-protection records: not yet recorded in 4 of 6 streams: s/comment, s/fenced, s/prose, "
                         "s/quotedfence.")

    def test_erasure_tool(self):
        out = self.check()
        self.assertTrue(self.line(out, "Erasure tool").startswith("⚠️ Erasure tool: git filter-repo is not installed"))
        self.assertIn("   Fix: brew install git-filter-repo", out)
        self.stub("git-filter-repo", "echo a40bce548d2c")
        self.assertIn("The reflog, backups and any other copies need handling too.", self.line(self.check(), "Erasure tool"))

    def test_summary_legal_line_and_read_only(self):
        self.commit()
        out = self.check()
        self.assertTrue(out.startswith("Data-protection check — %s\n" % self.perma))
        self.assertIn("Summary: 5 fine, 3 to look at, 0 gaps, 0 can't tell.", out)  # 8 checks
        self.assertIn("Not legal advice", out)
        status = subprocess.run(["git", "-C", str(self.perma), "status", "--porcelain"], capture_output=True,
                                text=True).stdout
        self.assertEqual(status, "")

    def test_missing_permanence(self):
        env = dict(self.env, PERMA_DIR=str(self.base / "missing"))
        self.assertEqual(self.check(env), "No Permanence at %s.\n" % (self.base / "missing"))


class TemplatesAndHelp(unittest.TestCase):
    def test_the_template_carries_a_placeholder(self):
        self.assertIn("Data protection: <", (ROOT / "templates" / "PROJECT.template.md").read_text())

    # An owner deletes example/ once their own streams are going (README), and an upgrade never brings
    # it back, so this test runs only where example/ exists: the template repo, and new installs.
    @unittest.skipUnless((ROOT / "example").is_dir(), "no example/ in this install")
    def test_the_examples_carry_a_record(self):
        self.assertIn("Data protection: no third-party personal data", (ROOT / "example/home/bathroom/PROJECT.md").read_text())
        # the kitchen's PEOPLE.md names a fitter, so its line must not teach "no third-party personal data"
        kitchen = (ROOT / "example/home/kitchen/PROJECT.md").read_text()
        self.assertIn("Data protection: a fictional example. A real stream like this holds third-party personal data", kitchen)

    def test_perma_find_is_in_this_release(self):
        # v1.16.0 shipped without it; v1.17.0 brings it back with its boundary designed (option A)
        self.assertTrue((RUNTIME / "perma-find.sh").exists())
        self.assertTrue((RUNTIME / "commands" / "perma-find.md").exists())
        self.assertIn("show perma-find", (RUNTIME / "perma-help.sh").read_text())
        for doc in ("README.md", "SPEC.md", "docs/TOOLS.md"):
            self.assertIn("perma-find", (ROOT / doc).read_text(), doc)
        self.assertIn("upgrade, find, dp-check", (ROOT / "README.md").read_text())  # the commands list

    def test_help_lists_the_data_protection_commands(self):
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            cmds = home / ".claude" / "commands"
            cmds.mkdir(parents=True)
            for c in ("perma-find", "perma-dp-check"):
                shutil.copy(RUNTIME / "commands" / ("%s.md" % c), cmds)
            out = subprocess.run(["bash", str(RUNTIME / "perma-help.sh")], capture_output=True, text=True,
                                 env={"HOME": str(home), "PATH": os.environ["PATH"], "PERMA_DIR": str(home / "p")}).stdout
            self.assertIn("Data protection", out)
            self.assertIn("/perma-find", out)
            self.assertIn("/perma-dp-check", out)
            self.assertNotIn("Other", out)


if __name__ == "__main__":
    unittest.main()
