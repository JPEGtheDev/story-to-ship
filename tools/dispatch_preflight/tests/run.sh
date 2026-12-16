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

# physical DIR: absolute path of DIR with symlinks resolved.
physical() {
  (cd "$1" && pwd -P)
}

# run_from DIR ARGS...: run the script with DIR as the working directory.
run_from() {
  local dir="$1" prev="$PWD"
  shift
  cd "$dir" || return 1
  run_script "$@"
  cd "$prev" || return 1
}

# ignored_repo DIR PATTERN: make_repo plus a committed .gitignore holding PATTERN.
ignored_repo() {
  make_repo "$1"
  printf '%s\n' "$2" >"$1/.gitignore"
  git -C "$1" add .gitignore
  git -C "$1" commit -q -m "ignore worktrees"
}

# assert_equals NAME ACTUAL EXPECTED
assert_equals() {
  local ok=1
  if [ "$2" = "$3" ]; then ok=0; fi
  check "$1" "$ok" "was [$2], expected [$3]"
}

# assert_worktree_tip NAME REPO WORKTREE_NAME EXPECTED: HEAD of the worktree
# .worktrees/agent-WORKTREE_NAME under REPO equals EXPECTED.
assert_worktree_tip() {
  assert_equals "$1" "$(git -C "$(physical "$2")/.worktrees/agent-$3" rev-parse HEAD 2>/dev/null)" "$4"
}

# state_tree DIR: file listing of DIR, excluding .git.
state_tree() {
  (cd "$1" && find . -path ./.git -prune -o -print | LC_ALL=C sort)
}

# state_branches DIR: local branch list of DIR.
state_branches() {
  git -C "$1" branch --list 2>/dev/null
}

# state_worktrees DIR: worktree list of DIR.
state_worktrees() {
  git -C "$1" worktree list 2>/dev/null
}

# state_ignore DIR: checksum of DIR/.gitignore, or "absent".
state_ignore() {
  if [ -e "$1/.gitignore" ]; then
    cksum <"$1/.gitignore"
  else
    printf 'absent\n'
  fi
}

# check_created LABEL REPO NAME BRANCH [EXPECTED_STDERR]: success contract
# after run_from. EXPECTED_STDERR defaults to empty.
check_created() {
  local label="$1" repo="$2" name="$3" branch="$4" want_err="${5:-}"
  local wt top current base_branch lines ok=1
  wt="$(physical "$repo")/.worktrees/agent-$name"
  assert_status "$label: exit status" 0
  assert_stdout_equals "$label: stdout" "Worktree: $wt"
  lines="$(wc -l <"$SCRATCH/stdout.txt" | tr -d ' ')"
  assert_equals "$label: stdout line count" "$lines" 1
  assert_equals "$label: stderr" "$RUN_STDERR" "$want_err"
  top="$(git -C "$wt" rev-parse --show-toplevel 2>/dev/null)"
  assert_equals "$label: worktree top-level" "$top" "$wt"
  current="$(git -C "$wt" branch --show-current 2>/dev/null)"
  assert_equals "$label: worktree branch" "$current" "$branch"
  base_branch="$(git -C "$repo" branch --show-current 2>/dev/null)"
  if [ "$current" != "$base_branch" ]; then ok=0; fi
  check "$label: worktree branch differs from base checkout" "$ok" \
    "base checkout on [$base_branch], worktree on [$current]"
}

# expect_create_failure LABEL STATUS NEEDLE REPO ARGS...: run create with
# ARGS (which name REPO through --repo) and check the failure contract:
# exit status, empty stdout, one stderr line with the prefix and NEEDLE,
# and no change to the tree, branches, worktrees or .gitignore of REPO.
expect_create_failure() {
  local label="$1" status="$2" needle="$3" repo="$4"
  local tree0 branches0 worktrees0 ignore0 lines ok=1
  shift 4
  tree0="$(state_tree "$repo")"
  branches0="$(state_branches "$repo")"
  worktrees0="$(state_worktrees "$repo")"
  ignore0="$(state_ignore "$repo")"
  run_from "$SCRATCH/elsewhere" create "$@"
  assert_status "$label: exit status" "$status"
  assert_stdout_empty "$label: stdout"
  lines="$(wc -l <"$SCRATCH/stderr.txt" | tr -d ' ')"
  assert_equals "$label: stderr line count" "$lines" 1
  case "$RUN_STDERR" in
    "dispatch-preflight: create: "*) ok=0 ;;
  esac
  check "$label: stderr prefix" "$ok" "stderr was [$RUN_STDERR]"
  assert_stderr_contains "$label: stderr reason" "$needle"
  assert_equals "$label: tree unchanged" "$(state_tree "$repo")" "$tree0"
  assert_equals "$label: branches unchanged" "$(state_branches "$repo")" "$branches0"
  assert_equals "$label: worktrees unchanged" "$(state_worktrees "$repo")" "$worktrees0"
  assert_equals "$label: .gitignore unchanged" "$(state_ignore "$repo")" "$ignore0"
}

# fallback_warning REF: the one stderr line printed when the default base
# falls past origin/main to REF (main or HEAD).
fallback_warning() {
  printf 'dispatch-preflight: create: warning: origin/main not found, using base %s' "$1"
}

test_create() {
  local root="$SCRATCH/create"
  local elsewhere="$SCRATCH/elsewhere"
  local repo older nl_name notrepo

  mkdir -p "$root" "$elsewhere"

  # AC1: success with a committed ".worktrees/" ignore pattern, run from
  # outside the repository.
  repo="$root/ok-slash"
  ignored_repo "$repo" ".worktrees/"
  run_from "$elsewhere" create worker-1 --base HEAD --repo "$repo"
  check_created "success (.worktrees/)" "$repo" worker-1 agent/worker-1

  # Same success with the plain ".worktrees" pattern (no trailing slash).
  repo="$root/ok-plain"
  ignored_repo "$repo" ".worktrees"
  run_from "$elsewhere" create worker-1 --base HEAD --repo "$repo"
  check_created "success (.worktrees)" "$repo" worker-1 agent/worker-1

  # Default base with no origin/main ref and no local main: HEAD is the base.
  repo="$root/default-head"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch -m trunk
  run_from "$elsewhere" create d3 --repo "$repo"
  check_created "default base (no origin/main)" "$repo" d3 agent/d3 "$(fallback_warning HEAD)"
  assert_worktree_tip "default base (no origin/main): branch tip" "$repo" d3 \
    "$(git -C "$repo" rev-parse HEAD 2>/dev/null)"

  # Default base with refs/remotes/origin/main at an older commit.
  repo="$root/default-origin"
  ignored_repo "$repo" ".worktrees/"
  older="$(git -C "$repo" rev-parse HEAD~1 2>/dev/null)"
  git -C "$repo" update-ref refs/remotes/origin/main "$older"
  run_from "$elsewhere" create d3b --repo "$repo"
  check_created "default base (origin/main)" "$repo" d3b agent/d3b
  assert_worktree_tip "default base (origin/main): branch tip" "$repo" d3b "$older"

  # Detached HEAD base.
  repo="$root/detached"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch -m trunk
  git -C "$repo" checkout -q --detach
  run_from "$elsewhere" create d4 --repo "$repo"
  check_created "detached HEAD base" "$repo" d4 agent/d4 "$(fallback_warning HEAD)"

  # Custom branch name; the worktree directory keeps the agent-<name> form.
  repo="$root/custom-branch"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch -m trunk
  run_from "$elsewhere" create c5 --branch feature/x/y --repo "$repo"
  check_created "custom branch" "$repo" c5 feature/x/y "$(fallback_warning HEAD)"

  # Failure contract rows that need only a plain ignored repository.
  repo="$root/fail-args"
  ignored_repo "$repo" ".worktrees/"
  expect_create_failure "no name" 2 "missing name" "$repo" --repo "$repo"
  expect_create_failure "unknown flag" 2 "unknown option" "$repo" x --bogus --repo "$repo"
  expect_create_failure "flag without value" 2 "missing value for" "$repo" x --repo "$repo" --base
  expect_create_failure "name Bad Name" 1 "invalid name" "$repo" "Bad Name" --repo "$repo"
  expect_create_failure "name ../escape" 1 "invalid name" "$repo" "../escape" --repo "$repo"
  expect_create_failure "name a/b" 1 "invalid name" "$repo" "a/b" --repo "$repo"
  nl_name=$'ok\n'
  expect_create_failure "name with trailing newline" 1 "invalid name" "$repo" "$nl_name" --repo "$repo"
  expect_create_failure "branch a..b" 1 "invalid branch name" "$repo" "a..b" --repo "$repo"
  expect_create_failure "branch x.lock" 1 "invalid branch name" "$repo" "x.lock" --repo "$repo"
  expect_create_failure "unresolvable base" 1 "base ref not found" "$repo" ub --base no-such-ref --repo "$repo"

  # Existing plain directory at the worktree path.
  repo="$root/fail-plain-dir"
  ignored_repo "$repo" ".worktrees/"
  mkdir -p "$repo/.worktrees/agent-pd"
  expect_create_failure "plain directory at worktree path" 1 "worktree path already exists" "$repo" pd --repo "$repo"

  # Existing worktree at the worktree path.
  repo="$root/fail-worktree"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" worktree add -q -b holder "$repo/.worktrees/agent-ew" HEAD
  expect_create_failure "existing worktree" 1 "worktree path already exists" "$repo" ew --repo "$repo"

  # Existing branch agent/<name>.
  repo="$root/fail-branch"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch agent/eb
  expect_create_failure "existing branch agent/<name>" 1 "branch already exists" "$repo" eb --repo "$repo"

  # --repo names a directory that is not a git repository.
  notrepo="$root/not-a-repo"
  mkdir -p "$notrepo"
  expect_create_failure "--repo not a repository" 1 "not a git repository" "$notrepo" x --repo "$notrepo"

  # Repository without an ignore rule for .worktrees.
  repo="$root/fail-not-ignored"
  make_repo "$repo"
  expect_create_failure "worktrees not ignored" 1 "not ignored" "$repo" x --repo "$repo"
  local absent_ok=1
  if [ ! -e "$repo/.gitignore" ]; then absent_ok=0; fi
  check "worktrees not ignored: .gitignore still absent" "$absent_ok" "a .gitignore was created"
}

# test_create_default_base: the default base is origin/main, then local main,
# then HEAD; a fallback past origin/main warns once, an explicit --base does not.
test_create_default_base() {
  local root="$SCRATCH/default-base"
  local elsewhere="$SCRATCH/elsewhere"
  local repo older tip_main

  mkdir -p "$root" "$elsewhere"

  # Case 1: origin/main present at an older commit; no warning.
  repo="$root/origin-present"
  ignored_repo "$repo" ".worktrees/"
  older="$(git -C "$repo" rev-parse HEAD~1 2>/dev/null)"
  git -C "$repo" update-ref refs/remotes/origin/main "$older"
  run_from "$elsewhere" create b1 --repo "$repo"
  check_created "default base (origin/main present)" "$repo" b1 agent/b1
  assert_worktree_tip "default base (origin/main present): branch tip" "$repo" b1 "$older"

  # Case 2: no origin/main; local main at an older commit; checked-out
  # branch feature/old at a newer commit. Base is main, with a warning.
  repo="$root/main-fallback"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" checkout -q -b feature/old
  git -C "$repo" branch -f main HEAD~1
  tip_main="$(git -C "$repo" rev-parse main 2>/dev/null)"
  run_from "$elsewhere" create b2 --repo "$repo"
  check_created "default base (main fallback)" "$repo" b2 agent/b2 "$(fallback_warning main)"
  assert_worktree_tip "default base (main fallback): branch tip" "$repo" b2 "$tip_main"

  # Case 3: no origin/main and no local main; the only branch is trunk.
  # Base is HEAD, with a warning.
  repo="$root/head-fallback"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch -m trunk
  run_from "$elsewhere" create b3 --repo "$repo"
  check_created "default base (HEAD fallback)" "$repo" b3 agent/b3 "$(fallback_warning HEAD)"
  assert_worktree_tip "default base (HEAD fallback): branch tip" "$repo" b3 \
    "$(git -C "$repo" rev-parse HEAD 2>/dev/null)"

  # Case 4: explicit --base HEAD in the case-2 repo; no warning.
  repo="$root/main-fallback"
  run_from "$elsewhere" create b4 --base HEAD --repo "$repo"
  check_created "explicit --base HEAD" "$repo" b4 agent/b4
  assert_worktree_tip "explicit --base HEAD: branch tip" "$repo" b4 \
    "$(git -C "$repo" rev-parse HEAD 2>/dev/null)"
}

# readonly_skip_reason REPO: prints why the read-only .worktrees cases cannot
# run (root user, or mode 555 does not block writes); prints nothing when they can.
readonly_skip_reason() {
  if [ "$(id -u)" -eq 0 ]; then
    printf 'running as root, mode 555 does not block writes'
  elif mkdir "$1/.worktrees/probe" 2>/dev/null; then
    rmdir "$1/.worktrees/probe"
    printf 'mode 555 does not block writes here'
  fi
}

# test_create_failure_after_validation: when git worktree add fails after
# validation, create leaves no branch and no worktree, and stderr holds only
# the failure line (the fallback warning is never printed before a failure).
test_create_failure_after_validation() {
  local root="$SCRATCH/failure-after-validation"
  local elsewhere="$SCRATCH/elsewhere"
  local repo reason

  mkdir -p "$root" "$elsewhere"

  # Case 1: .worktrees is read-only; base given explicitly, so no warning.
  repo="$root/readonly-explicit"
  ignored_repo "$repo" ".worktrees/"
  mkdir -p "$repo/.worktrees"
  chmod 555 "$repo/.worktrees"
  reason="$(readonly_skip_reason "$repo")"
  if [ -n "$reason" ]; then
    printf 'SKIP: read-only .worktrees, explicit --base: %s\n' "$reason"
  else
    expect_create_failure "read-only .worktrees (explicit --base)" 1 "git worktree add failed" \
      "$repo" w4 --base HEAD --repo "$repo"
    check "read-only .worktrees: no branch left" \
      "$([ -z "$(git -C "$repo" branch --list agent/w4 2>/dev/null)" ] && echo 0 || echo 1)" \
      "branch agent/w4 was left behind"
    check "read-only .worktrees: no worktree directory" \
      "$([ ! -e "$repo/.worktrees/agent-w4" ] && echo 0 || echo 1)" \
      "worktree directory was created"
  fi
  chmod 755 "$repo/.worktrees"

  # Case 2: no origin/main and no local main, so the default base falls to
  # HEAD and would warn; the failure must print only the failure line.
  repo="$root/readonly-default"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch -m trunk
  mkdir -p "$repo/.worktrees"
  chmod 555 "$repo/.worktrees"
  reason="$(readonly_skip_reason "$repo")"
  if [ -n "$reason" ]; then
    printf 'SKIP: read-only .worktrees, default base: %s\n' "$reason"
  else
    expect_create_failure "read-only .worktrees (default base)" 1 "git worktree add failed" \
      "$repo" w5 --repo "$repo"
    check "read-only .worktrees (default base): no fallback warning" \
      "$(contains_fixed "$RUN_STDERR" "warning" && echo 1 || echo 0)" \
      "stderr held the fallback warning: [$RUN_STDERR]"
    check "read-only .worktrees (default base): no branch left" \
      "$([ -z "$(git -C "$repo" branch --list agent/w5 2>/dev/null)" ] && echo 0 || echo 1)" \
      "branch agent/w5 was left behind"
  fi
  chmod 755 "$repo/.worktrees"

  # Case 3: a second positional argument is rejected before any change.
  repo="$root/second-positional"
  ignored_repo "$repo" ".worktrees/"
  expect_create_failure "second positional argument" 2 "unexpected argument" \
    "$repo" a b --repo "$repo"
}

# Test list: later todos append their test function names here.
TESTS=(
  test_dispatcher_usage
  test_create
  test_create_default_base
  test_create_failure_after_validation
)

for test_name in "${TESTS[@]}"; do
  "$test_name"
done

printf '%d passed, %d failed\n' "$PASS" "$FAIL"
if [ "$FAIL" -eq 0 ]; then
  exit 0
fi
exit 1
