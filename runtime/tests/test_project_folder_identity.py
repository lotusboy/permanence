"""A session's launch folder is its identity. A session launched in a project that cd's into its own
notes folder under ~/permanence (which matches the perma-meta row) keeps its project's stream in
session-start.sh. A session launched in a perma-meta folder stays
perma-meta wherever it goes. The fallback for an unregistered cwd still works.
Standard library only. A scratch Permanence; the real scripts run against it through PERMA_DIR."""
import itertools
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "runtime"


class LaunchFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(os.path.realpath(self.tmp.name))
        self.perma = base / "permanence"
        self.notes = self.perma / "work" / "bakehouse"   # the stream's own folder
        self.notes.mkdir(parents=True)
        (self.perma / "_meta").mkdir()
        (self.perma / "runtime").mkdir()
        os.symlink(RUNTIME / "resolve-stream.sh", self.perma / "runtime" / "resolve-stream.sh")
        self.project = base / "workspaces" / "bakehouse"
        self.project.mkdir(parents=True)
        self.elsewhere = base / "scratch"
        self.elsewhere.mkdir()
        (self.perma / "_meta" / "REGISTRY.md").write_text(
            "| workspace | stream | note |\n|---|---|---|\n"
            f"| {self.perma} | perma-meta | the notes themselves |\n"
            f"| {self.project} | work/bakehouse | a project |\n")
        self.env = {"HOME": str(base / "home"), "PATH": os.environ["PATH"], "PERMA_DIR": str(self.perma)}

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, cwd, project=None):
        env = dict(self.env, **({"CLAUDE_PROJECT_DIR": str(project)} if project else {}))
        p = subprocess.run(["bash", str(RUNTIME / "session-start.sh")], input=json.dumps({"cwd": str(cwd)}),
                           capture_output=True, text=True, env=env, cwd=cwd)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def test_a_project_session_in_its_notes_folder_keeps_its_stream(self):
        out = self.start(self.notes, project=self.project)
        self.assertIn("Registered stream for this workspace: work/bakehouse", out)
        self.assertIn(f"The working folder ({self.notes}) is a perma-meta folder; resolved from the project "
                      f"folder ({self.project}) instead.", out)
        self.assertNotIn("Perma-meta context", out)

    def test_a_session_launched_in_permanence_stays_perma_meta(self):
        for cwd in (self.perma, self.notes):
            with self.subTest(cwd=cwd):
                out = self.start(cwd, project=self.perma)
                self.assertIn("Perma-meta context", out)
                self.assertNotIn("work/bakehouse", out)

    def test_the_unregistered_cwd_fallback_still_works(self):
        out = self.start(self.elsewhere, project=self.project)
        self.assertIn("Registered stream for this workspace: work/bakehouse", out)
        self.assertIn("is not registered; resolved from the project folder", out)

    def test_without_a_project_folder_nothing_changes(self):
        self.assertIn("Perma-meta context", self.start(self.notes))
        self.assertIn("Registered stream for this workspace: work/bakehouse", self.start(self.project))
        self.assertIn("is NOT registered", self.start(self.elsewhere))

    def test_an_unregistered_project_folder_leaves_perma_meta(self):
        self.assertIn("Perma-meta context", self.start(self.notes, project=self.elsewhere))

    def test_a_symlinked_project_folder_is_resolved_to_its_physical_path(self):
        # A home folder reached through a symlink: the registry holds the physical path.
        link = self.project.parent.parent / "linked-home"
        os.symlink(self.project.parent.parent, link)
        linked_project = link / "workspaces" / "bakehouse"
        out = self.start(self.notes, project=linked_project)
        self.assertIn("Registered stream for this workspace: work/bakehouse", out)
        self.assertIn(f"resolved from the project folder ({linked_project}) instead.", out)
        self.assertIn("Registered stream for this workspace: work/bakehouse",
                      self.start(self.elsewhere, project=linked_project))


# The lookup as v1.17.27 shipped it, comments left out: it takes one folder and knows no project folder.
EARLIER_RESOLVER = r"""#!/bin/bash
PERMA="${PERMA_DIR:-$HOME/permanence}"
REG="$PERMA/_meta/REGISTRY.md"
[ -f "$REG" ] || exit 0
TARGET="${1:-$(pwd -P)}"
BEST_PATH=""
BEST_STREAM=""
while IFS= read -r line || [ -n "$line" ]; do
  trimmed="${line#"${line%%[![:space:]]*}"}"
  case "$trimmed" in ('|'*) ;; (*) continue ;; esac
  IFS='|' read -r _ ws stream _ <<< "$line"
  ws=$(echo "$ws" | sed 's/`//g;s/^[[:space:]]*//;s/[[:space:]]*$//')
  stream=$(echo "$stream" | sed 's/`//g;s/^[[:space:]]*//;s/[[:space:]]*$//')
  case "$ws" in (/*) ;; (*) continue;; esac
  case "$ws" in (?*/) ws="${ws%/}" ;; esac
  case "$TARGET" in
    ("$ws"|"$ws"/*)
      if [ ${#ws} -gt ${#BEST_PATH} ]; then BEST_PATH="$ws"; BEST_STREAM="$stream"; fi
      ;;
  esac
done < "$REG"
[ -n "$BEST_STREAM" ] && printf '%s\n' "$BEST_STREAM"
exit 0
"""


class BothHooksNameTheSameProject(unittest.TestCase):
    """W16 (review 2026-12-24, S-6). session-start.sh fell back to the session's project folder and
    session-load.sh did not, so one named the project and the other said nothing. Both now read one rule,
    runtime/lib/project-folder.sh, from their own folder. The hooks run here as copies in a scratch
    Permanence, so a test can take a part away. Every folder's path holds a space."""

    NOT_REGISTERED = "is not registered; resolved from the project folder"
    PERMA_META = "is a perma-meta folder; resolved from the project folder"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(os.path.realpath(self.tmp.name)) / "a b"
        self.home, self.perma = self.base / "home", self.base / "home" / "permanence"
        self.runtime = self.perma / "runtime"
        shutil.copytree(RUNTIME / "lib", self.runtime / "lib")
        for script in ("session-start.sh", "session-load.sh", "resolve-stream.sh"):
            shutil.copy2(RUNTIME / script, self.runtime / script)
        self.shared = self.runtime / "lib" / "project-folder.sh"
        self.shop, self.other = self.base / "ws" / "shop", self.base / "ws" / "other"
        self.gone, self.unregistered = self.base / "ws" / "gone", self.base / "elsewhere"
        for folder in (self.perma / "_meta", self.perma / "acme" / "shop", self.perma / "acme" / "other",
                       self.perma / "acme" / "gone", self.shop, self.other, self.unregistered):
            folder.mkdir(parents=True)
        (self.base / "link").symlink_to(self.base / "ws")
        self.linked = self.base / "link" / "shop"
        (self.perma / "_meta" / "REGISTRY.md").write_text(
            "| workspace | stream | note |\n|---|---|---|\n"
            f"| {self.perma} | perma-meta | the notes themselves |\n"
            f"| {self.shop} | acme/shop | a project |\n"
            f"| {self.other} | acme/other | another project |\n"
            f"| {self.gone} | acme/gone | its folder does not exist |\n")

    def run_hook(self, script, cwd, project=None, payload=None, session=None, path=None):
        """(what the hook printed, whether it left its marker). payload replaces {"cwd": cwd}, and the
        session id when it holds one."""
        payload = {"session_id": session or f"w16{uuid.uuid4().hex}",
                   **({"cwd": str(cwd)} if payload is None else payload)}
        key = payload["session_id"] or payload["transcript_path"]
        marker = Path("/tmp/.perma-loaded-" + re.sub("[^A-Za-z0-9]", "_", key))
        self.addCleanup(marker.unlink, missing_ok=True)
        env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "PERMA_DIR": str(self.perma),
               "PWD": str(cwd), "PERMA_ROLE": "none"}
        if project:
            env["CLAUDE_PROJECT_DIR"] = str(project)
        p = subprocess.run(["bash", str(path or self.runtime / script)], input=json.dumps(payload),
                           capture_output=True, text=True, env=env, cwd=cwd)
        self.assertEqual((p.returncode, p.stderr), (0, ""), script)
        return p.stdout, marker.exists()

    def start(self, *args, **kw):
        return self.run_hook("session-start.sh", *args, **kw)[0]

    def load(self, *args, **kw):
        return self.run_hook("session-load.sh", *args, **kw)[0]

    @staticmethod
    def named(out):
        """The stream a hook's output names, or None. perma-meta is no project's stream."""
        found = re.search(r'Registered stream for this workspace: (\S+) \(|this workspace is the "([^"]+)" stream', out)
        return found and (found[1] or found[2])

    def assert_both_name(self, stream, *args, **kw):
        self.assertEqual((self.named(self.start(*args, **kw)), self.named(self.load(*args, **kw))),
                         (stream, stream))

    def folders(self):
        """5 working folders by 5 project folders: (their names, the two folders)."""
        cwds = {"the project": self.shop, "not registered": self.unregistered, "in the notes": self.perma / "acme",
                "home": self.home, "linked": self.linked}
        projects = {"none": None, "registered": self.shop, "not registered": self.unregistered,
                    "linked": self.linked, "the notes": self.perma}
        for (cwd, folder), (project, its) in itertools.product(cwds.items(), projects.items()):
            yield (cwd, project), folder, its

    def test_every_pair_of_working_folder_and_project_folder(self):
        for (cwd, project), folder, its in self.folders():
            with self.subTest(working_folder=cwd, project_folder=project):
                registered = "the project" == cwd or project in ("registered", "linked")
                self.assert_both_name("acme/shop" if registered else None, folder, its)
                # session-start.sh says which fallback it took, and says nothing when it took none.
                out = self.start(folder, its)
                own = {"the project": "acme/shop", "in the notes": "perma-meta"}.get(cwd)
                self.assertEqual(out.count(f"({folder}) {self.NOT_REGISTERED} ({its}) instead."),
                                 int(own is None and project in ("registered", "linked", "the notes")))
                self.assertEqual(out.count(f"({folder}) {self.PERMA_META} ({its}) instead."),
                                 int(own == "perma-meta" and project in ("registered", "linked")))
                self.assertNotIn("project-folder.sh", out)

    def test_a_registered_working_folder_wins_over_another_project_folder(self):
        self.assert_both_name("acme/shop", self.shop, self.other)
        self.assert_both_name("acme/other", self.other, self.shop)

    def test_a_folder_name_is_looked_up_as_it_is_with_blanks_and_line_breaks(self):
        # Each stands beside the registered folder "shop", and is another folder: it has no row.
        for name in ("shop ", "shop  ", "shop\t", "shop\n", "shop\n\n", "shop \n", "shop\nx", "shop \t/x "):
            folder = self.shop.parent / name
            folder.mkdir(parents=True)
            with self.subTest(name=name):
                self.assert_both_name(None, folder)
                self.assert_both_name(None, folder, folder)
                self.assert_both_name("acme/other", folder, self.other)
                self.assert_both_name("acme/shop", folder, self.shop)
        for name in ("sub ", "sub\t", "sub\n", "su\nb"):       # inside "shop", so they belong to it
            folder = self.shop / name
            folder.mkdir()
            with self.subTest(inside=name):
                self.assert_both_name("acme/shop", folder, self.other)

    def test_a_session_id_or_transcript_path_with_a_space_leaves_the_folder_whole(self):
        key = uuid.uuid4().hex
        for session in ({"session_id": f"w16 {key}"}, {"session_id": f"w16{key}\t"},
                        {"session_id": "", "transcript_path": f"/x/my notes/w16{key}.jsonl"}):
            with self.subTest(session=session):
                payload = dict(session, cwd=str(self.shop))
                out, marked = self.run_hook("session-load.sh", self.shop, payload=payload)
                self.assertEqual((self.named(out), marked), ("acme/shop", True))
                self.assertEqual(self.run_hook("session-load.sh", self.shop, payload=payload), ("", True))

    def test_what_a_perma_meta_or_an_empty_cell_does_to_a_subfolder_in_both_hooks(self):
        private = self.shop / "private"
        private.mkdir()
        registry = self.perma / "_meta" / "REGISTRY.md"
        rows = registry.read_text()
        # (the cell, the folder the session was launched in, the stream it gets once it works in private)
        for cell, launched, stream in (("perma-meta", private, None), ("perma-meta", None, None),
                                       ("perma-meta", self.shop, "acme/shop"),
                                       ("", private, "acme/shop"), ("", self.shop, "acme/shop")):
            with self.subTest(cell=cell, launched=launched):
                registry.write_text(rows + f"| {private} | {cell} | a subfolder of the project |\n")
                self.assert_both_name(stream, private, launched)

    def test_a_registered_project_folder_that_no_longer_exists_is_still_looked_up(self):
        for cwd in (self.unregistered, self.perma):
            with self.subTest(cwd=cwd):
                self.assert_both_name("acme/gone", cwd, self.gone)

    def test_a_payload_with_no_working_folder_uses_the_physical_folder_of_the_process(self):
        for payload in ({}, {"cwd": ""}, {"cwd": None}):
            for project in (None, self.shop, self.unregistered):
                with self.subTest(payload=payload, project=project):
                    self.assert_both_name("acme/shop", self.linked, project, payload=payload)
                    self.assert_both_name("acme/shop" if project == self.shop else None,
                                          self.unregistered, project, payload=payload)

    def test_beside_an_earlier_resolver_both_hooks_still_name_the_project(self):
        (self.runtime / "resolve-stream.sh").write_text(EARLIER_RESOLVER)
        for cwd in (self.shop, self.unregistered, self.perma, self.linked):
            for project in (self.shop, self.linked):
                with self.subTest(cwd=cwd, project=project):
                    self.assert_both_name("acme/shop", cwd, project)

    def assert_plain_lookup(self, projects=("none", "registered", "not registered", "linked", "the notes")):
        """No shared rule: both look up the working folder alone, and session-start.sh says so in one line."""
        for (cwd, project), folder, its in self.folders():
            if project not in projects:
                continue
            with self.subTest(working_folder=cwd, project_folder=project):
                self.assert_both_name("acme/shop" if cwd == "the project" else None, folder, its)
                said = [line for line in self.start(folder, its).splitlines() if "project-folder.sh" in line]
                self.assertEqual(len(said), 1, said)
                self.assertIn("runtime/lib/project-folder.sh is missing", said[0])
                self.assertNotIn("project-folder.sh", self.load(folder, its))

    def test_with_the_shared_file_missing_both_look_up_the_working_folder_alone(self):
        self.shared.unlink(missing_ok=True)
        self.assert_plain_lookup()
        for cwd, marked in ((self.perma, True), (self.unregistered, False)):      # the once-per-session marker
            self.assertEqual(self.run_hook("session-load.sh", cwd, self.shop), ("", marked))

    def test_a_shared_file_that_cannot_be_used_counts_as_missing(self):
        whole = self.shared.read_text() if self.shared.exists() else ""
        half = whole[:whole.rfind("}")]              # cut off inside its function
        for how, text in (("empty", ""), ("cut off", half), ("not shell", "<<<<<<< HEAD\n((\n"),
                          ("prints and fails", "echo noise; echo noise >&2; false\n")):
            with self.subTest(shared_file=how):
                self.shared.write_text(text)
                self.assert_plain_lookup(projects=("registered",))
        with self.subTest(shared_file="a folder"):
            self.shared.unlink()
            self.shared.mkdir()
            self.assert_plain_lookup(projects=("registered",))

    def test_a_hook_reached_through_a_link_reads_the_rule_beside_the_real_hook(self):
        links = self.base / "links"
        links.mkdir()
        (links / "folder").symlink_to(self.runtime)
        for script, run in (("session-start.sh", self.start), ("session-load.sh", self.load)):
            (links / script).symlink_to(self.runtime / script)
            (links / f"relative-{script}").symlink_to(Path("folder") / script)
            (links / f"twice-{script}").symlink_to(f"relative-{script}")
            for path in (script, f"relative-{script}", f"twice-{script}", f"folder/{script}"):
                with self.subTest(path=path):
                    out = run(self.unregistered, self.shop, path=links / path)
                    self.assertEqual(self.named(out), "acme/shop")
                    self.assertNotIn("project-folder.sh", out)

    def test_the_rule_is_read_from_the_hooks_own_folder_not_from_the_one_perma_dir_names(self):
        shutil.rmtree(self.runtime / "lib")
        for script, run in (("session-start.sh", self.start), ("session-load.sh", self.load)):
            with self.subTest(script=script):
                self.assertEqual(self.named(run(self.unregistered, self.shop, path=RUNTIME / script)), "acme/shop")

    def test_session_load_speaks_once_and_a_prompt_that_found_no_project_does_not_use_that_up(self):
        nowhere, notes, shop = self.unregistered, self.perma / "acme", self.shop
        # Each prompt: (working folder, project folder, the stream it must name, the marker is there after it).
        for how, *prompts in (
                ("found on the first prompt", (shop, None, "acme/shop", True), (shop, None, None, True),
                 (self.other, None, None, True)),
                ("found through the project folder", (nowhere, shop, "acme/shop", True), (shop, shop, None, True)),
                ("the same, from the notes", (notes, shop, "acme/shop", True), (notes, shop, None, True)),
                ("no project, twice, then one", (nowhere, None, None, False), (nowhere, nowhere, None, False),
                 (shop, nowhere, "acme/shop", True), (shop, nowhere, None, True)),
                ("perma-meta by the working folder", (notes, None, None, True), (shop, None, None, True)),
                ("the same, project not registered", (notes, nowhere, None, True), (shop, nowhere, None, True)),
                ("perma-meta by the project folder alone", (nowhere, self.perma, None, False),
                 (nowhere, self.perma, None, False), (shop, self.perma, "acme/shop", True),
                 (shop, self.perma, None, True)),
                ("the same, then in the notes", (nowhere, self.perma, None, False), (notes, self.perma, None, True),
                 (shop, self.perma, None, True))):
            session = f"w16{uuid.uuid4().hex}"
            for n, (cwd, project, stream, marked) in enumerate(prompts, 1):
                with self.subTest(session=how, prompt=n):
                    out, marker = self.run_hook("session-load.sh", cwd, project, session=session)
                    self.assertEqual((self.named(out), marker), (stream, marked))
                    if stream is None:
                        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
