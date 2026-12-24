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
