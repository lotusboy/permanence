"""The install command in QUICKSTART and README installs the latest release, not main (review
2026-12-04, S-4). An install taken from main between releases recorded the last release in
_meta/VERSION while holding newer files, so update.sh read the template's own changes as the owner's
and later raised conflicts the owner never made. This test runs the documented command against a scratch
template whose main is ahead of its newest tag. Standard library only.
"""
import os
import re
import subprocess
import tarfile
import io
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://github.com/lotusboy/permanence.git"
ENV = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
ENV.update(GIT_AUTHOR_NAME="CI", GIT_AUTHOR_EMAIL="ci@example.com",
           GIT_COMMITTER_NAME="CI", GIT_COMMITTER_EMAIL="ci@example.com")


def documented_command(doc):
    """The clone line and the line after it, from a doc's bash block."""
    lines = (ROOT / doc).read_text().splitlines()
    i = lines.index(f"git clone {URL} ~/permanence")
    return lines[i:i + 2]


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True, env=ENV).stdout


def tree(folder):
    return {str(p.relative_to(folder)): p.read_bytes()
            for p in Path(folder).rglob("*") if p.is_file() and ".git" not in p.relative_to(folder).parts}


class InstallFromLatestRelease(unittest.TestCase):
    def test_quickstart_and_readme_give_the_same_command(self):
        self.assertEqual(documented_command("QUICKSTART.md"), documented_command("README.md"))
        self.assertIn("git checkout", documented_command("QUICKSTART.md")[1])

    def test_quickstart_says_what_to_do_when_no_release_tag_is_found_and_for_a_copy(self):
        """PR #55 review: git's own hint ("please use .") would install main; a copied clone needs the
        same checkout."""
        text = (ROOT / "QUICKSTART.md").read_text()
        self.assertIn("empty string is not a valid pathspec", text)      # git's exact words
        self.assertIn("do\nnot run `git checkout .`", text)
        copy_part = text[text.index("cp -R <the-folder> ~/permanence"):text.index("**The install location")]
        self.assertIn("git tag --list 'v*' --sort=-v:refname | head -1", copy_part)

    def test_the_command_installs_the_newest_release_when_main_is_ahead(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(os.path.realpath(tmp))
            src, home = base / "src", base / "home"
            home.mkdir()
            subprocess.run(["git", "init", "-q", "-b", "main", str(src)], check=True, env=ENV)
            (src / "_meta").mkdir()
            (src / "runtime").mkdir()
            for version in ("v97.0.9", "v97.0.10"):              # 10 sorts after 9 as a version
                (src / "_meta" / "VERSION").write_text(version)
                (src / "runtime" / "tool.md").write_text(f"as released in {version}\n")
                git(src, "add", "-A")
                git(src, "commit", "-qm", version)
                git(src, "tag", version)
            (src / "runtime" / "tool.md").write_text("merged to main after the last release\n")
            git(src, "commit", "-qam", "unreleased change")

            install = home / "permanence"
            cmd = "\n".join(documented_command("QUICKSTART.md")).replace(URL, str(src))
            p = subprocess.run(["bash", "-c", "set -e\n" + cmd], capture_output=True, text=True,
                               env=dict(ENV, HOME=str(home)))
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

            self.assertEqual((install / "_meta" / "VERSION").read_text(), "v97.0.10")
            archive = subprocess.run(["git", "-C", str(src), "archive", "v97.0.10"], capture_output=True,
                                     check=True, env=ENV).stdout
            released = base / "released"
            with tarfile.open(fileobj=io.BytesIO(archive)) as t:
                t.extractall(released, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
            self.assertEqual(tree(install), tree(released))      # exactly the release: nothing newer
            self.assertEqual(git(install, "rev-list", "--count", "HEAD").strip(), "1")   # its own history

    def test_with_no_release_the_command_stops_before_removing_anything(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(os.path.realpath(tmp))
            src, home = base / "src", base / "home"
            home.mkdir()
            subprocess.run(["git", "init", "-q", "-b", "main", str(src)], check=True, env=ENV)
            git(src, "commit", "-q", "--allow-empty", "-m", "no tag yet")
            cmd = "\n".join(documented_command("QUICKSTART.md")).replace(URL, str(src))
            p = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, env=dict(ENV, HOME=str(home)))
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(git(home / "permanence", "log", "-1", "--format=%s").strip(), "no tag yet")   # the clone's history was kept


if __name__ == "__main__":
    unittest.main()
