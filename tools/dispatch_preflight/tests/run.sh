#!/usr/bin/env bash
# Hermetic test harness for tools/dispatch_preflight/dispatch-preflight.sh.
# Runs from any working directory. Never touches the real repository or its
# .worktrees/: every test works in a scratch directory removed on exit.
# Test functions are invoked by name from the TESTS array at the bottom, so
# the analyzer cannot see their call sites; SC2317 is disabled for that reason.
# shellcheck disable=SC2317
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_UNDER_TEST="$SCRIPT_DIR/../dispatch-preflight.sh"

export GIT_CONFIG_GLOBAL=/dev/null
export GIT_CONFIG_SYSTEM=/dev/null
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

SCRATCH="$(mktemp -d)"
trap 'rm -rf "$SCRATCH"' EXIT

PASS=0
FAIL=0
RUN_STDOUT=""
RUN_STDERR=""
RUN_STATUS=0

# check NAME OK_FLAG DETAIL: OK_FLAG 0 passes, anything else fails.
check() {
  if [ "$2" -eq 0 ]; then
    PASS=$((PASS + 1))
  else
    FAIL=$((FAIL + 1))
    printf 'FAIL: %s: %s\n' "$1" "$3"
  fi
}

# make_repo DIR: git repo with local identity and one commit.
make_repo() {
  local dir="$1"
  mkdir -p "$dir"
  git -C "$dir" init -q
  git -C "$dir" config user.name "Harness Test"
  git -C "$dir" config user.email "harness@example.invalid"
  git -C "$dir" config commit.gpgsign false
  printf 'seed\n' >"$dir/seed.txt"
  git -C "$dir" add seed.txt
  git -C "$dir" commit -q -m "seed"
}

# run_script ARGS...: run the script under test, capturing stdout, stderr
# and exit status. A missing script yields a non-zero status (127), which
# the assertions then report as FAIL.
run_script() {
  bash "$SCRIPT_UNDER_TEST" "$@" >"$SCRATCH/stdout.txt" 2>"$SCRATCH/stderr.txt"
  RUN_STATUS=$?
  RUN_STDOUT="$(cat "$SCRATCH/stdout.txt")"
  RUN_STDERR="$(cat "$SCRATCH/stderr.txt")"
}

# assert_status NAME EXPECTED
assert_status() {
  local ok=1
  if [ "$RUN_STATUS" -eq "$2" ]; then ok=0; fi
  check "$1" "$ok" "exit status $RUN_STATUS, expected $2"
}

# assert_stdout_equals NAME EXPECTED
assert_stdout_equals() {
  local ok=1
  if [ "$RUN_STDOUT" = "$2" ]; then ok=0; fi
  check "$1" "$ok" "stdout was [$RUN_STDOUT], expected [$2]"
}

# assert_stdout_empty NAME
assert_stdout_empty() {
  local ok=1
  if [ -z "$RUN_STDOUT" ]; then ok=0; fi
  check "$1" "$ok" "stdout was [$RUN_STDOUT], expected empty"
}

# assert_stderr_empty NAME
assert_stderr_empty() {
  local ok=1
  if [ -z "$RUN_STDERR" ]; then ok=0; fi
  check "$1" "$ok" "stderr was [$RUN_STDERR], expected empty"
}

# contains_fixed TEXT NEEDLE: succeeds when TEXT contains NEEDLE
# (case-insensitive, fixed string).
contains_fixed() {
  printf '%s' "$1" | grep -qiF -- "$2"
}

# assert_stderr_contains NAME NEEDLE (case-insensitive, fixed string)
assert_stderr_contains() {
  local ok=1
  if contains_fixed "$RUN_STDERR" "$2"; then ok=0; fi
  check "$1" "$ok" "stderr did not contain [$2]; stderr was [$RUN_STDERR]"
}

# assert_stdout_contains NAME NEEDLE (case-insensitive, fixed string)
assert_stdout_contains() {
  local ok=1
  if contains_fixed "$RUN_STDOUT" "$2"; then ok=0; fi
  check "$1" "$ok" "stdout did not contain [$2]; stdout was [$RUN_STDOUT]"
}

test_dispatcher_usage() {
  run_script
  assert_status "dispatcher no arguments: exit status" 2
  assert_stdout_empty "dispatcher no arguments: stdout"
  assert_stderr_contains "dispatcher no arguments: usage on stderr" "usage"

  run_script bogus
  assert_status "dispatcher unknown subcommand: exit status" 2
  assert_stdout_empty "dispatcher unknown subcommand: stdout"
  assert_stderr_contains "dispatcher unknown subcommand: usage on stderr" "usage"

  run_script --help
  assert_status "dispatcher --help: exit status" 0
  assert_stderr_empty "dispatcher --help: stderr"
  assert_stdout_contains "dispatcher --help: usage on stdout" "usage"
}

# Test list: later todos append their test function names here.
TESTS=(
  test_dispatcher_usage
)

for test_name in "${TESTS[@]}"; do
  "$test_name"
done

printf '%d passed, %d failed\n' "$PASS" "$FAIL"
if [ "$FAIL" -eq 0 ]; then
  exit 0
fi
exit 1
