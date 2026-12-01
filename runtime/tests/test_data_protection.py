"""v1.16.0 data protection: runtime/perma-dp-check.sh (the technical measures on this machine) and the
optional "Data protection:" line in PROJECT.md. The script is read-only. (perma-find moved to v1.17.0.) Standard library only; a scratch Permanence in its own git repo. The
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

    def test_perma_find_is_not_in_this_release(self):
        # moved to v1.17.0, beside perma-forget, after its boundary is designed
        self.assertFalse((RUNTIME / "perma-find.sh").exists())
        self.assertFalse((RUNTIME / "commands" / "perma-find.md").exists())
        self.assertNotIn("perma-find", (RUNTIME / "perma-help.sh").read_text())
        for doc in ("README.md", "SPEC.md", "docs/TOOLS.md"):
            self.assertNotIn("perma-find", (ROOT / doc).read_text(), doc)
        self.assertNotIn("upgrade, find, dp-check", (ROOT / "README.md").read_text())  # the commands list

    def test_help_lists_the_data_protection_commands(self):
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            cmds = home / ".claude" / "commands"
            cmds.mkdir(parents=True)
            for c in ("perma-dp-check",):
                shutil.copy(RUNTIME / "commands" / ("%s.md" % c), cmds)
            out = subprocess.run(["bash", str(RUNTIME / "perma-help.sh")], capture_output=True, text=True,
                                 env={"HOME": str(home), "PATH": os.environ["PATH"], "PERMA_DIR": str(home / "p")}).stdout
            self.assertIn("Data protection", out)
            self.assertIn("/perma-dp-check", out)
            self.assertNotIn("Other", out)


if __name__ == "__main__":
    unittest.main()
