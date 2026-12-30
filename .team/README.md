# .team

Files for work on Permanence itself. They tell the project team (the
[bakehouse](https://github.com/lotusboy/bakehouse) plugin for Claude Code) what it needs to know
about this repository.

**If you installed Permanence to use it, this folder does nothing.** No script in `runtime/` reads
it, `install.sh` does not look at it, and `/perma-upgrade` never delivers it. You can delete it.

| File | What it is |
|---|---|
| `binding.json` | the repository's facts: where the tracker is, the gates, the branch names, which tests cover which script |
| `gates.json` | the gate list: the checks a work order names |
| `run-tests.sh` | runs test files as CI does; each file gets its own `HOME` and stub scheduler tools that refuse every call. With `-j N`, N files run at a time |
| `tests/` | the tests of this folder's scripts and of the `tests` job in `ci.yml`. An upgrade does not deliver them, so no install gets a test for files it does not have |
| `measure-tests.py` | the measure step: each test's result as one key in a flat JSON file |
| `TRACKER.md` | the work orders |

The team's records (each job's prediction, measurements and review findings) are not in this
repository. They live in a separate folder beside the clone, on a local branch that is never pushed.

To run the whole test suite the way the team does:

```bash
bash .team/run-tests.sh runtime/tests/test*.py .team/tests/test*.py
```

To run the files side by side, say how many at a time:

```bash
bash .team/run-tests.sh -j 4 runtime/tests/test*.py .team/tests/test*.py
```

The largest file starts first. Each file's output is printed whole, once all have ended. The last line says how
many files ran and which failed. When a file name stands in both test folders, the
measure step refuses the two if they share a class and test name too.
