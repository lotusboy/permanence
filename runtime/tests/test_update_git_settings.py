"""update.sh gives the same upgrade whatever the owner's git settings and file names (W8). It reads what
git prints, and git prints by the owner's settings. So every git call of the script runs through one
function that fixes the settings its reading depends on. Each case puts the setting in the test's own
temporary home. Two cases need no setting: git's defaults were enough to break the reading. Standard
library only; the fixture is shared with test_update_failures_reported.
"""
import os
import shutil
import subprocess
import unittest

from runtime.tests.test_update_failures_reported import git
from runtime.tests.test_update_partial_upgrade import A, ADDED, B, C, REMOVED, Steps


class GitSettings(Steps):
    def owner_sets(self, **settings):
        """In the scratch home's git config, which only update.sh reads: log_showSignature="true"."""
        for name, value in settings.items():
            git(self.inst, "config", "--file", str(self.home / ".gitconfig"), name.replace("_", "."), value)

    @property
    def home(self):
        return self.inst.parent / "home"

    @unittest.skipUnless(shutil.which("ssh-keygen"), "ssh-keygen is not installed, so no commit can be signed")
    def test_a_signed_commits_that_git_log_shows_as_signed(self):
        key = self.home / "key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
        (self.home / "signers").write_text("ci@example.com " + (self.home / "key.pub").read_text())
        self.owner_sets(gpg_format="ssh", user_signingkey=str(key), commit_gpgsign="true",
                        gpg_ssh_allowedSignersFile=str(self.home / "signers"), log_showSignature="true")
        self.owner_edits(A)
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.assertIn("gpgsig", git(self.inst, "cat-file", "commit", "HEAD"))
        self.template("v97.0.2", B)
        self.assertEqual(self.for_review(self.dry_run()), [A])
        self.upgrade()
        self.assert_delivered(B)

    def test_b_an_older_update_sh_is_seen_whatever_kind_of_pattern_grep_reads(self):
        """The older script delivered v97.0.2 and left the record of v97.0.1 behind, so it is not used."""
        self.owner_sets(grep_patternType="extended")
        self.owner_edits(A)
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", A, B)
        git(self.inst, "fetch", "-q", "--tags", str(self.src))
        git(self.inst, "checkout", "-q", "v97.0.2", "--", B)
        git(self.inst, "commit", "-qm", "perma-upgrade: partial machinery update, 1 file(s) left for review (src)")
        self.owner_takes("v97.0.1", B)
        self.template("v97.0.3", B)
        self.assert_left_alone(B)

    def test_c_the_latest_release_when_git_prints_lists_in_columns(self):
        self.template("v97.0.1", B)
        for name in ("column_ui", "column_tag"):
            with self.subTest(name):
                self.owner_sets(**{name: "always"})
                self.assertIn("latest: v97.0.1\n", self.dry_run())
        self.upgrade()
        self.assert_delivered(B)
        self.assertEqual(self.recorded(), "v97.0.1")

    def test_d_an_owners_file_whose_name_is_not_ascii(self):
        mine = "design/café.md"
        self.owner_writes(mine, "the owner's own file\n")
        self.template("v97.0.1", B)
        self.assertEqual(self.under("file(s) you added are not in the template", self.dry_run()), [mine])
        self.upgrade()
        self.assert_delivered(B)
        self.assertEqual((self.inst / mine).read_text(), "the owner's own file\n")

    def test_e_a_stop_after_a_release_renamed_a_file_puts_both_halves_back(self):
        self.owner_edits(A)
        self.template("v97.0.1", A)
        self.upgrade()
        (self.src / C).rename(self.src / ADDED)
        self.release("v97.0.2")
        meta = self.inst / "_meta"
        self.addCleanup(os.chmod, meta, meta.stat().st_mode)
        os.chmod(meta, 0o555)                                  # the earlier record cannot be taken out
        code, out = self.apply()
        self.assertEqual(code, 1, out)
        self.assertIn("❌ Upgrade stopped", out)
        self.assertEqual(git(self.inst, "status", "--porcelain"), "")
        self.assertTrue((self.inst / C).exists())
        self.assertFalse((self.inst / ADDED).exists())

    def test_f_the_record_is_read_whatever_encoding_git_log_prints(self):
        self.owner_sets(i18n_logOutputEncoding="UTF-16")
        self.owner_edits(A)
        self.template("v97.0.1", A, B)
        self.upgrade()
        self.template("v97.0.2", B)
        self.assertEqual(self.for_review(self.dry_run()), [A])

    def test_g_a_removal_recorded_in_the_first_commit_is_found(self):
        """All history squashed under the upgrade's own subject: the record is in the root commit."""
        self.owner_sets(log_showRoot="false")
        self.owner_edits(A)
        self.template("v97.0.1", A, drop=REMOVED)
        self.upgrade()
        subject = git(self.inst, "log", "-1", "--format=%s").strip()
        root = git(self.inst, "commit-tree", "HEAD^{tree}", "-m", subject).strip()
        git(self.inst, "reset", "-q", "--hard", root)
        self.template("v97.0.2", add=REMOVED)
        self.assertEqual(self.for_review(self.dry_run()), [A])


if __name__ == "__main__":
    unittest.main()
