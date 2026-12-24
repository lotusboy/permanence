#!/usr/bin/env bash
# Run Permanence test files as CI does: from the repository root, with the standard library's runner.
# Usage: .team/run-tests.sh [-v] runtime/tests/test_x.py ...   Exit 0 only when every file passes.
#
# Each file runs with its own HOME, git config and temp folder, as a CI runner gives it, so a test
# never reads or writes the real home folder. Git's system config is switched off too, so a
# machine-wide hooks path or template folder cannot reach a test's scratch repositories. Stub
# launchctl, crontab and schtasks go first on PATH and refuse every call, so no test can reach this
# machine's real scheduler. A test that needs a scheduler call to succeed brings its own stub.
set -uo pipefail
top="$(cd "$(dirname "$0")/.." && pwd)"
verbose=""
if [ "${1:-}" = "-v" ]; then verbose="-v"; shift; fi
[ "$#" -gt 0 ] || { echo "run-tests: name one or more test files" >&2; exit 2; }

one() {  # one test file, with its own HOME, git config, temp folder and stub scheduler tools
  local name w rc=0 t
  name="$(basename "$1")"
  [ -f "$top/runtime/tests/$name" ] || { echo "run-tests: no such test file: runtime/tests/$name" >&2; return 1; }
  w="$(mktemp -d)"
  mkdir -p "$w/home" "$w/tmp" "$w/stubs"
  printf '[user]\n\temail = ci@example.com\n\tname = CI\n[init]\n\tdefaultBranch = main\n' > "$w/home/.gitconfig"
  for t in launchctl crontab schtasks; do
    printf '#!/bin/sh\necho "stub %s: refused (team test run)" >&2\nexit 1\n' "$t" > "$w/stubs/$t"
    chmod +x "$w/stubs/$t"
  done
  # $verbose is empty or -v, so it is left unquoted on purpose
  # shellcheck disable=SC2086
  (cd "$top" && HOME="$w/home" GIT_CONFIG_GLOBAL="$w/home/.gitconfig" GIT_CONFIG_NOSYSTEM=1 TMPDIR="$w/tmp" \
    PATH="$w/stubs:$PATH" PYTHONDONTWRITEBYTECODE=1 \
    python3 -m unittest discover $verbose -s runtime/tests -p "$name") || rc=1
  rm -rf "${w:?}"
  return "$rc"
}

fail=0
for f in "$@"; do
  one "$f" || fail=1
done
exit "$fail"
