"""These git settings, and a file name that is not ASCII, do not change what an upgrade does (W8). update.sh
reads what git prints, and git prints by the owner's settings. So every git call of the script runs
through one function, which fixes the settings a reading depends on and keeps them away from the owner's
hooks. Each case puts the setting in the test's own temporary home; the others need none, because git's
defaults are enough. Standard library only; the fixture is shared with test_update_failures_reported.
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

    def an_older_update_sh_is_seen(self):
        """The older script delivered v97.0.2 and left the record of v97.0.1 behind, so it is not used."""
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

    def test_b_an_older_update_sh_is_seen_whatever_kind_of_pattern_grep_reads(self):
        self.owner_sets(grep_patternType="extended")
        self.an_older_update_sh_is_seen()

    def test_b_an_older_update_sh_is_seen_with_extended_patterns_on(self):
        self.owner_sets(grep_extendedRegexp="true")
        self.an_older_update_sh_is_seen()

    def the_latest_release_is_named_and_delivered(self):
        self.template("v97.0.1", B)
        self.assertIn("latest: v97.0.1\n", self.dry_run())
        self.upgrade()
        self.assert_delivered(B)
        self.assertEqual(self.recorded(), "v97.0.1")

    def test_c_the_latest_release_when_git_prints_lists_in_columns(self):
        self.owner_sets(column_ui="always")
        self.the_latest_release_is_named_and_delivered()

    def test_c_the_latest_release_when_git_prints_tags_in_columns(self):
        self.owner_sets(column_tag="always")
        self.the_latest_release_is_named_and_delivered()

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

    # What the script fixes for its own reading must not reach the owner's hooks (review of W8, F1).
    def test_h_the_people_rule_hook_still_reads_a_renamed_document_as_renamed(self):
        """The owner already has the flagged line; the release only renames its file."""
        old, new = "docs/flagged.md", "docs/renamed.md"
        (self.src / old).write_text("filler\n" * 40 + "he is lazy\n")
        self.release("v97.0.1")
        git(self.inst, "fetch", "-q", "--tags", str(self.src))
        git(self.inst, "reset", "-q", "--hard", "v97.0.1")
        (self.src / old).rename(self.src / new)
        self.release("v97.0.2")
        self.upgrade()
        self.assert_delivered(new)
        self.assertEqual(git(self.inst, "status", "--porcelain"), "")

    def test_i_no_hook_gets_a_setting_from_the_script(self):
        log = self.home / "hooks.log"
        names = ("prepare-commit-msg", "commit-msg", "post-commit", "post-checkout", "post-index-change",
                 "reference-transaction")
        self.owner_edits(A)
        self.template("v97.0.1", A, B, drop=REMOVED)
        self.template("v97.0.2", B, C)
        for name in names:
            hook = self.inst / ".githooks" / name
            hook.write_text(f'#!/bin/sh\necho "{name} $GIT_CONFIG_PARAMETERS" >> "{log}"\n')
            hook.chmod(0o755)
        git(self.inst, "config", "core.hooksPath", ".githooks")
        os.utime(self.inst / B, (0, 0))                        # so that git refreshes its index in a diff
        self.upgrade()
        self.assertEqual(sorted(set(log.read_text().splitlines())), sorted(f"{name} " for name in names))


if __name__ == "__main__":
    unittest.main()
