"""v1.16.0 data protection: runtime/perma-find.sh (where a person appears) and runtime/perma-dp-check.sh
(the technical measures on this machine), and the optional "Data protection:" line in PROJECT.md.
Both scripts are read-only. Standard library only; a scratch Permanence in its own git repo. The
dp-check tests run with a minimal PATH and stub commands (fdesetup, lsblk, findmnt, manage-bde,
git-filter-repo), so they behave the same on every machine."""
import os
import shutil
import subprocess
import tempfile
import time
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

    def run_script(self, script, *args, env=None):
        p = subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=env or self.env)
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
        os.chmod(self.perma, 0o700)

    def stub(self, name, body, code=0):
        p = self.stubs / name
        p.write_text("#!/bin/bash\n%s\nexit %d\n" % (body, code))
        p.chmod(0o755)

    def check(self, env=None):
        code, out, err = self.run_script(CHECK, env=env)
        self.assertEqual(code, 0, err)
        return out

    def line(self, out, title):
        return next((ln for ln in out.splitlines() if (" %s:" % title) in ln), "")

    def test_disk_encryption_on_macos(self):
        self.assertEqual(self.line(self.check(), "Disk encryption"), "✅ Disk encryption: FileVault is on.")
        self.stub("fdesetup", "echo 'FileVault is Off.'")
        out = self.check()
        self.assertTrue(self.line(out, "Disk encryption").startswith("❌ Disk encryption: FileVault is off"))
        self.assertIn("   Fix: System Settings → Privacy & Security → FileVault → Turn On.", out)
        (self.stubs / "fdesetup").unlink()
        self.assertTrue(self.line(self.check(), "Disk encryption").startswith("❓ Disk encryption: can't tell"))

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
        self.env["PERMA_DP_OS"] = "Windows"
        self.stub("manage-bde", "echo '    Protection Status:    Protection On'")
        out = self.check()
        self.assertEqual(self.line(out, "Disk encryption"), "✅ Disk encryption: BitLocker protection is on for C:.")
        self.assertTrue(self.line(out, "Folder permissions").startswith("❓"))
        self.stub("manage-bde", "echo '    Protection Status:    Protection Off'")
        self.assertTrue(self.line(self.check(), "Disk encryption").startswith("❌"))

    def test_cloud_synced_folders(self):
        self.assertTrue(self.line(self.check(), "Cloud-synced folder").startswith("✅"))
        for where, mark in (("Library/Mobile Documents/com~apple~CloudDocs/permanence", "⚠️"),
                            ("Dropbox/permanence", "⚠️"), ("Documents/permanence", "❓")):
            self.make_perma(self.home / where)
            self.env["PATH"] = "%s:%s" % (self.stubs, self.tools)
            self.env["PERMA_DP_OS"] = "Darwin"
            os.chmod(self.perma, 0o700)
            self.assertTrue(self.line(self.check(), "Cloud-synced folder").startswith(mark), where)

    def test_folder_permissions(self):
        self.assertEqual(self.line(self.check(), "Folder permissions"),
                         "✅ Folder permissions: only you can open %s." % self.perma)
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
        self.assertEqual(self.line(self.check(), "Remotes"),
                         "⚠️ Remotes: a remote can receive pushes: origin (https://example.com/notes.git). "
                         "Permanence would leave this machine.")

    def test_backups(self):
        self.assertTrue(self.line(self.check(), "Backups").startswith("⚠️ Backups: no encrypted backup"))
        b = self.home / "Backups"
        b.mkdir()
        new = b / "perma-2026-12-01-1000.bundle.age"
        new.write_text("x")
        self.assertEqual(self.line(self.check(), "Backups"), "✅ Backups: an encrypted backup from today.")
        old = time.time() - 10 * 86400
        os.utime(new, (old, old))
        self.assertIn("the newest encrypted backup is 10 days old", self.line(self.check(), "Backups"))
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

    def test_erasure_tool(self):
        out = self.check()
        self.assertTrue(self.line(out, "Erasure tool").startswith("⚠️ Erasure tool: git filter-repo is not installed"))
        self.assertIn("   Fix: brew install git-filter-repo", out)
        self.stub("git-filter-repo", "echo a40bce548d2c")
        self.assertTrue(self.line(self.check(), "Erasure tool").startswith("✅ Erasure tool"))

    def test_summary_legal_line_and_read_only(self):
        self.commit()
        out = self.check()
        self.assertTrue(out.startswith("Data-protection check — %s\n" % self.perma))
        self.assertIn("Summary: 4 fine, 3 to look at, 0 gaps, 0 can't tell.", out)  # 7 checks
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
        for ex in ("kitchen", "bathroom"):
            self.assertIn("Data protection: no third-party personal data", (ROOT / "example/home" / ex / "PROJECT.md").read_text())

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
