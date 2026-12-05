"""Tests for .githooks/pre-push, the private-words guard. Standard library only.
Each test builds a scratch clone, a scratch 'public' remote and a scratch word list."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent.parent / ".githooks" / "pre-push"
# A made-up address in a private word's domain. Written in two parts so the repo's CI email scan
# (an allow-list of addresses) does not read it as a real one.
PRIVATE_EMAIL = "steve" + "@zq9.example"
GIT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.public, self.backup, self.repo, self.home = t / "public.git", t / "backup.git", t / "repo", t / "home"
        self.words = t / "private-words.txt"
        self.env = dict(os.environ, HOME=str(self.home), PERMA_PRIVATE_WORDS=str(self.words), **GIT)
        for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "PERMA_PUSH_PRIVATE_OK"):
            self.env.pop(k, None)
        self.home.mkdir()
        for bare in (self.public, self.backup):
            self.git("init", "-q", "--bare", str(bare), cwd=t)
        self.git("init", "-q", "-b", "main", str(self.repo), cwd=t)
        (self.repo / ".githooks").mkdir()
        (self.repo / ".githooks" / "pre-push").write_text(HOOK.read_text())
        (self.repo / ".githooks" / "pre-push").chmod(0o755)
        (self.repo / "runtime").mkdir()
        (self.repo / "runtime" / ".update-source").write_text(f"{self.public}\n")
        self.git("config", "core.hooksPath", ".githooks")
        self.git("remote", "add", "origin", str(self.public))
        self.git("remote", "add", "backup", str(self.backup))
        self.words.write_text("# customers\nAcme Widgets\n\n\\bzq9\\b\n")
        self.commit("init", {"README.md": "hello\n"})
        self.assertEqual(self.push()[0], 0)

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, cwd=None, check=True):
        return subprocess.run(["git", *args], cwd=str(cwd or self.repo), capture_output=True, text=True,
                              env=self.env, check=check)

    def commit(self, message, files):
        for path, text in files.items():
            p = self.repo / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def push(self, *args, remote="origin", ref="main", env=None):
        p = subprocess.run(["git", "push", "-q", *args, remote, ref], cwd=str(self.repo), capture_output=True,
                           text=True, env=dict(self.env, **(env or {})))
        return p.returncode, p.stdout + p.stderr

    def on_public(self, ref="main"):
        return self.git("--git-dir", str(self.public), "rev-parse", "--verify", "-q", ref, check=False).stdout.strip()

    def head(self):
        return self.git("rev-parse", "HEAD").stdout.strip()


class TestGuard(Fixture):
    def test_a_clean_push_goes_through(self):
        self.commit("add a thing", {"a.txt": "nothing private\n"})
        self.assertEqual(self.push()[0], 0)
        self.assertEqual(self.on_public(), self.head())

    def test_a_private_word_in_an_added_line_stops_the_push(self):
        before = self.on_public()
        self.commit("add notes", {"notes.md": "one\nwe met ACME widgets today\nthree\n"})
        code, out = self.push()
        self.assertEqual(code, 1)
        self.assertIn("STOPPED", out)
        self.assertIn("acme widgets today".lower(), out.lower())
        self.assertEqual(self.on_public(), before)

    def test_in_a_commit_message_a_file_name_and_a_branch_name(self):
        self.commit("for Acme Widgets", {"a.txt": "x\n"})
        self.assertIn("message:", self.push()[1])
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.commit("add a file", {"docs/acme widgets.md": "x\n"})
        self.assertEqual(self.push()[0], 1)
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.commit("fine", {"b.txt": "x\n"})
        self.git("branch", "zq9")
        code, out = self.push(ref="zq9")
        self.assertEqual(code, 1)
        self.assertIn("ref name: refs/heads/zq9", out)

    def test_a_pattern_is_a_regular_expression_and_matches_whole_words_when_told_to(self):
        self.commit("a", {"a.txt": "the code zq9x is not the word\n"})
        self.assertEqual(self.push()[0], 0)
        self.commit("b", {"b.txt": "but zq9 is\n"})
        self.assertEqual(self.push()[0], 1)

    def test_a_removed_line_does_not_stop_a_push(self):
        self.words.write_text("")
        self.commit("slipped in", {"a.txt": "Acme Widgets\nkeep\n"})
        self.assertEqual(self.push()[0], 0)
        self.words.write_text("Acme Widgets\n")
        self.commit("take the word out", {"a.txt": "keep\n"})
        self.assertEqual(self.push()[0], 0)

    def test_every_new_commit_is_read_not_only_the_last(self):
        self.commit("first", {"a.txt": "Acme Widgets\n"})
        self.commit("second", {"b.txt": "clean\n"})
        self.assertEqual(self.push()[0], 1)

    def test_a_new_branch_is_checked_from_where_it_leaves_the_remote(self):
        self.git("checkout", "-q", "-b", "feature")
        self.commit("on a branch", {"c.txt": "Acme Widgets\n"})
        self.assertEqual(self.push(ref="feature")[0], 1)
        self.assertEqual(self.on_public("feature"), "")

    def test_a_push_somewhere_else_is_not_looked_at(self):
        self.commit("private notes", {"notes.md": "Acme Widgets\n"})
        self.assertEqual(self.push(remote="backup")[0], 0)

    def test_no_list_or_an_empty_list_does_nothing(self):
        self.commit("x", {"a.txt": "Acme Widgets\n"})
        self.words.write_text("# only a comment\n\n")
        self.assertEqual(self.push()[0], 0)
        self.commit("y", {"b.txt": "Acme Widgets again\n"})
        self.words.unlink()
        self.assertEqual(self.push()[0], 0)

    def test_the_owner_can_push_once_on_purpose(self):
        self.commit("x", {"a.txt": "Acme Widgets\n"})
        code, out = self.push(env={"PERMA_PUSH_PRIVATE_OK": "1"})
        self.assertEqual(code, 0)
        self.assertIn("pushing anyway", out)
        self.assertEqual(self.on_public(), self.head())

    def test_the_same_repository_written_another_way_still_counts(self):
        (self.repo / "runtime" / ".update-source").write_text("https://Example/Owner/Repo.git\n")
        self.git("remote", "set-url", "origin", "git@example:owner/repo")
        self.commit("x", {"a.txt": "Acme Widgets\n"})
        p = subprocess.run([str(self.repo / ".githooks" / "pre-push"), "origin", "git@example:owner/repo"],
                           cwd=str(self.repo), capture_output=True, text=True, env=self.env,
                           input=f"refs/heads/main {self.head()} refs/heads/main {self.on_public()}\n")
        self.assertEqual(p.returncode, 1, p.stderr)

    def test_a_pattern_grep_cannot_read_stops_the_push_and_says_so(self):
        self.words.write_text("broken[\n")
        self.commit("x", {"a.txt": "clean\n"})
        code, out = self.push()
        self.assertEqual(code, 1)
        self.assertIn("holds a pattern grep cannot read", out)

    def test_deleting_a_remote_branch_is_allowed(self):
        self.git("branch", "old")
        self.assertEqual(self.push(ref="old")[0], 0)
        self.assertEqual(self.push("--delete", ref="old")[0], 0)

    # -- a force push over a remote tip this clone does not have (review 2026-12-04, S-1) --
    def move_public_elsewhere(self):
        """Another clone moves the public branch, as the host's 'Update branch' button would. This
        clone does not fetch, so it never sees the new tip."""
        other = Path(self.tmp.name) / "other"
        self.git("clone", "-q", "-b", "main", str(self.public), str(other), cwd=self.tmp.name)
        (other / "elsewhere.txt").write_text("moved on the host\n")
        self.git("add", "-A", cwd=other)
        self.git("commit", "-qm", "moved elsewhere", cwd=other)
        self.git("push", "-q", "origin", "main", cwd=other)
        return self.on_public()

    def test_a_force_push_over_an_unfetched_remote_tip_is_still_checked(self):
        moved = self.move_public_elsewhere()
        self.commit("add notes", {"notes.md": "we met ACME widgets today\n"})
        code, out = self.push("--force")
        self.assertEqual(code, 1, out)
        self.assertIn("STOPPED", out)
        self.assertIn("acme widgets today", out.lower())
        self.assertEqual(self.on_public(), moved)

    def test_a_force_push_by_url_does_not_report_commits_already_public(self):
        """PR #50 review: a push naming the URL, not the remote, used to rescan the whole history."""
        self.commit("published on purpose", {"ok.md": "Acme Widgets, cleared to publish\n"})
        self.assertEqual(self.push(env={"PERMA_PUSH_PRIVATE_OK": "1"})[0], 0)
        self.move_public_elsewhere()
        self.commit("add a thing", {"a.txt": "nothing private\n"})
        code, out = self.push("--force", remote=str(self.public))
        self.assertEqual(code, 0, out)
        self.assertEqual(self.on_public(), self.head())

    def test_no_temporary_folder_stops_the_push(self):
        self.commit("add a thing", {"a.txt": "nothing private\n"})
        before = self.on_public()
        stubs = Path(self.tmp.name) / "bin"
        stubs.mkdir()
        (stubs / "mktemp").write_text("#!/bin/sh\nexit 1\n")   # mktemp fails
        (stubs / "mktemp").chmod(0o755)
        code, out = self.push(env={"PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"})
        self.assertEqual(code, 1, out)
        self.assertIn("Could not make a temporary folder", out)
        self.assertEqual(self.on_public(), before)

    def test_a_clean_force_push_over_an_unfetched_remote_tip_goes_through(self):
        self.move_public_elsewhere()
        self.commit("add a thing", {"a.txt": "nothing private\n"})
        code, out = self.push("--force")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.on_public(), self.head())


    # -- names with no "+++" line, tag messages, the words file (review 2026-12-04, S-10 and S-12) --
    def assert_stopped(self, *args, **kw):
        before = self.on_public(kw.get("ref", "main"))
        code, out = self.push(*args, **kw)
        self.assertEqual(code, 1, out)
        self.assertIn("STOPPED", out)
        self.assertEqual(self.on_public(kw.get("ref", "main")), before)
        return out

    def test_a_rename_to_a_private_name_is_stopped(self):
        self.commit("add a plan", {"plan.md": "the rollout plan\n"})
        self.assertEqual(self.push()[0], 0)
        self.git("mv", "plan.md", "zq9-rollout-plan.md")
        self.git("commit", "-qm", "rename")
        self.assertIn("file: zq9-rollout-plan.md", self.assert_stopped())

    def test_an_empty_file_with_a_private_name_is_stopped(self):
        self.commit("add", {"zq9-empty.md": ""})
        self.assertIn("file: zq9-empty.md", self.assert_stopped())

    def test_a_binary_file_with_a_private_name_is_stopped(self):
        (self.repo / "zq9-logo.png").write_bytes(b"\x89PNG\x00\x01\x02")
        self.git("add", "-A")
        self.git("commit", "-qm", "add a logo")
        self.assertIn("file: zq9-logo.png", self.assert_stopped())

    def test_a_rename_that_takes_a_private_name_away_goes_through(self):
        self.commit("published on purpose", {"zq9.md": "x\n"})
        self.assertEqual(self.push(env={"PERMA_PUSH_PRIVATE_OK": "1"})[0], 0)
        self.git("mv", "zq9.md", "plain.md")
        self.git("commit", "-qm", "rename")
        code, out = self.push()
        self.assertEqual(code, 0, out)

    def test_an_annotated_tag_message_is_read(self):
        self.git("tag", "-a", "v1", "-m", "release for Acme Widgets")
        out = self.assert_stopped(ref="v1")
        self.assertIn("tag message: release for Acme Widgets", out)
        self.git("tag", "-a", "v2", "-m", "a plain release")
        self.assertEqual(self.push(ref="v2")[0], 0)

    def test_a_words_file_with_windows_line_endings_still_works(self):
        self.words.write_bytes(b"# customers\r\nAcme Widgets\r\n\r\n\\bzq9\\b\r\n")
        self.commit("add notes", {"notes.md": "we met Acme Widgets today\n"})
        self.assert_stopped()
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.commit("add notes", {"notes.md": "about zq9\n"})
        self.assert_stopped()

    def test_the_default_words_file_follows_perma_dir(self):
        perma = Path(self.tmp.name) / "elsewhere"
        (perma / "_personal").mkdir(parents=True)
        self.words.rename(perma / "_personal" / "private-words.txt")
        del self.env["PERMA_PRIVATE_WORDS"]
        self.env["PERMA_DIR"] = str(perma)
        self.commit("add notes", {"notes.md": "we met Acme Widgets today\n"})
        self.assert_stopped()

    # -- PR #56 review: identities, a byte-order mark, a textconv driver --
    def test_the_author_and_committer_are_read(self):
        for who in ("AUTHOR", "COMMITTER"):
            with self.subTest(who=who):
                self.env[f"GIT_{who}_EMAIL"] = PRIVATE_EMAIL
                self.commit("plain", {"a.txt": who + "\n"})
                self.assertIn(f"{who.lower()}: ", self.assert_stopped())
                self.git("reset", "-q", "--hard", "HEAD~1")
                self.env[f"GIT_{who}_EMAIL"] = "t@t"

    def test_the_tagger_is_read(self):
        self.env.update(GIT_COMMITTER_EMAIL=PRIVATE_EMAIL)
        self.git("tag", "-a", "v1", "-m", "a plain release")
        self.assertIn("tagger: ", self.assert_stopped(ref="v1"))

    def test_a_words_file_starting_with_a_byte_order_mark_still_works(self):
        self.words.write_bytes(b"\xef\xbb\xbfAcme Widgets\n")
        self.commit("add notes", {"notes.md": "we met Acme Widgets today\n"})
        self.assert_stopped()

    def test_a_textconv_driver_does_not_hide_added_lines(self):
        (self.repo / ".git" / "info" / "attributes").write_text("*.md diff=hide\n")
        self.git("config", "diff.hide.textconv", "true")
        self.commit("add notes", {"notes.md": "we met Acme Widgets today\n"})
        self.assert_stopped()

if __name__ == "__main__":
    unittest.main()
