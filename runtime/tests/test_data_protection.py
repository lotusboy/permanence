"""v1.16.0 data protection: runtime/perma-find.sh (where a person appears) and runtime/perma-dp-check.sh
(the technical measures on this machine), and the optional "Data protection:" line in PROJECT.md.
Both scripts are read-only. Standard library only; a scratch Permanence in its own git repo. The
dp-check tests run with a minimal PATH and stub commands (fdesetup, lsblk, findmnt, manage-bde,
git-filter-repo), so they behave the same on every machine."""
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

    def run_script(self, script, *args, env=None, cwd=None):
        p = subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=env or self.env, cwd=cwd)
        return p.returncode, p.stdout, p.stderr


class Find(Base):
    def find(self, *args):
        code, out, err = self.run_script(FIND, *args)
        self.assertEqual((code, err), (0, ""))
        return out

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

    def test_history(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "Alice said yes.\n")
        self.commit("add a log")
        self.write("acme/shop/LOG.md", "Someone said yes.\n")
        self.commit("Remove the note about alice")
        out = self.find("--history", "Alice")
        self.assertIn("In Permanence's files: no matches.", out)
        self.assertIn("In git history: 2 commits added or removed it; 1 commit message names it.", out)
        self.assertIn("Remove the note about alice", out)
        self.assertNotIn("In git history", self.find("Alice"))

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
        self.assertIn("Total: 0 matches in files.", out)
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
        self.write("acme/shop/LOG.md", "Met Alice\nSmith today.\nAlso Alice\u00a0Smith.\nSaw Pat O\u2019Brien.\n")
        self.write("acme/shop/WIP.md", unicodedata.normalize("NFD", "Ren\u00e9e called.\n"))
        self.commit()
        out = self.find("Alice Smith")
        self.assertIn("acme/shop/LOG.md: 2 matches\n      1  Met Alice Smith today.\n      3  Also Alice", out)
        self.assertIn("acme/shop/LOG.md: 1 match\n      4  Saw Pat O\u2019Brien.", self.find("O'Brien"))
        self.assertIn("acme/shop/WIP.md: 1 match", self.find("Ren\u00e9e"))

    def test_a_word_ends_only_at_a_non_letter_in_any_alphabet(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "Ann\u00e9 called.\n")
        self.commit()
        self.assertIn("In Permanence's files: no matches.", self.find("Ann"))  # \u00e9 is a letter, not a word end

    def test_utf16_read_and_binary_counted(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        (self.perma / "acme/shop/notes.txt").write_bytes("Alice wrote this.\n".encode("utf-16"))
        (self.perma / "acme/shop/scan.bin").write_bytes(b"\0\0Alice")
        self.commit()
        out = self.find("Alice")
        self.assertIn("acme/shop/notes.txt: 1 match\n      1  Alice wrote this.", out)
        self.assertIn("Not searched:\n    1 file (binary): acme/shop/scan.bin", out)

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
        self.assertIn("In local files git ignores (never in history, but on this disk): 1 match in 1 file\n"
                      "    .claude/settings.local.json: 1 match", out)
        self.assertNotIn("x.pyc", out)
        self.assertIn("File names that match: 1\n    acme/shop/people/alice-smith.md", out)

    def test_history_reflog_and_newest_first(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit("start")
        for i in range(12):
            env = dict(self.env, GIT_COMMITTER_DATE="2026-06-%02dT12:00:00" % (i + 1),
                       GIT_AUTHOR_DATE="2026-06-%02dT12:00:00" % (i + 1))
            subprocess.run(["git", "-C", str(self.perma), "commit", "-q", "--allow-empty", "-m",
                            "note %02d about Alice" % i], check=True, env=env)
        out = self.find("--history", "Alice")
        self.assertIn("2026-06-12 note 11 about Alice", out)
        self.assertNotIn("note 01 about Alice", out)
        self.assertTrue(out.find("note 11") < out.find("note 10"))

    def test_history_reflog(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.commit("start")
        self.write("acme/shop/LOG.md", "Bob was here.\n")
        self.commit("add a log")
        self.git("reset", "-q", "--hard", "HEAD~1")  # the commit now lives only in the reflog
        self.assertIn("1 commit added or removed it", self.find("--history", "Bob"))


    def test_a_stream_committed_as_its_own_repository(self):
        beta = self.perma / "work" / "beta"
        beta.mkdir(parents=True)
        (beta / "PROJECT.md").write_text("Met Zelda Quarry today.\n")
        subprocess.run(["git", "init", "-q", str(beta)], check=True)
        for args in (["add", "-A"], ["-c", "user.name=CI", "-c", "user.email=ci@example.com", "-c", "commit.gpgsign=false",
                                     "commit", "-q", "-m", "b"]):
            subprocess.run(["git", "-C", str(beta), *args], check=True, capture_output=True)
        self.commit()  # the outer repository stores work/beta as a gitlink
        out = self.find("--history", "Zelda Quarry")
        self.assertIn("work/beta/PROJECT.md: 1 match", out)
        self.assertIn("In git history: 1 commit added or removed it", out)
        self.assertIn("    (work/beta) ", out)

    def test_latin1_unreadable_and_links_are_named(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        (self.perma / "acme/shop/old.txt").write_bytes("Zo\u00eb called.\n".encode("latin-1"))
        outside = self.base / "elsewhere"
        outside.mkdir()
        (self.perma / "acme/shop/archive").symlink_to(outside)
        self.commit()
        locked = self.perma / "acme/shop/locked.md"
        locked.write_text("Zo\u00eb\n")
        locked.chmod(0)
        try:
            out = self.find("Zo\u00eb")
        finally:
            locked.chmod(0o644)
        self.assertIn("acme/shop/old.txt: 1 match", out)
        if os.geteuid() != 0:  # root reads any file
            self.assertIn("    1 file that could not be read: acme/shop/locked.md", out)
        self.assertIn("    1 link to folders outside Permanence, not followed: acme/shop/archive → %s" % outside, out)

    def test_links_to_files_are_searched_and_named(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        outside = self.base / "elsewhere.md"
        outside.write_text("Call Yolanda Brisk.\n")
        (self.perma / "acme/shop/notes.md").symlink_to(outside)
        (self.perma / "acme/shop/gone.md").symlink_to(self.base / "missing.md")
        self.commit()
        out = self.find("Yolanda Brisk")
        self.assertIn("acme/shop/notes.md: 1 match", out)
        self.assertIn("Searched, but outside Permanence (linked files): acme/shop/notes.md → %s" % outside, out)
        self.assertIn("    1 file that could not be read: acme/shop/gone.md (a link to nothing)", out)

    def test_history_looks_inside_merge_commits(self):
        self.write("acme/shop/PROJECT.md", "# p\n")
        self.write("acme/shop/LOG.md", "base\n")
        self.commit("start")
        self.git("checkout", "-q", "-b", "side")
        self.write("acme/shop/LOG.md", "side\n")
        self.commit("side")
        self.git("checkout", "-q", "-")
        self.write("acme/shop/LOG.md", "main\n")
        self.commit("main")
        subprocess.run(["git", "-C", str(self.perma), "merge", "-q", "side"], capture_output=True, env=self.env)
        self.write("acme/shop/LOG.md", "Quentin settled it.\n")  # only the merge resolution holds the name
        self.commit("merge")
        self.write("acme/shop/LOG.md", "done\n")
        self.commit("tidy")
        self.assertIn("In git history: 2 commits added or removed it", self.find("--history", "Quentin"))


    def test_guard_every_case_any_round_handled_is_still_found(self):
        """The rule for perma-find: a change may add matches, never lose one. Every case any round has
        handled is here, one subject per case, so a change that replaces a working path fails this test
        and names the case. Add a row whenever perma-find learns a new case."""
        outside = self.base / "elsewhere"
        outside.mkdir()
        (outside / "linked.md").write_text("Ulla Linkfile\n")
        rows = [  # (file, bytes, subject)
            ("acme/shop/LOG.md", b"Met Aaron Abbot.\n", "Aaron Abbot"),
            ("acme/shop/case.md", b"ADA BYRON called.\n", "Ada Byron"),
            ("acme/shop/email.md", b"Mail ci@example.com today.\n", "ci@example.com"),
            ("acme/shop/wrap.md", b"Met Bea\nBroken today.\n", "Bea Broken"),
            ("acme/shop/nbsp.md", "Cy\u00a0Nbsp".encode() + b"\n", "Cy Nbsp"),
            ("acme/shop/curly.md", "Dee O\u2019Curly".encode() + b"\n", "Dee O'Curly"),
            ("acme/shop/nfd.md", unicodedata.normalize("NFD", "Ren\u00e9 Nfd").encode() + b"\n", "Ren\u00e9 Nfd"),
            ("acme/shop/utf8.md", "Zo\u00eb Utf\n".encode(), "Zo\u00eb Utf"),
            ("acme/shop/utf16.txt", "Eve Sixteen\n".encode("utf-16"), "Eve Sixteen"),
            ("acme/shop/latin1.txt", "Flo L\u00e4tin\n".encode("latin-1"), "Flo L\u00e4tin"),
            ("acme/shop/mixed.md", "Gil M\u00efxed\n".encode() + b"cut: caf\xc3\n", "Gil M\u00efxed"),
            ("acme/shop/.hidden/notes.md", b"Hal Hidden\n", "Hal Hidden"),
            ("_personal/notes.md", b"Ida Personal\n", "Ida Personal"),
            ("acme/shop/clone/README.md", b"Jo Untracked\n", "Jo Untracked"),
            ("acme/shop/sub/README.md", b"Kim Gitlink\n", "Kim Gitlink"),
        ]
        self.write(".gitignore", "_meta/events.jsonl\nCONTENTS.md\n.claude/\n")
        self.write("acme/shop/PROJECT.md", "# p\n")
        for rel, data, _ in rows:
            (self.perma / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.perma / rel).write_bytes(data)
        (self.perma / "acme/shop/linked.md").symlink_to(outside / "linked.md")
        sub = self.perma / "acme/shop/sub"
        subprocess.run(["git", "init", "-q", str(sub)], check=True)
        for args in (["add", "-A"], ["-c", "user.name=CI", "-c", "user.email=ci@example.com", "-c", "commit.gpgsign=false",
                                     "commit", "-q", "-m", "s"]):
            subprocess.run(["git", "-C", str(sub), *args], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.perma), "add", "acme/shop/sub"], check=True, capture_output=True)
        self.commit("tracked rows")  # acme/shop/sub is now a gitlink; clone/ is not yet a repo, so commit first
        subprocess.run(["git", "init", "-q", str(self.perma / "acme/shop/clone")], check=True)
        self.write("acme/shop/new.md", "Lu Uncommitted\n")
        self.write("_meta/events.jsonl", '{"message": "Mo Outbox"}\n')
        self.write("acme/shop/CONTENTS.md", "- Ned Contents\n")
        self.write(".claude/settings.local.json", '{"note": "Oli Claude"}\n')
        self.write("acme/shop/people/pia-filename.md", "nothing\n")
        late = [("acme/shop/new.md", "Lu Uncommitted"), ("_meta/events.jsonl", "Mo Outbox"),
                ("acme/shop/CONTENTS.md", "Ned Contents"), (".claude/settings.local.json", "Oli Claude"),
                ("acme/shop/linked.md", "Ulla Linkfile")]
        cases = [(rel, subject) for rel, _, subject in rows] + late
        out = self.find("--all", *[subject for _, subject in cases], "Pia Filename")
        missed = [(rel, subject) for rel, subject in cases
                  if not re.search(r"^ +%s: \d+ match" % re.escape(rel), out, re.M)]
        self.assertEqual(missed, [], out)
        self.assertIn("File names that match: 1\n    acme/shop/people/pia-filename.md", out)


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
    def test_the_template_placeholder_does_not_count_and_the_examples_do(self):
        tpl = (ROOT / "templates" / "PROJECT.template.md").read_text()
        self.assertIn("Data protection: <", tpl)
        self.assertIn("Data protection: no third-party personal data", (ROOT / "example/home/bathroom/PROJECT.md").read_text())
        # the kitchen's PEOPLE.md names a fitter, so its line must not teach "no third-party personal data"
        kitchen = (ROOT / "example/home/kitchen/PROJECT.md").read_text()
        self.assertIn("Data protection: a fictional example. A real stream like this holds third-party personal data", kitchen)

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
