# Tracker

Permanence's own work orders, for the project team (the bakehouse plugin). Ids are `W<n>`. Each item
has the fields the plugin's `/bakehouse:change` command names: `id`, `need`, `evidence`, `layer`,
`gates`, `expected`, `mustNotMove`, `decided`, `serves` and `ground`.

An item is written here only after the owner has decided the change. `gates` names gate ids from
`.team/gates.json`. `expected` and `mustNotMove` name keys of the measured file: each key is one
test, `<module>.<Class>.<test>`, and its value is `pass`, `fail`, `error` or `skip`.

No item names a person, a company, or anything from an owner's own Permanence.

## W1: /perma-unregister stops on a linked or nested-repository stream

id: W1
need: `/perma-unregister` stops before its confirmation question when the stream folder is a symbolic link or holds a git repository of its own, says which and why, and its delete step never follows a link.
evidence: the 2026-12-24 review, finding S-1 (`.claude/axis/runs/2026-12-24-permanence-whole-repo-two-pass/06-synthesis.md`). In a scratch repository, a stream that is a link (git mode 120000) and a stream that is its own repository (git mode 160000) both pass step 2's `git status` check with no output. Step 4's `rm -rf <stream>/` then deletes the folder the link points to, outside the repository (macOS), and the nested repository's files and history; after `git revert` the nested folder is empty. Step 3 has already told the owner "Its history stays in git".
layer: `runtime/commands/perma-unregister.md`: step 2 (the check), step 4 (the delete command), and the three places that say the history stays in git (the header, step 3's question, the guardrails).
gates: unit, test-moves, suite
expected: new keys, each absent -> pass, in a new test file beside `test_unregister_staging.py` that runs the commands as the command file writes them, in a scratch repository: (1) step 2's checks stop on a stream that is a symbolic link; (2) step 2's checks stop on a stream that holds a `.git` of its own, as a folder and as a file; (3) step 2's checks print nothing for an ordinary stream; (4) step 4's delete command, run on a link, leaves the folder the link points to, and its files, in place.
mustNotMove: test_unregister_staging.*; every other key of the suite (322 keys on BASE).
decided: owner, 2026-12-24
serves: an owner who unregisters a stream does not lose notes that git does not hold; 2 of 2 stream shapes where "its history stays in git" was false (a linked folder, a nested repository). How many installs hold such a stream is not known.
ground: "runtime/commands/perma-unregister.md" "runtime/tests/" "CHANGELOG.md"
branch: fix/W1-unregister-linked-nested
BASE: fdc0e12
record folder: runs/2026-12-24-W1-step1-review, in the records worktree
route: normal (the door, 2026-12-24: 40 files under the ground paths)
prediction: moves.prediction.json in the record folder, approved by the owner, 2026-12-24. It also covers a stream that sits inside a linked parent folder, and leaves step 3's question as it is (the owner's go, 2026-12-24).
prediction fix1: moves.prediction.fix1.json in the record folder, approved by the owner, 2026-12-24. A file that Permanence's own git ignores still goes with the delete, as the command's header says; step 2 stops only on a file that no rule of Permanence's git accounts for (the owner's go, 2026-12-24). No longer in force: replaced in fix round 2, below.
prediction fix2: moves.prediction.fix2.json in the record folder, approved by the owner, 2026-12-24. The strict design: step 2 stops on every file that Permanence's git does not hold, and does not ask whether a file is ignored. This replaces the fix round 1 decision on ignored files. Only `.DS_Store` is not asked about; `CONTENTS.md` is asked about like any other file (the owner's go, 2026-12-24).
prediction fix3: moves.prediction.fix3.json in the record folder (no test key moves), approved by the owner, 2026-12-24. A small third round: three more cases inside an existing test, and step 7's sentence made true.
built by: an engineer agent, 2026-12-24
result: 1 command file (2 checks added in step 2, 1 delete command changed in step 4, 2 places that promise history reworded), 1 new test file, 1 changelog entry; judged on 326 suite keys: 4 moved as predicted (absent -> pass), 0 unpredicted, 322 must-not-move unchanged. Live outputs moved: nothing.
result files: moves.prediction.json, moves.baseline.json, moves.measured.json (sealed with measure-report.json), suite.base.json, suite.after.json, engineer-mutations.json, result.md, drivers/ in the record folder.
result gates: unit pass (2 files, 6 tests); test-moves pass (check: 4 predicted and happened, 0 missed, 0 unpredicted, 0 must-not-move moved); suite pass (326 tests: 325 pass, 1 skip). Each of the 4 new tests fails against BASE's command file (output in result.md). Mutation (engineer): 7 of 8 killed; the survivor, E8, changes the sentence that says to stop, which no test reads; its disposition waits for the reviewer.
result commits: a01aa26 (the command file and its test, seal-code), 65bd338 (the changelog entry), this tracker commit.
found-not-fixed: `.team/binding.json` has no mutation route for `runtime/commands/` (the batch used a copy with one added); the command file writes `<stream>` without quotes, so a name with a space stops at step 2 (safely; its message is true since fix round 1).
result fix rounds: fix1 (F1, F2, F3, F4, F6): 165192d code and tests (seal-code), af32c37 changelog, this tracker commit. 6 of 6 moves as predicted (absent -> pass), 0 unpredicted, 0 must-not-move moved. unit pass (2 files, 12 tests); test-moves pass (check exit 0); suite pass (332 tests: 331 pass, 1 skip; 0 of the 326 earlier keys changed). Each of the 6 new tests fails against the command file at 638ac2a (output in result.fix1.md). Mutation (engineer): 15 of 15 killed, R3's equivalent, R5 and R9 among them. Live outputs moved: nothing. Files: moves.prediction.fix1.json, moves.measured.fix1.json (sealed with measure-fix1-report.json), suite.fix1.json, engineer-mutations-fix1.json, result.fix1.md.
found-not-fixed fix1: `.team/measure-tests.py` loses a test whose only failing subTests have both a message and a parameter: its key goes missing, where it should say fail.
result fix round 2: fix2 (F7, F8, F9, F11; the strict design): bd3baa3 code and tests (seal-code), 8ef95a0 changelog, this tracker commit. 3 of 3 moves as predicted (absent -> pass), 0 unpredicted, 0 must-not-move moved. unit pass (2 files, 15 tests); test-moves pass (check exit 0); suite pass (335 tests: 334 pass, 1 skip; 0 of the 332 earlier keys changed). Each of the 3 new tests fails against the command file at 47002dd (output in result.fix2.md). Mutation (engineer): 18 of 18 killed, R3's equivalent, R5, R9 and G10 among them. Live outputs moved: nothing. Files: moves.prediction.fix2.json, moves.measured.fix2.json (sealed with measure-fix2-report.json), suite.fix2.json, engineer-mutations-fix2.json, result.fix2.md.
found-not-fixed fix2: F10 in part: a wholly ignored stream now stops at step 2, but step 6's commit still fails after the delete for an empty stream folder, or one that holds only `.DS_Store`. A git filter that removes text as a file is committed is not seen: git holds the file without that text. F5 is open.
result fix round 3: fix3 (F12, F14): af0e700 test cases and step 7's sentence (seal-code), this tracker commit. No key moved, as predicted. unit pass (2 files, 15 tests); test-moves pass (check exit 0, 0 keys moved); suite pass (335 tests: 334 pass, 1 skip; every key as in fix round 2). Each of the 3 new cases fails under its mutant, H1, H3 or H4 (output in result.fix3.md). Mutation (engineer): 21 of 21 killed. Live outputs moved: nothing. Files: moves.prediction.fix3.json, moves.measured.fix3.json (sealed with measure-fix3-report.json), suite.fix3.json, engineer-mutations-fix3.json, result.fix3.md.
done: W1 and its fix rounds 1 to 3 built and reviewed, 2026-12-24. The last review found nothing. The predicted-moves gate closed it (4 rounds, each measured against its sealed prediction). Merged 2026-12-24 (pull request 84) and closed. Left for work orders of their own: F5 (no mutation route for `runtime/commands/` in the binding), F10 (an empty or `.DS_Store`-only stream: step 6's commit fails after the delete) and F13 (a git filter that strips text at commit).
pull request: https://github.com/lotusboy/permanence/pull/84

## W2: the mutation runner finds the tests for a command file

id: W2
need: when a file under `runtime/commands/` is changed, the mutation runner (`bakehouse run mutate.sh`) finds the tests that read that file from this repository's own binding, with no route added by hand.
evidence: W1's first review, finding F5. `mutation.tests` in `.team/binding.json` has 25 rows and none names a path under `runtime/commands/`, so the runner has no tests for a command file. In W1 the engineer and the reviewer each ran it from a private copy of the binding with one row added for `perma-unregister.md`. Twice in W1 a weaker version of a command passed every test until a hand-set-up run showed it (findings F3 and F12). Measured on main, 2026-12-24: 12 command files; for 7 of them a test reads the file's text (`perma-brief.md`, `perma-consolidate-review.md`, `perma-consolidate.md`, `perma-register.md`, `perma-shutdown.md`, `perma-startup.md`, `perma-unregister.md`); for 5 no test does (`perma-dp-check.md`, `perma-find.md`, `perma-help.md`, `perma-list.md`, `perma-upgrade.md`).
layer: `.team/binding.json`, the `mutation.tests` list.
gates: test-moves, suite
expected: none. No test reads `.team/`, so no test key moves. The proof is the evidence run again: for each row added, the runner, started with this repository's binding and one planted change in that command file, runs that row's tests and at least one of them fails. A row whose tests cannot fail for any change to the file's text is not added.
mustNotMove: every key of the suite (335 keys on BASE).
decided: owner, 2026-12-24
serves: a change to a command file is mutation-tested without hand setup, so a weakened command that still passes its tests is seen in the work order that weakens it; 7 of 12 command files (the 7 a test reads). The other 5 get no row: they have no test to run, and that is a gap in the tests, not in the binding.
ground: ".team/binding.json" ".team/TRACKER.md"
branch: fix/W2-command-mutation-routes
BASE: 03fb325
record folder: runs/2026-12-24-W2-step1-review, in the records worktree
route: normal (the door, 2026-12-24: both ground paths are outside the code roots, so they are not counted)
correction, 2026-12-24: the count above is 8 of 12, not 7. A run showed that `test_list_streams.py` reads `perma-list.md` (and `perma-brief.md` and `perma-consolidate.md`); the name is built in the test, so a search of the sources missed it. The 4 command files with no row are `perma-dp-check.md`, `perma-find.md`, `perma-help.md` and `perma-upgrade.md`.
prediction: moves.prediction.json in the record folder (no test key moves), approved by the owner, 2026-12-24.
built by: an engineer agent, 2026-12-24
result: 8 of 12 command files have a row in `mutation.tests` (25 rows to 33; the 25 existing rows are unchanged), naming 9 test files; judged on 335 suite keys: 0 moved, as predicted. Live outputs moved: nothing.
result rows, each with its proof (one planted change per id, run with this repository's own committed binding; all 11 killed): `perma-brief.md`: test_command_backup.py (fails when the file is emptied; no planted change of its own), test_list_streams.py (R1), test_stale_loops.py (R2). `perma-consolidate-review.md`: test_consolidate_review_log_commit.py (R3). `perma-consolidate.md`: test_list_streams.py (R4), test_timeline.py (R5). `perma-list.md`: test_list_streams.py (R6). `perma-register.md`: test_register_commit.py (R7). `perma-shutdown.md`: test_shutdown_commit.py (R8). `perma-startup.md`: test_stale_loops.py (R9). `perma-unregister.md`: test_unregister_linked_or_nested.py (R10), test_unregister_staging.py (R11).
result files: moves.prediction.json, moves.baseline.json, moves.measured.json (sealed with measure-report.json), suite.after.json, engineer-mutations.json, result.md, drivers/ in the record folder.
result gates: unit pass (9 files, 69 tests); test-moves pass (check exit 0, 0 keys moved); suite pass (335 tests: 334 pass, 1 skip; every key as on BASE). Mutation (engineer): 11 of 11 killed.
result commits: 8ad6b65 (the 8 rows), this tracker commit.
found-not-fixed: (1) at least 8 of the 25 existing rows name a test that needs `.git`, which the runner's copies do not have, so the runner refuses their mutants: `.githooks/pre-commit`, `runtime/install.sh`, `runtime/lib/block-merge.sh`, `runtime/lib/role-file.sh`, `runtime/resolve-stream.sh`, `runtime/schedule-task.sh`, `runtime/session-start.sh`, `runtime/update.sh`. Shown by a run for `runtime/update.sh`; for the other 7, each names a test that fails in a copy with no `.git`. It becomes its own work order. (2) No test the runner can use checks the text of `perma-dp-check.md`, `perma-find.md`, `perma-help.md` or `perma-upgrade.md`; test_release_docs_pass_people_rule.py reads all 12, but needs `.git`.
done: W2 built and reviewed, 2026-12-24. The review found no fault in the change (0 ANDON, 0 P1). The predicted-moves gate closed it: no test key moved. Merged 2026-12-25 (pull request 85). Left for work orders of their own, all in `runtime/tests` and older than W2: two commit tests (`test_consolidate_review_log_commit.py`, `test_register_commit.py`) pass when the stage command takes everything; the "Stale loops" check in `test_stale_loops.py` is met by either of two places; 4 command files have no test the runner can use. Also: at least 8 of the 25 older rows name a test that needs `.git`, so the runner refuses their planted changes.
pull request: https://github.com/lotusboy/permanence/pull/85

## W6: a pull request does not wait for a macOS runner

id: W6
need: a pull request's CI does not run the macOS leg of the `install-matrix` job; a push to `main` runs all three legs, and the release tag still waits for all of them.
evidence: measured 2026-12-25 over the last 40 CI runs (2026-12-07 to 2026-12-25). 17 runs had at least one `install-matrix (macos-latest)` attempt cancelled with 0 steps after 15 minutes. There were 26 cancelled attempts (390 minutes): 17 on pull-request runs (11 of 27 such runs) and 9 on pushes to `main` (6 of 13). GitHub's annotation on a cancelled attempt: "The job was not acquired by Runner of type hosted even after multiple attempts", with the notice "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times." Of the 36 attempts that found a runner, 36 passed and 0 failed; each ran 10 to 15 seconds. In `.github/workflows/ci.yml` the job's matrix is `os: [ubuntu-latest, macos-latest, windows-latest]` on every event, and the branch rule for `main` requires `install-matrix (macos-latest)`, so each cancellation holds a merge for 15 minutes and needs a rerun by hand. `tag-release` lists `install-matrix` in its `needs`.
layer: `.github/workflows/ci.yml`, the `install-matrix` job's matrix. The branch rule is not in the repository: the owner removes `install-matrix (macos-latest)` from the required checks before this merges.
gates: test-moves, suite
expected: one new test file, `runtime/tests/test_ci_macos_install_leg.py`, whose keys go from absent to `pass`; no existing key moves. The new tests read the workflow file's text and pin three things: the macOS leg is not in the `install-matrix` matrix on a pull request; all three legs are in it on a push; `tag-release` still needs `install-matrix`. Each new test fails when run against BASE's workflow file, and skips where the workflow file is absent. One row is added to `mutation.tests` in `.team/binding.json` for `.github/workflows/ci.yml`, naming the new test file, so the mutation runner finds it. One entry is added under `[Unreleased]` in `CHANGELOG.md`. Two proofs lie outside the suite, and the project manager reads both from the CI host: the pull request's own run shows `install-matrix (ubuntu-latest)` and `install-matrix (windows-latest)` and no macOS leg; after the merge, the push run on `main` shows all three legs, and `Tag Release` starts only after them.
mustNotMove: every existing key of the suite (335 on BASE); the check names `install-matrix (ubuntu-latest)` and `install-matrix (windows-latest)`, which the branch rule requires; every step of the `install-matrix` job; every other job in the workflow file.
decided: owner, 2026-12-25
serves: a pull request no longer waits for a macOS runner: 17 of the 26 cancellations measured (255 of 390 minutes) were on pull-request runs, and those go. The 9 on pushes to `main` stay. They hold no merge; they hold only the release tag, and that is what still proves the macOS install before a release.
ground: ".github/workflows/ci.yml" "runtime/tests/test_ci_macos_install_leg.py" ".team/binding.json" "CHANGELOG.md" ".team/TRACKER.md"
branch: fix/W6-macos-install-leg-on-main
BASE: b1e3130
record folder: runs/2026-12-25-W6-step1-review, in the records worktree
route: normal (the door, 2026-12-25: 5 files in the paths; 4 of them are outside the code roots and not counted)
go: the owner approved the work order, 2026-12-25.
amended, 2026-12-25 (owner): two parts of `expected` change. (1) Of the three new tests, the pull-request test fails on BASE's workflow file. The other two pass on BASE, because what they pin is already true there and must stay true. Each of the three fails on its own planted change. (2) The tests skip where the workflow file is absent, and also where `.team/` is absent: an upgrade delivers `runtime/` and not `.github/`, so an upgraded install holds the new test beside its older workflow file. The second skip is a shortcut, marked at its line. Its limit: an install made fresh from a release that holds `.team/` would fail the test after an upgrade that changes this matrix again. The proper fix, a home for such tests outside the delivered folders, is left for a work order of its own.
prediction: moves.prediction.json in the record folder (3 new keys, absent to `pass`; no existing key moves), approved by the owner, 2026-12-25.
built by: an engineer agent, 2026-12-25
result: in scope, 1 job of 8 in `ci.yml` (`install-matrix`), 1 of its 3 legs, on 1 of 2 events: the macOS leg no longer runs on a pull request. Judged on 338 suite keys: 3 moved as predicted (absent -> pass), 0 unpredicted, 335 must-not-move unchanged. Live outputs moved: nothing yet; the CI host's runs show the change after the push. In `ci.yml` only the matrix's `os` line and comments differ (5 lines added, 2 removed).
result files: moves.prediction.json, moves.baseline.json, moves.measured.json (sealed with measure-report.json), engineer-mutations.json, result.md, drivers/ in the record folder.
result gates: unit pass (1 file, 3 tests); test-moves pass (check exit 0: 3 predicted and happened, 0 missed, 0 unpredicted, 0 must-not-move moved); suite pass (40 files, 338 tests: 337 pass, 1 skip). On BASE's workflow file the pull-request test fails and the other two pass, as amended; each of the three fails on its own planted change. All three skip with no workflow file, and in the files of v1.17.19 with this `runtime/` put over them. Mutation (engineer), with this repository's own binding: 6 of 6 killed.
result commits: 6416c5d (the workflow and its test, seal-code), 13d7135 (the mutation row), 9f597e1 (the changelog entry), this tracker commit.
found-not-fixed: a test in `runtime/tests` that pins a file an upgrade does not deliver has no proper home (the shortcut above, marked in the test file).
done: W6 built, 2026-12-25; not yet reviewed. Before the merge, the owner removes `install-matrix (macos-latest)` from the required checks. The two proofs on the CI host are still to be read.
