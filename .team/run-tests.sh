#!/usr/bin/env bash
# Run Permanence test files as CI does: from the repository root, with the standard library's runner.
# Usage: .team/run-tests.sh [-j N] [-v] runtime/tests/test_x.py .team/tests/test_y.py ...
# Exit 0 only when every file passes.
#
# Each file runs with its own HOME, git config and temp folder, as a CI runner gives it, so a test
# never reads or writes the real home folder. Git's system config is switched off too, so a
# machine-wide hooks path or template folder cannot reach a test's scratch repositories. Stub
# launchctl, crontab and schtasks go first on PATH and refuse every call, so no test can reach this
# machine's real scheduler. A test that needs a scheduler call to succeed brings its own stub.
#
# With -j N, N files run at a time, the largest file first: a large file is most often a long one, and
# the longest decides when the run ends. Each file's output is printed whole at the end, in the order
# given, and the last line says how many files ran and which failed.
set -uo pipefail
top="$(cd "$(dirname "$0")/.." && pwd)"
jobs="" results=""
if [ "${1:-}" = "-j" ]; then
  jobs="${2:-}"
  case "$jobs" in ''|0*|*[!0-9]*|?????*) echo "run-tests: -j needs a number from 1 to 9999, not '$jobs'" >&2; exit 2 ;; esac
  shift 2
fi
verbose=""
if [ "${1:-}" = "-v" ]; then verbose="-v"; shift; fi
[ "$#" -gt 0 ] || { echo "run-tests: name one or more test files" >&2; exit 2; }

folder() {  # the test folder that a file's name points to
  case "$1" in .team/tests/*|*/.team/tests/*) echo .team/tests ;; *) echo runtime/tests ;; esac
}

one() {  # one test file, with its own HOME, git config, temp folder and stub scheduler tools; $2: a folder for them
  local name dir w rc=0 t
  name="$(basename "$1")"
  dir="$(folder "$1")"
  [ -f "$top/$dir/$name" ] || { echo "run-tests: no such test file: $dir/$name" >&2; return 1; }
  w="${2:-}"
  [ -n "$w" ] || w="$(mktemp -d)"
  mkdir -p "$w/home" "$w/tmp" "$w/stubs"
  # maintenance off: a commit starts it in the background, and a clone of that folder fails if a file goes away meanwhile
  printf '[user]\n\temail = ci@example.com\n\tname = CI\n[init]\n\tdefaultBranch = main\n[maintenance]\n\tauto = false\n' \
    > "$w/home/.gitconfig"
  for t in launchctl crontab schtasks; do
    printf '#!/bin/sh\necho "stub %s: refused (team test run)" >&2\nexit 1\n' "$t" > "$w/stubs/$t"
    chmod +x "$w/stubs/$t"
  done
  # $verbose is empty or -v, so it is left unquoted on purpose
  # shellcheck disable=SC2086
  (cd "$top" && HOME="$w/home" GIT_CONFIG_GLOBAL="$w/home/.gitconfig" GIT_CONFIG_NOSYSTEM=1 TMPDIR="$w/tmp" \
    PATH="$w/stubs:$PATH" PYTHONDONTWRITEBYTECODE=1 \
    python3 -m unittest discover $verbose -s "$dir" -p "$name") || rc=1
  rm -rf "${w:?}"
  return "$rc"
}

# --- side by side (-j N) ---
# File i of the list has the folder $results/i: `out` is its output, `rc` its exit code, written last. No `rc`
# means that it did not finish. A worker takes a file by making $results/i.taken with noclobber on: bash then opens it
# with O_EXCL, so the kernel lets one worker make it and no other. `mkdir` will not do for this: that of Ubuntu 26.04
# (uutils 0.8.0) can say yes to two callers at once.

worker() {  # runs files, in the order of $order, until none is left to take
  local i
  trap - EXIT
  for i in $order; do
    (set -C; : > "$results/$i.taken") 2>/dev/null || continue
    mkdir "$results/$i"
    one "${files[$i]}" "$results/$i/work" > "$results/$i/out" 2>&1 < /dev/null
    echo "$?" > "$results/$i/rc"
  done
}

stop() {  # ends every worker that still runs, with all that it started, and removes the results
  local p
  # only what bash knows as running or stopped: the number of a worker that ended can be another program's by now
  for p in $(jobs -pr) $(jobs -ps); do kill -KILL -- "-$p" 2>/dev/null; done
  wait 2>/dev/null
  # a process that was just killed can still be in the folder
  rm -rf "${results:?}" 2>/dev/null || { sleep 1; rm -rf "${results:?}"; }
}

side_by_side() {
  local f i n rc order missing=0 ran=0 failed=""
  files=("$@")
  for f in "$@"; do
    [ -f "$top/$(folder "$f")/$(basename "$f")" ] || { echo "run-tests: no such test file: $f" >&2; missing=1; }
  done
  [ "$missing" -eq 0 ] || return 2
  f="${TMPDIR:-/tmp}"
  results="$(mktemp -d "${f%/}/run-tests.XXXXXX")" || return 1
  trap stop EXIT
  trap 'exit 129' HUP
  trap 'exit 130' INT
  trap 'exit 143' TERM
  order="$(for i in "${!files[@]}"; do
    f="${files[$i]}"
    echo "$(wc -c < "$top/$(folder "$f")/$(basename "$f")") $i"
  done | sort -k1,1nr -k2,2n | awk '{ print $2 }')"
  for ((n = 0; n < jobs && n < $#; n++)); do
    set -m   # a process group for each worker, so that `stop` reaches all that it started
    worker &
    set +m
  done
  wait
  for i in "${!files[@]}"; do
    f="${files[$i]}"
    echo "== $f"
    cat "$results/$i/out"
    [ -z "$(tail -c 1 "$results/$i/out")" ] || echo   # an output with no line end does not join the next line
    rc="$(cat "$results/$i/rc" 2>/dev/null)"
    [ -z "$rc" ] || ran=$((ran + 1))
    if [ -z "$rc" ]; then
      failed="$failed, $f (did not finish)"
    elif [ "$rc" != 0 ]; then
      failed="$failed, $f"
    # exit 0 is not enough: a test can end Python itself, and before 3.12 a file with no test passes. This looks for
    # unittest's result anywhere in the output, so a result that a test printed itself hides such an early end.
    elif ! grep -Eq '^(Ran [1-9][0-9]* tests? in |OK \(skipped=)' "$results/$i/out"; then
      failed="$failed, $f (ran no test to its end)"
    fi
  done
  failed="${failed#, }"
  echo "run-tests: $ran of $# files ran; failed: ${failed:-none}"
  [ -z "$failed" ] && [ "$ran" -eq "$#" ]
}

if [ -n "$jobs" ]; then
  side_by_side "$@"
  exit
fi

fail=0
for f in "$@"; do
  one "$f" || fail=1
done
exit "$fail"
