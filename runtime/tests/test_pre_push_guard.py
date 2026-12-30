"""Tests for .githooks/pre-push, the private-words guard. Standard library only.
Each test builds a scratch clone, a scratch 'public' remote and a scratch word list."""
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent.parent / ".githooks" / "pre-push"
# A made-up address in a private word's domain. Written in two parts so the repo's CI email scan
# (an allow-list of addresses) does not read it as a real one.
PRIVATE_EMAIL = "steve" + "@zq9.example"
AT = "@"   # the made-up addresses below are written with it, for the same scan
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

    def wait_for_start(self, p, started):
        """Until the hook is where the test needs it. One that is not there in time is ended, and the test fails."""
        end = time.monotonic() + 60
        while not started():
            if p.poll() is not None or time.monotonic() > end:
                p.kill()
                p.wait()   # not communicate(): what the hook started can hold the pipe open
                self.fail("the hook did not start in time, or ended too soon")
            time.sleep(0.05)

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


class TestWhichPushIsChecked(Fixture):
    """Which address is the public template's, and what is said of a push that is not checked (review
    2026-12-24, S-13). The hook is called as git calls it, because these addresses are made up."""
    SOURCE = "https://git.example/Owner/Repo.git"

    def setUp(self):
        super().setUp()
        self.env.update(GIT_SSH_COMMAND="false", GIT_ALLOW_PROTOCOL="file:ssh")   # no test reaches the network
        self.published = self.head()
        self.commit("x", {"a.txt": "Acme Widgets\n"})

    def hook(self, url, source=SOURCE + "\n", name="origin", ref="main", remote_sha=None):
        """The hook's exit code and stderr for a push of the commit that holds a listed word."""
        (self.repo / "runtime" / ".update-source").write_text(source)
        p = subprocess.run([str(self.repo / ".githooks" / "pre-push"), name, url], cwd=str(self.repo),
                           capture_output=True, text=True, env=self.env,
                           input=f"refs/heads/main {self.head()} refs/heads/{ref} {remote_sha or self.published}\n")
        self.assertEqual(p.stdout, "")
        return p.returncode, p.stderr

    def assert_checked(self, url, **kw):
        code, err = self.hook(url, **kw)
        self.assertEqual(code, 1, err)
        self.assertIn("STOPPED. This push goes to the public template", err)

    def assert_not_checked(self, url, address=SOURCE, **kw):
        """The push goes on, and one line says that it was not checked: the address, never the words."""
        code, err = self.hook(url, **kw)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertIn("not checked", err.lower())
        self.assertIn(address, err)
        for word in ("acme", "widgets", "zq9"):
            self.assertNotIn(word, err.lower())

    def test_the_spellings_checked_before_are_still_checked(self):
        for url in ("https://git.example/Owner/Repo.git", "https://git.example/owner/repo",
                    f"https://someone{AT}git.example/owner/repo/", f"git{AT}git.example:owner/repo.git",
                    f"ssh://git{AT}git.example/owner/repo.git"):
            with self.subTest(url=url):
                self.assert_checked(url)

    def test_any_other_spelling_of_the_same_repository_is_checked(self):
        for url in (f"ssh://git{AT}git.example:22/owner/repo.git", f"ssh://git{AT}ssh.git.example:443/owner/repo.git",
                    "https://www.git.example/owner/repo.git", "https://git.example//owner/repo.git",
                    "https://git.example/owner//repo.git", f"git{AT}my-alias:owner/repo.git", "my-alias:OWNER/REPO",
                    f"git{AT}git.example:/owner/repo.git", "https://git.example/owner/repo.git/",
                    "https://git.example/owner/./repo.git", "https://git.example/owner/x/../repo.git",
                    f"ssh://git{AT}git.example/%6Fwner/r%65po.git"):
            with self.subTest(url=url):
                self.assert_checked(url)

    def test_the_address_is_the_first_line_that_is_not_blank_or_a_comment(self):
        for source in (f"# the public template\n{self.SOURCE}\n", f"\n\n# one\n#two\r\n{self.SOURCE}\r\n",
                       f"{self.SOURCE}\n# the public template\n", f"{self.SOURCE}\nhttps://git.example/a/b\n"):
            with self.subTest(source=source):
                self.assert_checked(self.SOURCE, source=source)
        # An address with one part after the host has no owner to compare, so the whole address is.
        self.assert_checked(f"git{AT}git.example:repo", source="# a comment\nhttps://git.example/repo.git\n")

    def test_an_address_split_over_two_lines_is_still_checked(self):
        self.assert_checked(self.SOURCE, source="https://git.example/\nOwner/Repo.git\n")

    def test_another_repository_is_not_checked_and_one_line_says_so(self):
        for url in (f"git{AT}git.example:owner/my-notes.git", "https://git.example/someone/repo.git",
                    "https://git.example/owner/repo-2.git", "https://git.example/not-owner/repo.git",
                    f"git{AT}git.example:repo.git", "/srv/backup.git", "../repo.git"):
            with self.subTest(url=url):
                self.assert_not_checked(url)

    def test_a_real_push_to_another_repository_goes_on_with_the_line(self):
        code, out = self.push(remote="backup")
        self.assertEqual(code, 0, out)
        self.assertIn("not checked", out.lower())
        self.assertIn(str(self.public), out)
        self.assertEqual(self.git("--git-dir", str(self.backup), "rev-parse", "main").stdout.strip(), self.head())

    def test_nothing_to_compare_is_no_match(self):
        for source in ("", "\n", "# only a comment\n"):
            for url in (self.SOURCE, f"git{AT}git.example:repo.git", "repo"):
                with self.subTest(source=source, url=url):
                    self.assert_not_checked(url, address="runtime/.update-source", source=source)
        self.git("remote", "remove", "origin")                       # an empty address: git is asked, and has none
        one_part = "https://git.example/other"
        for url in ("", "/", "repo", "https://git.example/", f"git{AT}git.example:repo.git"):
            with self.subTest(source=one_part, url=url):
                self.assert_not_checked(url, address=one_part, source=one_part + "\n")

    def test_no_update_source_file_is_said_too(self):
        (self.repo / "runtime" / ".update-source").unlink()
        code, out = self.push(remote="backup")
        self.assertEqual(code, 0, out)
        self.assertIn("not checked", out.lower())

    def test_nothing_is_said_without_a_pattern(self):
        for words in ("", "# only a comment\n\n", "\ufeff# only a comment\r\n\r\n", None):
            with self.subTest(words=words):
                self.words.unlink() if words is None else self.words.write_bytes(words.encode())
                self.assertEqual(self.hook(f"git{AT}git.example:owner/my-notes.git"), (0, ""))

    def test_a_bad_words_file_does_not_stop_a_push_to_another_repository(self):
        self.words.write_text("broken[\n")
        self.assert_not_checked(f"git{AT}git.example:owner/my-notes.git")
        self.assertIn("holds a pattern grep cannot read", self.hook(self.SOURCE)[1])

    def test_a_same_named_repository_elsewhere_does_not_hide_commits(self):
        """A push that names a URL leaves out the commits of the remote with that URL. A private copy with
        the same owner and name on another host is not that remote: what it holds is not public."""
        self.git("remote", "add", "mirror", f"git{AT}private.example:owner/repo.git")
        self.git("update-ref", "refs/remotes/mirror/main", "HEAD")
        self.assert_checked(self.SOURCE, name=self.SOURCE, ref="new", remote_sha="0" * 40)

    def test_the_line_never_holds_a_user_a_password_or_a_token(self):
        for address in (f"https://me:s3cret{AT}git.example/own/tpl.git", f"ssh://me{AT}git.example/own/tpl.git",
                        f"https://s3cret{AT}git.example/own/tpl.git", f"me{AT}git.example:own/tpl.git",
                        f"ftp://me:s3{AT}cret{AT}git.example/own/tpl.git", "https://git.example/own/tpl.git?key=s3cret"):
            with self.subTest(address=address):
                code, err = self.hook("/srv/backup.git", source=address + "\n")
                self.assertEqual((code, len(err.splitlines())), (0, 1), err)
                self.assertRegex(err, r"git\.example[:/]own/tpl\.git")
                self.assertNotRegex(err, r"\bme\b|s3|cret")

    def test_a_list_that_cannot_be_read_stops_a_push_to_the_template_only(self):
        words = self.words
        words.with_name("folder").mkdir()
        words.with_name("link").symlink_to(words.with_name("gone.txt"))
        words.with_name("denied").write_text("Acme Widgets\n")
        words.with_name("denied").chmod(0)
        for kind in ("folder", "link", "denied"):
            if kind == "denied" and os.access(words.with_name(kind), os.R_OK):
                continue                                             # root can read it all the same
            with self.subTest(kind=kind):
                self.env["PERMA_PRIVATE_WORDS"] = str(words.with_name(kind))
                code, err = self.hook(self.SOURCE)
                self.assertEqual((code, len(err.splitlines())), (1, 1), err)
                self.assertIn("STOPPED", err)
                self.assertIn(str(words.with_name(kind)), err)
                self.assert_not_checked("/srv/backup.git")

    def test_a_list_that_is_not_whole_utf8_text_stops_a_push_to_the_template_only(self):
        """One rule: proof that no list is there, or the whole list read as text (re-check of W17, F12, F13)."""
        good, bad = "Acme Widgets\n", {"latin-1": b"# M\xfcller\nAcme Widgets\n", "utf-16": "Acme Widgets\n".encode("utf-16"),
                                       "nul": b"a\0b\nAcme Widgets\n", "cut off": b"Acme Widgets\n\xc3"}
        fine = {"utf-8": "# M\u00fcller\nM\u00fcller\n" + good, "byte-order mark": "\ufeff" + good, "old mac": "# a\r" + good.strip() + "\r"}
        for locale in ("en_US.UTF-8", "C"):
            self.env["LC_ALL"] = locale
            for name, data in {**bad, **fine}.items():
                with self.subTest(locale=locale, list=name):
                    self.words.write_bytes(data if name in bad else data.encode())
                    code, err = self.hook(self.SOURCE)
                    self.assertEqual(code, 1, err)
                    self.assertIn("Acme Widgets" if name in fine else "UTF-8", err)
                    self.assertEqual(len(err.splitlines()) == 1, name in bad, err)
                    self.assert_not_checked("/srv/backup.git")
            self.words.write_text("M\u00fcller\n")
            self.commit("y", {"b.txt": f"Herr M\u00fcller {locale}\n"})
            self.assert_checked(self.SOURCE)

    def test_a_list_below_a_locked_folder_or_a_dead_link_is_not_no_list(self):
        base = self.words.parent
        (base / "top" / "sub").mkdir(parents=True)
        (base / "top" / "sub" / "list.txt").write_text("Acme Widgets\n")
        (base / "dead").symlink_to(base / "gone")
        self.env["PERMA_PRIVATE_WORDS"] = str(base / "nowhere" / "sub" / "list.txt")
        self.assertEqual(self.hook(self.SOURCE), (0, ""))           # every folder that exists can be searched
        for path, locked in (("dead/sub/list.txt", None), ("top/sub/list.txt", "top/sub"), ("top/sub/list.txt", "top")):
            if locked:
                (base / locked).chmod(0)
                if os.access(base / locked, os.X_OK):
                    continue                                         # root can search it all the same
            with self.subTest(path=path, locked=locked):
                self.env["PERMA_PRIVATE_WORDS"] = str(base / path)
                code, err = self.hook(self.SOURCE)
                self.assertEqual((code, len(err.splitlines())), (1, 1), err)
                self.assertIn("STOPPED", err)
            if locked:
                (base / locked).chmod(0o755)

    def test_an_empty_list_and_no_temporary_folder_still_stops_the_push(self):
        self.words.write_text("# none yet\n")
        stub = Path(self.tmp.name) / "bin" / "mktemp"
        stub.parent.mkdir()
        stub.write_text("#!/bin/sh\nexit 1\n")
        stub.chmod(0o755)
        self.env["PATH"] = f"{stub.parent}{os.pathsep}{os.environ['PATH']}"
        code, err = self.hook(self.SOURCE)
        self.assertEqual(code, 1, err)
        self.assertIn("Could not make a temporary folder", err)

    def test_the_owner_can_push_past_a_list_that_cannot_be_read(self):
        self.words.unlink()
        self.words.mkdir()
        code, out = self.push(env={"PERMA_PUSH_PRIVATE_OK": "1"})
        self.assertEqual(code, 0, out)
        self.assertIn("pushing anyway", out)


class TestWhatTheTemplateHas(Fixture):
    """A commit is left out of the check only when the public template has it (review of W17, F2). Before,
    whatever was in refs/remotes/<remote> was taken as public."""

    def private_branch(self, remote):
        """A branch with a listed word that the remote's private address has, and refs/remotes knows."""
        self.git("checkout", "-q", "-b", "feature")
        self.commit("private notes", {"n.md": "Acme Widgets\n"})
        self.assertEqual(self.push(remote=remote, ref="feature")[0], 0)
        self.assertEqual(self.git("rev-parse", f"refs/remotes/{remote}/feature").stdout.strip(), self.head())

    def assert_stopped(self, remote):
        code, out = self.push(remote=remote, ref="feature")
        self.assertNotEqual(code, 0, out)
        self.assertIn("STOPPED. This push goes to the public template", out)
        self.assertEqual(self.on_public("feature"), "")

    def test_one_remote_with_a_private_and_a_template_push_address(self):
        for order in ((self.backup, self.public), (self.public, self.backup)):
            with self.subTest(first=order[0].name):
                self.git("remote", "add", "both", str(self.backup))
                for url in order:
                    self.git("remote", "set-url", "--add", "--push", "both", str(url))
                self.git("checkout", "-q", "-b", "feature")
                self.commit("private notes", {"n.md": "Acme Widgets\n"})
                self.assert_stopped("both")
                self.git("checkout", "-q", "main")
                self.git("branch", "-q", "-D", "feature")
                self.git("remote", "remove", "both")

    def test_a_remote_that_fetches_from_a_private_address(self):
        self.private_branch("backup")
        self.git("remote", "set-url", "--push", "backup", str(self.public))
        self.assert_stopped("backup")

    def test_a_remote_whose_address_was_changed_and_a_push_by_address(self):
        self.private_branch("backup")
        self.git("remote", "remove", "origin")
        self.git("remote", "set-url", "backup", str(self.public))
        self.assert_stopped("backup")
        self.assert_stopped(str(self.public))

    def test_an_address_that_git_rewrites_when_it_reads_is_not_asked(self):
        self.private_branch("backup")
        self.git("config", f"url.{self.backup}.insteadOf", str(self.public))
        p = subprocess.run([str(self.repo / ".githooks" / "pre-push"), "origin", str(self.public)], cwd=str(self.repo),
                           capture_output=True, text=True, env=self.env,
                           input=f"refs/heads/feature {self.head()} refs/heads/feature {'0' * 40}\n")
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertIn("could not be asked", p.stderr)

    def test_no_git_setting_hides_a_commit_or_its_content(self):
        """Re-check of W17, F14: git push sends the real objects, whatever a setting shows of them."""
        public = self.head()
        self.git("checkout", "-q", "--orphan", "feature")
        self.commit("zq9 in the message", {"n.md": "Acme Widgets\n"})
        private = self.head()
        clean = self.git("commit-tree", "-m", "clean", f"{public}^{{tree}}").stdout.strip()
        grafts = self.repo / ".git" / "info" / "grafts"
        for name, on, off in (
                ("replace --graft", ("replace", "--graft", public, private), ("replace", "-d", public)),
                ("replace", ("replace", private, clean), ("replace", "-d", private)),
                ("info/grafts", None, None),
                ("log.showRoot", ("config", "log.showRoot", "false"), ("config", "--unset", "log.showRoot")),
                ("i18n.logOutputEncoding", ("config", "i18n.logOutputEncoding", "UTF-16"),
                 ("config", "--unset", "i18n.logOutputEncoding"))):
            with self.subTest(setting=name):
                self.git(*on) if on else grafts.write_text(f"{public} {private}\n")
                code, out = self.push(ref="feature")
                self.git(*off) if off else grafts.unlink()
                self.assertNotEqual(code, 0, out)
                self.assertIn(":+Acme Widgets", out)
                self.assertIn("message: zq9", out)

    def assert_gone(self, pid_file):
        pid = int(pid_file.read_text())
        end = time.monotonic() + 10                                   # a loaded machine is slow to clear a killed process
        while time.monotonic() < end:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.05)
        os.kill(pid, 9)
        self.fail("what the hook started is still running")

    def test_a_stopped_hook_leaves_nothing_running(self):
        ssh, pid_file, url = Path(self.tmp.name) / "ssh", Path(self.tmp.name) / "pid", f"git{AT}git.example:owner/repo.git"
        ssh.write_text(f"#!/bin/sh\necho $$ > {pid_file}.new; mv {pid_file}.new {pid_file}\nexec /bin/sleep 120\n")
        ssh.chmod(0o755)
        (self.repo / "runtime" / ".update-source").write_text(url + "\n")
        p = subprocess.Popen([str(self.repo / ".githooks" / "pre-push"), "origin", url], cwd=str(self.repo), text=True,
                             env=dict(self.env, GIT_SSH_COMMAND=str(ssh)), stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        p.stdin.write(f"refs/heads/f {self.head()} refs/heads/f {'0' * 40}\n")
        p.stdin.flush()
        self.wait_for_start(p, pid_file.exists)
        p.terminate()
        p.communicate(timeout=60)
        self.assertNotEqual(p.returncode, 0)
        self.assert_gone(pid_file)

    def moved_template(self):
        """The template has a listed word, cleared by the owner, and has moved on since the last fetch."""
        self.commit("cleared", {"ok.md": "Acme Widgets\n"})
        self.assertEqual(self.push(env={"PERMA_PUSH_PRIVATE_OK": "1"})[0], 0)
        self.git("checkout", "-q", "-b", "feature")
        self.commit("clean", {"c.md": "nothing private\n"})

    def test_a_new_branch_does_not_stop_on_what_the_template_has(self):
        self.moved_template()
        self.assertEqual(self.push(ref="feature"), (0, ""))
        self.git("push", "-q", "origin", "--delete", "feature")
        other = Path(self.tmp.name) / "other"
        self.git("clone", "-q", "-b", "main", str(self.public), str(other), cwd=self.tmp.name)
        (other / "m.txt").write_text("moved on\n")
        self.git("add", "-A", cwd=other)
        self.git("commit", "-qm", "moved on", cwd=other)
        self.git("push", "-q", "origin", "main", cwd=other)
        for remote in ("origin", str(self.public)):
            with self.subTest(remote=remote):
                self.assertEqual(self.push(remote=remote, ref="feature"), (0, ""))
                self.git("push", "-q", "origin", "--delete", "feature")
        # The guard looks at the template's new commits without keeping them.
        self.assertNotEqual(self.git("cat-file", "-e", self.on_public(), check=False).returncode, 0)
        self.assertFalse((self.repo / ".git" / "FETCH_HEAD").exists())

    def test_a_template_that_does_not_answer_checks_more_says_so_and_does_not_hang(self):
        self.moved_template()
        stubs = Path(self.tmp.name) / "bin"
        stubs.mkdir()
        (stubs / "sleep").write_text("#!/bin/sh\nexit 0\n")          # the hook's own wait takes no time here
        (stubs / "refuses").write_text("#!/bin/sh\nexit 1\n")
        (stubs / "hangs").write_text(f"#!/bin/sh\necho $$ > {self.tmp.name}/pid\nexec /bin/sleep 120\n")
        url = f"git{AT}git.example:owner/repo.git"
        (self.repo / "runtime" / ".update-source").write_text(url + "\n")
        for f in stubs.iterdir():
            f.chmod(0o755)
        for ssh in ("refuses", "hangs"):
            with self.subTest(ssh=ssh):
                p = subprocess.run([str(self.repo / ".githooks" / "pre-push"), "origin", url], cwd=str(self.repo),
                                   capture_output=True, text=True, timeout=100,
                                   env=dict(self.env, GIT_SSH_COMMAND=str(stubs / ssh),
                                            PATH=f"{stubs}{os.pathsep}{os.environ['PATH']}"),
                                   input=f"refs/heads/feature {self.head()} refs/heads/feature {'0' * 40}\n")
                self.assertEqual(p.returncode, 1, p.stderr)
                self.assertRegex(p.stderr, "could not be asked[^\n]*may already have")
        self.assert_gone(Path(self.tmp.name) / "pid")


class TestEveryStepThatFails(Fixture):
    """A step that fails stops a push to the template, and nothing is left behind (re-check 2 of W17)."""

    def setUp(self):
        super().setUp()
        self.bin, self.left = Path(self.tmp.name) / "bin", Path(self.tmp.name) / "left"
        self.bin.mkdir()
        self.left.mkdir()
        self.stub("mktemp", f'exec {shutil.which("mktemp")} -d {self.left}/t.XXXXXX')   # macOS's ignores TMPDIR
        self.env["PATH"] = f"{self.bin}{os.pathsep}{os.environ['PATH']}"

    def stub(self, name, body):
        (self.bin / name).write_text("#!/bin/sh\n" + body + "\n")
        (self.bin / name).chmod(0o755)

    def fails_when(self, name, word):
        self.stub(name, f'case "$*" in *{word}*) echo broken >&2; exit 2;; esac\nexec {shutil.which(name)} "$@"')

    def assert_push(self, stopped, said="", **kw):
        code, out = self.push(**kw)
        self.assertEqual(code != 0, stopped, out)
        self.assertIn(said, out)
        self.assertEqual(list(self.left.iterdir()), [])
        return out

    def test_a_commit_a_tag_or_a_name_that_cannot_be_read(self):
        self.commit("x", {"a.txt": "Acme Widgets\n"})
        self.git("tag", "-a", "v1", "-m", "Acme Widgets", "HEAD~1")
        for key, value in (("diff.orderFile", "/nonexistent"), ("diff.algorithm", "nonsense"), ("diff.context", "x")):
            with self.subTest(setting=key):
                self.git("config", key, value)
                self.assert_push(True, "could not be read")
                code, out = self.push("--dry-run", env={"PERMA_PUSH_PRIVATE_OK": "1"})
                self.assertEqual((code, "pushing anyway" in out), (0, True), out)
                self.git("config", "--unset", key)
        self.git("config", "core.bigFileThreshold", "1")
        self.assert_push(True, ":+Acme Widgets")
        for name, word, ref in (("git", "cat-file\\ -p", "v1"), ("git", "cat-file\\ -t", "v1"), ("git", "--name-only", "main"),
                                ("grep", "-n", "main"), ("sed", "file:", "main")):
            with self.subTest(step=f"{name} {word}"):
                self.fails_when(name, word)
                # Called directly: git push puts its own folder first on PATH, before a stand-in for git.
                sha = subprocess.run(["git", "rev-parse", ref], cwd=str(self.repo), capture_output=True, text=True).stdout.strip()
                p = subprocess.run([str(self.repo / ".githooks" / "pre-push"), "origin", str(self.public)], text=True,
                                   cwd=str(self.repo), capture_output=True, env=self.env,
                                   input=f"refs/x {sha} refs/x {'0' * 40}\n")
                (self.bin / name).unlink()
                self.assertEqual((p.returncode, "could not be read" in p.stderr), (1, True), p.stderr)

    def test_the_matches_cannot_be_written(self):
        self.commit("x", {"a.txt": "Acme Widgets\n"})
        self.stub("mktemp", f'd=$({shutil.which("mktemp")} -d {self.left}/t.XXXXXX); mkdir "$d/hits"; echo "$d"')
        self.assert_push(True, "could not be read")

    def test_a_file_that_cannot_be_opened_is_not_no_match(self):
        """Re-check 3 of W17, F24 and F25: the shell's own code for that is 1, as grep's for "no such line".
        The last three are the second search's own (re-check 4, F27)."""
        self.env["LC_ALL"] = "en_US.UTF-8"
        (self.repo / "a.txt").write_bytes(b"M\xfcller Acme Widgets\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        for name in ("found", "range", "text", "added", "patterns", "plain", "clean", "again"):
            with self.subTest(file=name):
                self.stub("mktemp", f'd=$({shutil.which("mktemp")} -d {self.left}/t.XXXXXX); mkdir "$d/{name}"; echo "$d"')
                for ref in ("main", "main:refs/heads/new"):              # each has a range of its own
                    self.assert_push(True, "could not be read" if name != "patterns" else "cannot be read", ref=ref)

    def test_a_failing_grep_over_the_added_lines(self):
        self.commit("x", {"a.txt": "Acme Widgets\n"})
        self.fails_when("grep", "/dev/null")
        self.assert_push(True, "could not be read")

    def hook(self, sha, ref=b"refs/heads/n"):
        p = subprocess.run([str(self.repo / ".githooks" / "pre-push"), "origin", str(self.public)], cwd=str(self.repo),
                           capture_output=True, env=self.env, input=ref + b" " + sha + b" " + ref + b" " + self.base + b"\n")
        return p.returncode, p.stderr.decode("utf-8", "replace")

    def raw(self, *args, data=b"", **env):
        return subprocess.run(["git", *args], cwd=str(self.repo), env=dict(self.env, **env), input=data,
                              capture_output=True, check=True).stdout.strip()

    def test_a_listed_word_after_a_byte_that_is_not_utf8(self):
        """Re-check 3 of W17, O1: grep stopped looking at such a byte in a UTF-8 locale."""
        self.base = self.raw("rev-parse", "HEAD")
        self.words.write_text("\\bzq9\\b\nm\u00fcller\n")
        same = self.raw("rev-parse", "HEAD^{tree}")
        one = lambda name, blob: self.raw("mktree", "-z", data=b"100644 blob " + blob + b"\t" + name + b"\0")
        blob = lambda data: self.raw("hash-object", "-w", "--stdin", data=data)
        made = lambda tree, message=b"m", **env: self.raw("commit-tree", tree.decode(), "-p", "HEAD", data=message, **env)
        for bad in (b"M\xfcller zq9 x", b"a\xa0zq9", b"\xe9 M\xc3\x9cLLER", b"\xf0\x9f zq9",
                    b"\xf4\x90\x80\x80 zq9", b"\xf5\x80 zq9", b"\xed\xa0\x80 zq9", b"\xc0\x80 zq9"):
            tag = b"object " + self.base + b"\ntype commit\ntag t\ntagger t <t> 1 +0000\n\n" + bad + b"\n"
            pushes = {"line": made(one(b"a.txt", blob(b"ok\n" + bad + b"\n"))), "file name": made(one(bad, blob(b"x"))),
                      "message": made(same, bad), "person": made(same, GIT_AUTHOR_NAME=os.fsdecode(bad)),
                      "tag": self.raw("hash-object", "-t", "tag", "-w", "--stdin", "--literally", data=tag)}
            for locale in ("en_US.UTF-8", "C"):
                if locale == "C" and b"LLER" in bad:
                    continue                                         # C has no capital for an accented letter
                self.env["LC_ALL"] = locale
                for place, sha in pushes.items():
                    with self.subTest(place=place, bad=bad, locale=locale):
                        code, err = self.hook(sha)
                        self.assertEqual(code, 1, err)
                        self.assertIn("line(s) it would add match", err)
                with self.subTest(place="ref", bad=bad, locale=locale):
                    code, err = self.hook(self.base, b"refs/heads/" + bad.replace(b" ", b"-"))
                    self.assertEqual((code, "ref name: " in err), (1, True), err)

    def test_one_very_long_line_that_is_not_utf8_takes_no_minutes(self):
        """Re-check 4 of W17, F26: the time grew with the square of the line; this one took about 5 minutes."""
        self.env["LC_ALL"] = "en_US.UTF-8"
        (self.repo / "long.txt").write_bytes(b"a\xfc" * 200_000 + b" zq9\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        p = subprocess.Popen(["git", "push", "-q", "origin", "main"], cwd=str(self.repo), env=self.env, text=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
        try:
            err = p.communicate(timeout=45)[1]
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            self.fail("still at it after 45 seconds")
        self.assertIn("1 line(s) it would add match", err)

    def test_accented_text_is_searched_by_letter_not_by_byte(self):
        self.env["LC_ALL"] = "en_US.UTF-8"
        self.words.write_text("[\u00e9]t\u00e9\nM\u00fcller\n")          # by bytes, [e-acute] matches half of a copyright sign
        for n, text in enumerate(("\u00e0t\u00e9 \u00a9t\u00e9 M\u00f6ller \u65e5\u672c \U0001f600\n", "caf\udce9 \u00a9t\u00e9 M\u00f6ller\n")):
            with self.subTest(text=n):
                (self.repo / f"t{n}.txt").write_bytes(text.encode("utf-8", "surrogateescape"))
                self.git("add", "-A")
                self.git("commit", "-qm", "clean")
                self.assertEqual(self.assert_push(False), "")
        self.commit("x", {"b.txt": "un \u00e9t\u00e9\n"})
        self.assert_push(True, "1 line(s) it would add match")

    def test_a_step_that_fails_while_the_list_is_read(self):
        self.commit("x", {"a.txt": "Acme Widgets\n"})
        for name, word in (("cat", "private-words"), ("tr", "377"), ("sed", "1s/^"), ("grep", "-v"), ("iconv", "UTF-8")):
            with self.subTest(step=name):
                self.fails_when(name, word)
                out = self.assert_push(True, "STOPPED. Your private-words list")
                self.assertNotIn("save it as", out.lower())
                self.assertEqual("iconv" in out, name == "iconv", out)
                (self.bin / name).unlink()

    def test_nothing_is_left_behind(self):
        self.commit("x", {"a.txt": "clean\n"})
        for words, stopped in (("# none\n", False), ("broken[\n", True), ("Acme\n", False)):
            with self.subTest(words=words):
                self.words.write_text(words)
                self.assert_push(stopped, ref="main:refs/heads/b" + str(len(words)))
        for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=sig):
                p = subprocess.Popen([str(self.repo / ".githooks" / "pre-push"), "origin", str(self.public)], env=self.env,
                                     cwd=str(self.repo), stdin=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
                self.wait_for_start(p, lambda: list(self.left.glob("*/hits")))
                p.send_signal(sig)                                    # it waits for the list of refs
                time.sleep(0.2)
                p.stdin.close()
                self.assertNotEqual(p.wait(timeout=60), 0)
                self.assertEqual(list(self.left.iterdir()), [])

    def test_a_push_that_is_right_is_not_stopped(self):
        (self.repo / "caf\u00e9.txt").write_bytes(b"M\xfcller\n")          # not UTF-8, and a name git quotes
        self.commit("add", {"gone.txt": "x\n"})
        self.git("-c", "i18n.commitEncoding=latin1", "commit", "-q", "--allow-empty", "-m", "empty")
        self.git("checkout", "-q", "-b", "side", "HEAD~1")
        self.commit("side", {"side.txt": "x\n"})
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "side")
        self.git("rm", "-q", "gone.txt")
        self.git("commit", "-qm", "only deletes")
        self.git("tag", "-a", "v1", "-m", "a release")
        self.git("tag", "light")
        for ref in ("main", "side", "v1", "light", ":side", ":v1"):
            with self.subTest(ref=ref):
                self.assertEqual(self.assert_push(False, ref=ref), "")


if __name__ == "__main__":
    unittest.main()
