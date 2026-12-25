#!/usr/bin/env bash
# Hermetic test harness for tools/dispatch_preflight/dispatch-preflight.sh.
# Runs from any working directory. Never touches the real repository or its
# .worktrees/: every test works in a scratch directory removed on exit.
# Test functions are invoked by name from the TESTS array at the bottom, so
# the analyzer cannot see their call sites. Older shellcheck versions report
# this as SC2317, newer ones as SC2329; both are disabled.
# shellcheck disable=SC2317,SC2329
set -u

# The runner must locate itself from the current directory, never through the
# caller's CDPATH (an exported CDPATH would make cd pick a same-named folder).
unset CDPATH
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

# quoted PATH: PATH as the tool prints it, quoted by printf %q (a space in
# the path becomes "\ "). Assertions that name a path expect this form.
quoted() {
  printf '%q' "$1"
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

# assert_one_error_line SUB LABEL: stderr of the last run is exactly one line
# and starts with the prefix "dispatch-preflight: SUB: ".
assert_one_error_line() {
  local lines ok=1
  lines="$(wc -l <"$SCRATCH/stderr.txt" | tr -d ' ')"
  assert_equals "$2: stderr line count" "$lines" 1
  case "$RUN_STDERR" in
    "dispatch-preflight: $1: "*) ok=0 ;;
  esac
  check "$2: stderr prefix" "$ok" "stderr was [$RUN_STDERR]"
}

# expect_failure SUB LABEL STATUS NEEDLE REPO ARGS...: run SUB (create or
# clean) from outside REPO with ARGS, and check the failure contract: exit
# status, empty stdout, one stderr line with the prefix "dispatch-preflight:
# SUB: " and NEEDLE, and no change to the tree, branches or worktrees of REPO.
expect_failure() {
  local sub="$1" label="$2" status="$3" needle="$4" repo="$5"
  local tree0 branches0 worktrees0
  shift 5
  tree0="$(state_tree "$repo")"
  branches0="$(state_branches "$repo")"
  worktrees0="$(state_worktrees "$repo")"
  run_from "$SCRATCH/elsewhere" "$sub" "$@"
  assert_status "$label: exit status" "$status"
  assert_stdout_empty "$label: stdout"
  assert_one_error_line "$sub" "$label"
  assert_stderr_contains "$label: stderr reason" "$needle"
  assert_equals "$label: tree unchanged" "$(state_tree "$repo")" "$tree0"
  assert_equals "$label: branches unchanged" "$(state_branches "$repo")" "$branches0"
  assert_equals "$label: worktrees unchanged" "$(state_worktrees "$repo")" "$worktrees0"
}

# expect_create_failure LABEL STATUS NEEDLE REPO ARGS...: expect_failure for
# the create subcommand, plus the .gitignore check (create is the only
# subcommand that could edit it, so only create checks it).
expect_create_failure() {
  local ignore0
  ignore0="$(state_ignore "$4")"
  expect_failure create "$@"
  assert_equals "$1: .gitignore unchanged" "$(state_ignore "$4")" "$ignore0"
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

  # success with a committed ".worktrees/" ignore pattern, run from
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
  run_from "$elsewhere" create default-base-head --repo "$repo"
  check_created "default base (no origin/main)" "$repo" default-base-head agent/default-base-head "$(fallback_warning HEAD)"
  assert_worktree_tip "default base (no origin/main): branch tip" "$repo" default-base-head \
    "$(git -C "$repo" rev-parse HEAD 2>/dev/null)"

  # Default base with refs/remotes/origin/main at an older commit.
  repo="$root/default-origin"
  ignored_repo "$repo" ".worktrees/"
  older="$(git -C "$repo" rev-parse HEAD~1 2>/dev/null)"
  git -C "$repo" update-ref refs/remotes/origin/main "$older"
  run_from "$elsewhere" create default-base-origin --repo "$repo"
  check_created "default base (origin/main)" "$repo" default-base-origin agent/default-base-origin
  assert_worktree_tip "default base (origin/main): branch tip" "$repo" default-base-origin "$older"

  # Detached HEAD base.
  repo="$root/detached"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch -m trunk
  git -C "$repo" checkout -q --detach
  run_from "$elsewhere" create detached-head --repo "$repo"
  check_created "detached HEAD base" "$repo" detached-head agent/detached-head "$(fallback_warning HEAD)"

  # Custom branch name; the worktree directory keeps the agent-<name> form.
  repo="$root/custom-branch"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" branch -m trunk
  run_from "$elsewhere" create custom-branch --branch feature/x/y --repo "$repo"
  check_created "custom branch" "$repo" custom-branch feature/x/y "$(fallback_warning HEAD)"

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

  # Case 5: a local branch named origin/main at HEAD sits beside
  # refs/remotes/origin/main at HEAD~1. The default base is the remote-tracking
  # ref, so the worktree starts at HEAD~1, not at the local branch.
  repo="$root/ambiguous-origin"
  ignored_repo "$repo" ".worktrees/"
  older="$(git -C "$repo" rev-parse HEAD~1 2>/dev/null)"
  git -C "$repo" update-ref refs/remotes/origin/main "$older"
  git -C "$repo" branch origin/main HEAD
  run_from "$elsewhere" create b5 --repo "$repo"
  check_created "default base (local origin/main beside remote-tracking)" "$repo" b5 agent/b5
  assert_worktree_tip "default base (local origin/main beside remote-tracking): branch tip" "$repo" b5 "$older"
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

# unreadable_skip_reason: prints why a mode 000 fixture cannot make a file
# unreadable (running as root, where reads always succeed); prints nothing
# when it can.
unreadable_skip_reason() {
  if [ "$(id -u)" -eq 0 ]; then
    printf 'running as root, mode 000 does not block reads'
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

# clean_fixture DIR NAME [BRANCH]: make_repo DIR plus the worktree
# DIR/.worktrees/agent-NAME on BRANCH (default agent/NAME) at HEAD.
clean_fixture() {
  local dir="$1" name="$2" branch="${3:-agent/$2}"
  make_repo "$dir"
  git -C "$dir" worktree add -q -b "$branch" "$dir/.worktrees/agent-$name" HEAD
}

# ignored_fixture DIR NAME: ignored_repo DIR, the worktree agent-NAME on
# agent/NAME, and an ignored ignored.log in that worktree.
ignored_fixture() {
  ignored_repo "$1" "ignored.log"
  git -C "$1" worktree add -q -b "agent/$2" "$1/.worktrees/agent-$2" HEAD
  printf 'x\n' >"$1/.worktrees/agent-$2/ignored.log"
}

# diverge_fixture DIR NAME: clean_fixture DIR NAME, then branch feat and the
# main branch both change seed.txt, so feat and main conflict. DIR is left on
# the main branch.
diverge_fixture() {
  local dir="$1" name="$2" main
  clean_fixture "$dir" "$name"
  main="$(git -C "$dir" branch --show-current)"
  git -C "$dir" checkout -q -b feat
  printf 'feat\n' >"$dir/seed.txt"
  git -C "$dir" commit -q -am "feat change"
  git -C "$dir" checkout -q "$main"
  printf 'main\n' >"$dir/seed.txt"
  git -C "$dir" commit -q -am "main change"
}

# rebase_fixture DIR NAME BACKEND: diverge_fixture DIR NAME, then feat is
# rebased onto the main branch with BACKEND (--merge or --apply). The rebase
# stops at a conflict, so DIR stays mid-rebase with HEAD detached and feat as
# the rebase's head name.
rebase_fixture() {
  local dir="$1" name="$2" backend="$3" main
  diverge_fixture "$dir" "$name"
  main="$(git -C "$dir" branch --show-current)"
  git -C "$dir" checkout -q feat
  git -C "$dir" rebase "$backend" "$main" >/dev/null 2>&1 || true
}

# prunable_rebase_fixture DIR NAME: diverge_fixture DIR NAME, then a detached
# worktree agent-gone rebases feat onto the main branch (--merge) and stops at
# the conflict, with feat as its head name. Its directory is then deleted, so
# git lists it as prunable while its private git directory remains.
prunable_rebase_fixture() {
  local dir="$1" name="$2" main
  diverge_fixture "$dir" "$name"
  main="$(git -C "$dir" branch --show-current)"
  git -C "$dir" worktree add -q --detach "$dir/.worktrees/agent-gone" feat
  git -C "$dir/.worktrees/agent-gone" rebase --merge "$main" feat >/dev/null 2>&1 || true
  rm -rf "$dir/.worktrees/agent-gone"
}

# update_refs_fixture DIR NAME: diverge_fixture DIR NAME, then the branch stack
# is made at feat, and feat is rebased onto the main branch with
# --update-refs. The rebase stops at the conflict, and the main checkout's
# rebase-merge/update-refs names refs/heads/stack while its head name is feat.
update_refs_fixture() {
  local dir="$1" name="$2" main
  diverge_fixture "$dir" "$name"
  main="$(git -C "$dir" branch --show-current)"
  git -C "$dir" branch stack feat
  git -C "$dir" checkout -q feat
  git -C "$dir" rebase --update-refs "$main" >/dev/null 2>&1 || true
}

# update_refs_skip_reason: prints why an --update-refs fixture cannot run (git
# rebase lacks --update-refs, added in git 2.38); prints nothing when it can.
update_refs_skip_reason() {
  if ! git rebase -h 2>&1 | grep -q -F -- 'update-refs'; then
    printf 'git rebase has no --update-refs (git 2.38 or later)'
  fi
}

# self_rebase_fixture DIR NAME: clean_fixture DIR NAME, then the worktree
# agent-NAME commits twice on agent/NAME and rebases both commits with an
# exec stop (-x false) after the first. The worktree stays mid-rebase on
# agent/NAME with a clean tree. The main branch then fast-forwards to
# agent/NAME, so the branch is merged into HEAD.
self_rebase_fixture() {
  local dir="$1" name="$2" wt
  clean_fixture "$dir" "$name"
  wt="$dir/.worktrees/agent-$name"
  printf 'one\n' >"$wt/one.txt"
  git -C "$wt" add one.txt
  git -C "$wt" commit -q -m "first work"
  printf 'two\n' >"$wt/two.txt"
  git -C "$wt" add two.txt
  git -C "$wt" commit -q -m "second work"
  git -C "$wt" rebase -x false HEAD~2 >/dev/null 2>&1 || true
  git -C "$dir" merge -q --ff-only "agent/$name"
}

# bare_common_fixture DIR NAME: DIR/bare.git is a bare repository holding
# main. DIR/wt is a linked worktree on main, and DIR/wt/.worktrees/agent-NAME
# is a linked worktree on agent/NAME. The bare common directory's
# rebase-merge/head-name, written by hand, names refs/heads/agent/NAME.
bare_common_fixture() {
  local dir="$1" name="$2"
  make_repo "$dir/seed"
  git init -q --bare "$dir/bare.git"
  git -C "$dir/seed" push -q "$dir/bare.git" HEAD:refs/heads/main
  git -C "$dir/bare.git" worktree add -q "$dir/wt" main
  git -C "$dir/wt" worktree add -q -b "agent/$name" "$dir/wt/.worktrees/agent-$name" HEAD
  mkdir -p "$dir/bare.git/rebase-merge"
  printf 'refs/heads/agent/%s\n' "$name" >"$dir/bare.git/rebase-merge/head-name"
}

# separate_git_dir_rebase_fixture DIR NAME: DIR is a checkout whose git
# directory is DIR.sep.git (git init --separate-git-dir), with core.bare
# unset. The worktree agent-NAME is on agent/NAME. Feat and the main branch
# conflict as in diverge_fixture, and DIR is left mid-rebase on feat.
separate_git_dir_rebase_fixture() {
  local dir="$1" name="$2" main
  mkdir -p "$dir"
  git init -q --separate-git-dir "$dir.sep.git" "$dir"
  git -C "$dir" config user.name "Harness Test"
  git -C "$dir" config user.email "harness@example.invalid"
  git -C "$dir" config commit.gpgsign false
  printf 'seed\n' >"$dir/seed.txt"
  git -C "$dir" add seed.txt
  git -C "$dir" commit -q -m "seed"
  git -C "$dir" config --unset core.bare
  git -C "$dir" worktree add -q -b "agent/$name" "$dir/.worktrees/agent-$name" HEAD
  main="$(git -C "$dir" branch --show-current)"
  git -C "$dir" checkout -q -b feat
  printf 'feat\n' >"$dir/seed.txt"
  git -C "$dir" commit -q -am "feat change"
  git -C "$dir" checkout -q "$main"
  printf 'main\n' >"$dir/seed.txt"
  git -C "$dir" commit -q -am "main change"
  git -C "$dir" checkout -q feat
  git -C "$dir" rebase --merge "$main" >/dev/null 2>&1 || true
}

# branch_exists REPO BRANCH: succeeds when refs/heads/BRANCH exists in REPO.
branch_exists() {
  git -C "$1" rev-parse --verify -q "refs/heads/$2" >/dev/null 2>&1
}

# worktree_gone REPO NAME: succeeds when REPO/.worktrees/agent-NAME is absent.
worktree_gone() {
  [ ! -e "$1/.worktrees/agent-$2" ]
}

# check_clean_removed LABEL REPO NAME BRANCH: success contract of clean after
# run_from or run_script: exit 0, the one stdout line, empty stderr, the
# worktree and branch gone, and one worktree left in REPO.
check_clean_removed() {
  local label="$1" repo="$2" name="$3" branch="$4"
  local ok=1 lines
  assert_status "$label: exit status" 0
  assert_stdout_equals "$label: stdout" \
    "Removed worktree $(physical "$repo")/.worktrees/agent-$name and branch $branch"
  assert_equals "$label: stderr" "$RUN_STDERR" ""
  if worktree_gone "$repo" "$name"; then ok=0; fi
  check "$label: worktree removed" "$ok" "worktree directory still present"
  ok=1
  if ! branch_exists "$repo" "$branch"; then ok=0; fi
  check "$label: branch deleted" "$ok" "branch $branch still present"
  lines="$(state_worktrees "$repo" | wc -l | tr -d ' ')"
  assert_equals "$label: worktree list lines" "$lines" 1
}

# check_clean_intact LABEL REPO NAME BRANCH: after a refused clean, the
# worktree directory and the branch are still in place.
check_clean_intact() {
  local label="$1" repo="$2" name="$3" branch="$4"
  local ok=1
  if ! worktree_gone "$repo" "$name"; then ok=0; fi
  check "$label: worktree intact" "$ok" "worktree directory was removed"
  ok=1
  if branch_exists "$repo" "$branch"; then ok=0; fi
  check "$label: branch intact" "$ok" "branch $branch was removed"
}

# expect_clean_failure LABEL STATUS NEEDLE REPO ARGS...: expect_failure for
# the clean subcommand.
expect_clean_failure() {
  expect_failure clean "$@"
}

test_clean() {
  local root="$SCRATCH/clean"
  local elsewhere="$SCRATCH/elsewhere"
  local repo other plain notrepo plain_status plain_gone clean_gone seed ok reason ce_main

  mkdir -p "$root" "$elsewhere"

  # Clean worktree and branch agent/rev-1 at HEAD, run from
  # inside the repository (default --repo) with --require-clean and
  # --force-branch.
  repo="$root/clean-rev1"
  clean_fixture "$repo" rev-1
  run_from "$repo" clean rev-1 --require-clean --force-branch
  check_clean_removed "removal of a clean worktree" "$repo" rev-1 agent/rev-1

  # Success without --force-branch when the branch is merged into HEAD, run
  # from another directory with --repo.
  repo="$root/merged"
  clean_fixture "$repo" rev-2
  run_from "$elsewhere" clean rev-2 --repo "$repo"
  check_clean_removed "merged branch without --force-branch" "$repo" rev-2 agent/rev-2

  # Success with --branch where the worktree name differs from the branch.
  repo="$root/branch-flag"
  clean_fixture "$repo" c3 feature/x/y
  run_from "$elsewhere" clean c3 --branch feature/x/y --repo "$repo"
  check_clean_removed "--branch feature/x/y" "$repo" c3 feature/x/y

  # Success with an explicit --checkout equal to --repo.
  repo="$root/checkout-flag"
  clean_fixture "$repo" rev-5
  run_from "$elsewhere" clean rev-5 --repo "$repo" --checkout "$repo"
  check_clean_removed "explicit --checkout" "$repo" rev-5 agent/rev-5

  # refusal: a modified tracked file.
  repo="$root/dirty-tracked"
  clean_fixture "$repo" rev-3
  printf 'changed\n' >"$repo/.worktrees/agent-rev-3/seed.txt"
  expect_clean_failure "modified tracked file" 1 "worktree is not clean" \
    "$repo" rev-3 --repo "$repo" --require-clean --force-branch
  check_clean_intact "modified tracked file" "$repo" rev-3 agent/rev-3
  assert_equals "modified tracked file: content kept" \
    "$(cat "$repo/.worktrees/agent-rev-3/seed.txt")" "changed"

  # refusal: an untracked file notes.txt.
  repo="$root/dirty-untracked"
  clean_fixture "$repo" rev-3b
  printf 'notes\n' >"$repo/.worktrees/agent-rev-3b/notes.txt"
  expect_clean_failure "untracked notes.txt" 1 "worktree is not clean" \
    "$repo" rev-3b --repo "$repo" --require-clean --force-branch
  check_clean_intact "untracked notes.txt" "$repo" rev-3b agent/rev-3b
  assert_equals "untracked notes.txt: file kept" \
    "$(cat "$repo/.worktrees/agent-rev-3b/notes.txt")" "notes"

  # Without --require-clean, a dirty tree (modified tracked and untracked)
  # reaches git worktree remove, which refuses.
  repo="$root/dirty-no-require"
  clean_fixture "$repo" rev-4
  printf 'changed\n' >"$repo/.worktrees/agent-rev-4/seed.txt"
  printf 'notes\n' >"$repo/.worktrees/agent-rev-4/notes.txt"
  expect_clean_failure "dirty without --require-clean" 1 "git worktree remove failed" \
    "$repo" rev-4 --repo "$repo"
  check_clean_intact "dirty without --require-clean" "$repo" rev-4 agent/rev-4

  # Ignored-only dirt: observe plain git worktree remove on a twin fixture,
  # then clean must give the same exit status and worktree state.
  repo="$root/ignored-plain"
  ignored_fixture "$repo" ig
  git -C "$repo" worktree remove "$repo/.worktrees/agent-ig" >/dev/null 2>&1
  plain_status=$?
  if worktree_gone "$repo" ig; then plain_gone=yes; else plain_gone=no; fi
  repo="$root/ignored-clean"
  ignored_fixture "$repo" ig
  run_from "$elsewhere" clean ig --repo "$repo"
  assert_equals "ignored-only: exit status matches plain worktree remove" \
    "$RUN_STATUS" "$plain_status"
  if worktree_gone "$repo" ig; then clean_gone=yes; else clean_gone=no; fi
  assert_equals "ignored-only: worktree state matches plain worktree remove" \
    "$clean_gone" "$plain_gone"

  # Unmerged branch: a commit on agent/un1 that HEAD does not contain.
  repo="$root/unmerged"
  clean_fixture "$repo" un1
  printf 'more\n' >"$repo/.worktrees/agent-un1/more.txt"
  git -C "$repo/.worktrees/agent-un1" add more.txt
  git -C "$repo/.worktrees/agent-un1" commit -q -m "unmerged work"
  expect_clean_failure "unmerged branch" 1 "branch is not fully merged" \
    "$repo" un1 --repo "$repo"
  check_clean_intact "unmerged branch" "$repo" un1 agent/un1
  run_from "$elsewhere" clean un1 --repo "$repo" --force-branch
  check_clean_removed "unmerged with --force-branch" "$repo" un1 agent/un1

  # Branch checked out in another worktree: the branch main is checked out in
  # the repository, while the worktree agent-ce1 is on agent/ce1. git refuses
  # to delete a branch checked out elsewhere with -d or -D, so clean refuses
  # with and without --force-branch, before any change.
  repo="$root/checked-out-elsewhere"
  clean_fixture "$repo" ce1
  ce_main="$(git -C "$repo" branch --show-current)"
  expect_clean_failure "branch checked out in another worktree" 1 "checked out in another worktree" \
    "$repo" ce1 --branch "$ce_main" --repo "$repo"
  check_clean_intact "branch checked out in another worktree" "$repo" ce1 "$ce_main"
  expect_clean_failure "branch checked out in another worktree, --force-branch" 1 "checked out in another worktree" \
    "$repo" ce1 --branch "$ce_main" --repo "$repo" --force-branch
  check_clean_intact "branch checked out in another worktree, --force-branch" "$repo" ce1 "$ce_main"

  # Branch mid-rebase in the main checkout: feat is the branch the rebase
  # started from, and HEAD is detached, so %(worktreepath) does not show it.
  # Clean refuses before any change, with and without --force-branch. The
  # path has a space, so the refusal line must name it whole, quoted by %q.
  repo="$root/rebase in progress/repo"
  rebase_fixture "$repo" rb1 --merge
  expect_clean_failure "branch mid-rebase in another worktree" 1 "in use by a rebase or bisect" \
    "$repo" rb1 --branch feat --repo "$repo"
  assert_stderr_contains "branch mid-rebase in another worktree: stderr names path" \
    "rebase\\ in\\ progress/repo"
  check_clean_intact "branch mid-rebase in another worktree" "$repo" rb1 feat
  expect_clean_failure "branch mid-rebase in another worktree, --force-branch" 1 \
    "in use by a rebase or bisect" "$repo" rb1 --branch feat --repo "$repo" --force-branch
  check_clean_intact "branch mid-rebase in another worktree, --force-branch" "$repo" rb1 feat

  # The same refusal for a rebase on the apply backend (rebase-apply state).
  repo="$root/rebase-apply"
  rebase_fixture "$repo" rb2 --apply
  expect_clean_failure "branch mid-apply-rebase in another worktree" 1 \
    "in use by a rebase or bisect" "$repo" rb2 --branch feat --repo "$repo"
  check_clean_intact "branch mid-apply-rebase in another worktree" "$repo" rb2 feat

  # Branch that a bisect started from: BISECT_START names feat, and HEAD is
  # detached while the bisect runs. Refused with and without --force-branch.
  repo="$root/bisect-in-progress"
  clean_fixture "$repo" bs1
  seed="$(git -C "$repo" rev-parse HEAD)"
  git -C "$repo" checkout -q -b feat
  printf 'two\n' >"$repo/seed.txt"
  git -C "$repo" commit -q -am "two"
  printf 'three\n' >"$repo/seed.txt"
  git -C "$repo" commit -q -am "three"
  git -C "$repo" bisect start HEAD "$seed" >/dev/null 2>&1
  expect_clean_failure "branch used by a bisect in another worktree" 1 \
    "in use by a rebase or bisect" "$repo" bs1 --branch feat --repo "$repo"
  check_clean_intact "branch used by a bisect in another worktree" "$repo" bs1 feat
  expect_clean_failure "branch used by a bisect in another worktree, --force-branch" 1 \
    "in use by a rebase or bisect" "$repo" bs1 --branch feat --repo "$repo" --force-branch
  check_clean_intact "branch used by a bisect in another worktree, --force-branch" "$repo" bs1 feat

  # Prunable worktree: the detached worktree agent-gone is mid-rebase on feat
  # and its directory is deleted. git still refuses to delete feat, so clean
  # must refuse first, with and without --force-branch, naming the directory
  # that is gone. The cleaned worktree is px on agent/px.
  repo="$root/prunable-rebase"
  prunable_rebase_fixture "$repo" px
  expect_clean_failure "prunable worktree mid-rebase on feat" 1 "in use by a rebase or bisect" \
    "$repo" px --branch feat --repo "$repo"
  assert_stderr_contains "prunable worktree mid-rebase on feat: stderr names the gone worktree" "agent-gone"
  check_clean_intact "prunable worktree mid-rebase on feat" "$repo" px agent/px
  ok=1
  if branch_exists "$repo" feat; then ok=0; fi
  check "prunable worktree mid-rebase on feat: branch feat intact" "$ok" "branch feat was removed"
  expect_clean_failure "prunable worktree mid-rebase on feat, --force-branch" 1 \
    "in use by a rebase or bisect" "$repo" px --branch feat --repo "$repo" --force-branch
  assert_stderr_contains "prunable worktree mid-rebase on feat, --force-branch: stderr names the gone worktree" "agent-gone"
  check_clean_intact "prunable worktree mid-rebase on feat, --force-branch" "$repo" px agent/px
  ok=1
  if branch_exists "$repo" feat; then ok=0; fi
  check "prunable worktree mid-rebase on feat, --force-branch: branch feat intact" "$ok" "branch feat was removed"

  # --update-refs rebase in the main checkout: its head name is feat, but
  # rebase-merge/update-refs names refs/heads/stack, which git would move and
  # refuse to delete. Clean refuses stack with and without --force-branch.
  reason="$(update_refs_skip_reason)"
  if [ -n "$reason" ]; then
    printf 'SKIP: --update-refs rebase: %s\n' "$reason"
  else
    repo="$root/update-refs-rebase"
    update_refs_fixture "$repo" ur1
    expect_clean_failure "branch named by an --update-refs rebase" 1 "in use by a rebase or bisect" \
      "$repo" ur1 --branch stack --repo "$repo"
    check_clean_intact "branch named by an --update-refs rebase" "$repo" ur1 agent/ur1
    ok=1
    if branch_exists "$repo" stack; then ok=0; fi
    check "branch named by an --update-refs rebase: branch stack intact" "$ok" "branch stack was removed"
    expect_clean_failure "branch named by an --update-refs rebase, --force-branch" 1 \
      "in use by a rebase or bisect" "$repo" ur1 --branch stack --repo "$repo" --force-branch
    check_clean_intact "branch named by an --update-refs rebase, --force-branch" "$repo" ur1 agent/ur1
    ok=1
    if branch_exists "$repo" stack; then ok=0; fi
    check "branch named by an --update-refs rebase, --force-branch: branch stack intact" "$ok" "branch stack was removed"
  fi

  # The worktree being cleaned is itself mid-rebase on its branch, stopped at
  # an exec with a clean tree. Its private directory names agent/sr, but git
  # removes that directory with the worktree, so the state is not a refusal.
  repo="$root/self-rebase"
  self_rebase_fixture "$repo" sr
  ok=1
  if [ -d "$(git -C "$repo/.worktrees/agent-sr" rev-parse --path-format=absolute --git-path rebase-merge)" ]; then ok=0; fi
  check "self-rebase fixture: worktree is mid-rebase" "$ok" "no rebase-merge state in the worktree"
  run_from "$elsewhere" clean sr --repo "$repo" --require-clean
  check_clean_removed "worktree mid-rebase on its own branch" "$repo" sr agent/sr

  # Bare common directory: its rebase-merge/head-name names agent/bc1, the
  # branch of the cleaned worktree. A bare repository has no checkout, so
  # that file is no worktree's state. Clean succeeds, and git deletes the
  # branch once the worktree is gone.
  repo="$root/bare-common"
  bare_common_fixture "$repo" bc1
  run_from "$elsewhere" clean bc1 --repo "$repo/wt"
  assert_status "bare common directory naming the branch: exit status" 0
  assert_stdout_equals "bare common directory naming the branch: stdout" \
    "Removed worktree $(physical "$repo/wt")/.worktrees/agent-bc1 and branch agent/bc1"
  assert_equals "bare common directory naming the branch: stderr" "$RUN_STDERR" ""
  ok=1
  if worktree_gone "$repo/wt" bc1; then ok=0; fi
  check "bare common directory naming the branch: worktree removed" "$ok" "worktree directory still present"
  ok=1
  if ! branch_exists "$repo/bare.git" agent/bc1; then ok=0; fi
  check "bare common directory naming the branch: branch deleted" "$ok" "branch agent/bc1 still present"

  # Non-bare repository with core.bare unset: the main checkout is mid-rebase
  # on feat. Only core.bare true makes a common directory bare, so the
  # checkout's rebase state is read and clean refuses before any change.
  # rev-parse --is-bare-repository, run in the git directory, would say true.
  repo="$root/unset-core-bare"
  rebase_fixture "$repo" nb1 --merge
  git -C "$repo" config --unset core.bare
  ok=1
  if [ -d "$(git -C "$repo" rev-parse --path-format=absolute --git-path rebase-merge)" ]; then ok=0; fi
  check "core.bare unset: main checkout is mid-rebase" "$ok" "no rebase-merge state in the main checkout"
  expect_clean_failure "core.bare unset, main mid-rebase on feat, --force-branch" 1 \
    "in use by a rebase or bisect" "$repo" nb1 --branch feat --repo "$repo" --force-branch
  check_clean_intact "core.bare unset, main mid-rebase on feat, --force-branch" "$repo" nb1 feat

  # The same refusal with a separate git directory and core.bare unset.
  repo="$root/separate-git-dir"
  separate_git_dir_rebase_fixture "$repo" sg1
  ok=1
  if [ -d "$(git -C "$repo" rev-parse --path-format=absolute --git-path rebase-merge)" ]; then ok=0; fi
  check "separate git dir: main checkout is mid-rebase" "$ok" "no rebase-merge state in the main checkout"
  expect_clean_failure "separate git dir, core.bare unset, main mid-rebase on feat, --force-branch" 1 \
    "in use by a rebase or bisect" "$repo" sg1 --branch feat --repo "$repo" --force-branch
  check_clean_intact "separate git dir, core.bare unset, main mid-rebase on feat, --force-branch" "$repo" sg1 feat
  ok=1
  if contains_fixed "$RUN_STDERR" "$(quoted "$(physical "$repo").sep.git")"; then ok=0; fi
  check "separate git dir: message names the git directory" "$ok" "stderr was [$RUN_STDERR]"

  # Upstream rule: agent/ub1 has an upstream at the first commit, and a second
  # commit merged into HEAD but not pushed. git branch -d compares with the
  # upstream and refuses, so clean refuses before any change.
  repo="$root/upstream-unmerged"
  clean_fixture "$repo" ub1
  git init -q --bare "$root/upstream-unmerged-origin.git"
  git -C "$repo" remote add origin "$root/upstream-unmerged-origin.git"
  git -C "$repo/.worktrees/agent-ub1" push -q -u origin agent/ub1
  printf 'more\n' >"$repo/.worktrees/agent-ub1/more.txt"
  git -C "$repo/.worktrees/agent-ub1" add more.txt
  git -C "$repo/.worktrees/agent-ub1" commit -q -m "unpushed work"
  git -C "$repo" merge -q --ff-only agent/ub1
  expect_clean_failure "merged into HEAD, not into upstream" 1 "branch is not fully merged" \
    "$repo" ub1 --repo "$repo"
  check_clean_intact "merged into HEAD, not into upstream" "$repo" ub1 agent/ub1

  # Argument and name failures, on a repository with a live worktree rev-1.
  repo="$root/fail-args"
  clean_fixture "$repo" rev-1
  expect_clean_failure "no name" 2 "missing name" "$repo" --repo "$repo"
  expect_clean_failure "unknown flag" 2 "unknown option" "$repo" rev-1 --bogus --repo "$repo"
  expect_clean_failure "flag without value" 2 "missing value for" "$repo" rev-1 --repo
  expect_clean_failure "second positional" 2 "unexpected argument" "$repo" rev-1 extra --repo "$repo"
  expect_clean_failure "name Bad Name" 1 "invalid name" "$repo" "Bad Name" --repo "$repo"
  expect_clean_failure "name ../x" 1 "invalid name" "$repo" "../x" --repo "$repo"

  # --repo is not a git repository.
  notrepo="$root/not-a-repo"
  mkdir -p "$notrepo"
  expect_clean_failure "--repo not a repository" 1 "not a git repository" \
    "$notrepo" rev-1 --repo "$notrepo"

  # --checkout is a repository of its own, or a plain directory.
  repo="$root/fail-checkout"
  clean_fixture "$repo" rev-1
  other="$root/other-repo"
  make_repo "$other"
  expect_clean_failure "checkout of another repository" 1 "checkout is not a worktree of repo" \
    "$repo" rev-1 --repo "$repo" --checkout "$other"
  plain="$root/plain-checkout"
  mkdir -p "$plain"
  expect_clean_failure "checkout not a git directory" 1 "checkout is not a worktree of repo" \
    "$repo" rev-1 --repo "$repo" --checkout "$plain"

  # --checkout equal to the cleaned worktree, or inside it: refused before any
  # change, because removing the worktree would take the checkout with it.
  repo="$root/checkout-is-worktree"
  clean_fixture "$repo" ck1
  expect_clean_failure "checkout equal to the cleaned worktree" 1 "cleaned worktree or inside it" \
    "$repo" ck1 --repo "$repo" --checkout "$repo/.worktrees/agent-ck1"
  check_clean_intact "checkout equal to the cleaned worktree" "$repo" ck1 agent/ck1
  mkdir -p "$repo/.worktrees/agent-ck1/sub"
  expect_clean_failure "checkout inside the cleaned worktree" 1 "cleaned worktree or inside it" \
    "$repo" ck1 --repo "$repo" --checkout "$repo/.worktrees/agent-ck1/sub"
  check_clean_intact "checkout inside the cleaned worktree" "$repo" ck1 agent/ck1

  # A sibling worktree whose name only shares a prefix with the cleaned one
  # (agent-c10 against agent-c1) is not inside it: the clean succeeds.
  repo="$root/checkout-sibling"
  clean_fixture "$repo" c1
  git -C "$repo" worktree add -q -b agent/c10 "$repo/.worktrees/agent-c10" HEAD
  run_from "$elsewhere" clean c1 --repo "$repo" --checkout "$repo/.worktrees/agent-c10"
  assert_status "checkout agent-c10 sibling of agent-c1: exit status" 0
  assert_stdout_equals "checkout agent-c10 sibling of agent-c1: stdout" \
    "Removed worktree $(physical "$repo")/.worktrees/agent-c1 and branch agent/c1"
  assert_equals "checkout agent-c10 sibling of agent-c1: stderr" "$RUN_STDERR" ""
  ok=1
  if worktree_gone "$repo" c1; then ok=0; fi
  check "checkout agent-c10 sibling of agent-c1: worktree removed" "$ok" "worktree agent-c1 still present"
  ok=1
  if ! branch_exists "$repo" agent/c1; then ok=0; fi
  check "checkout agent-c10 sibling of agent-c1: branch deleted" "$ok" "branch agent/c1 still present"
  ok=1
  if ! worktree_gone "$repo" c10; then ok=0; fi
  check "checkout agent-c10 sibling of agent-c1: checkout kept" "$ok" "worktree agent-c10 removed"

  # No such worktree: absent, or a plain directory git does not know.
  repo="$root/fail-no-worktree"
  make_repo "$repo"
  expect_clean_failure "no such worktree (absent)" 1 "no such worktree" \
    "$repo" ghost --repo "$repo"
  mkdir -p "$repo/.worktrees/agent-pd"
  expect_clean_failure "no such worktree (plain directory)" 1 "no such worktree" \
    "$repo" pd --repo "$repo"
  local dir_ok=1
  if [ -d "$repo/.worktrees/agent-pd" ]; then dir_ok=0; fi
  check "no such worktree (plain directory): directory kept" "$dir_ok" "plain directory was removed"

  # No such branch: the worktree exists, the named branch does not.
  repo="$root/fail-no-branch"
  clean_fixture "$repo" nb
  expect_clean_failure "no such branch" 1 "no such branch" \
    "$repo" nb --branch no/such --repo "$repo"
  check_clean_intact "no such branch" "$repo" nb agent/nb
}

# test_clean_cdpath: an exported CDPATH must not change what clean resolves
# for a relative --checkout, and must not add cd output to create or clean.
# Only the first case below fails when the tool stops unsetting CDPATH; the
# create and normal clean cases pin behavior that CDPATH did not change.
# Each CDPATH is set on one call only, through a prefix assignment.
test_clean_cdpath() {
  local root="$SCRATCH/cdpath"
  local repo cdp

  mkdir -p "$root"

  # The relative checkout .worktrees/agent-c1 is the cleaned worktree itself.
  # CDPATH names a plain folder of the same relative path. The guard must
  # resolve the checkout from the repository top, refuse, and change nothing.
  repo="$root/clean-refuse"
  ignored_repo "$repo" ".worktrees/"
  git -C "$repo" worktree add -q -b agent/c1 "$repo/.worktrees/agent-c1" HEAD
  cdp="$root/clean-refuse-cdpath"
  mkdir -p "$cdp/.worktrees/agent-c1"
  CDPATH="$cdp" run_from "$repo" clean c1 --checkout .worktrees/agent-c1 --repo "$repo"
  assert_status "CDPATH relative checkout inside the cleaned worktree: exit status" 1
  assert_stdout_empty "CDPATH relative checkout inside the cleaned worktree: stdout"
  assert_stderr_contains "CDPATH relative checkout inside the cleaned worktree: stderr" \
    "cleaned worktree or inside it"
  check_clean_intact "CDPATH relative checkout inside the cleaned worktree" "$repo" c1 agent/c1

  # create with a relative --repo under CDPATH: a plain folder named repo-rel
  # sits in CDPATH, and the worktree must still land in the real repo-rel.
  repo="$root/create-top/repo-rel"
  ignored_repo "$repo" ".worktrees/"
  cdp="$root/create-cdpath"
  mkdir -p "$cdp/repo-rel"
  CDPATH="$cdp" run_from "$root/create-top" create zz --base HEAD --repo repo-rel
  check_created "CDPATH relative --repo create" "$repo" zz agent/zz

  # A normal clean under CDPATH: no cd output on stdout beyond the removal line.
  repo="$root/clean-normal"
  clean_fixture "$repo" n2
  cdp="$root/clean-normal-cdpath"
  mkdir -p "$cdp"
  CDPATH="$cdp" run_from "$repo" clean n2 --repo . --checkout .
  check_clean_removed "CDPATH normal clean" "$repo" n2 agent/n2
}

# test_runner_cdpath: the runner must find its own directory when the caller
# exports a CDPATH that holds a folder named tests. The nested run uses
# DP_NESTED=1, so only test_dispatcher_usage runs inside it.
test_runner_cdpath() {
  local cdp="$SCRATCH/runner-cdpath"
  local out status last

  mkdir -p "$cdp/tests"
  out="$(cd "$SCRIPT_DIR/.." && CDPATH="$cdp" DP_NESTED=1 bash tests/run.sh 2>/dev/null)"
  status=$?
  last="$(printf '%s\n' "$out" | tail -n 1)"

  RUN_STATUS=$status
  RUN_STDOUT="$out"
  assert_status "runner under CDPATH: exit status" 0

  local ok=1
  case "$last" in
    *" 0 failed") ok=0 ;;
  esac
  check "runner under CDPATH: last line reports 0 failed" "$ok" "last line was [$last]"
}

# test_spaced_path: check-prompt on a directory whose name has a space. It
# does not depend on TMPDIR. A missing file there exits 2 with empty stdout
# and names the path quoted by printf %q; a clean file there exits 0 and
# prints "0 hits".
test_spaced_path() {
  local dir="$SCRATCH/dir with space"

  mkdir -p "$dir"

  run_script check-prompt "$dir/nope.md"
  assert_status "spaced path, missing file: exit status" 2
  assert_stdout_empty "spaced path, missing file: stdout"
  assert_stderr_contains "spaced path, missing file: stderr names path quoted" "$(quoted "$dir/nope.md")"

  printf '%s\n' "Plain ASCII text." >"$dir/clean.md"
  run_script check-prompt "$dir/clean.md"
  assert_status "spaced path, clean file: exit status" 0
  assert_stdout_equals "spaced path, clean file: stdout" "0 hits"
}

# check_admin_refused LABEL REPO: after a refused clean of agent-c1 whose
# --checkout is a git admin directory, the run exited 2 with empty stdout and
# one error line naming the git admin directory, and the worktree directory,
# its admin directory and branch agent/c1 are all still in place.
check_admin_refused() {
  local label="$1" repo="$2" admin ok=1
  admin="$(physical "$repo")/.git/worktrees/agent-c1"
  assert_status "$label: exit status" 2
  assert_stdout_empty "$label: stdout"
  assert_one_error_line clean "$label"
  assert_stderr_contains "$label: stderr reason" "git admin"
  check_clean_intact "$label" "$repo" c1 agent/c1
  if [ -d "$admin" ]; then ok=0; fi
  check "$label: admin directory intact" "$ok" "admin directory $admin was removed"
}

# clean_admin_case LABEL REPO FROM CHECKOUT: run clean c1 from the directory
# FROM with --checkout CHECKOUT, then check the admin-directory refusal.
clean_admin_case() {
  local label="$1" repo="$2" from="$3" checkout="$4"
  run_from "$from" clean c1 --repo "$repo" --checkout "$checkout"
  check_admin_refused "$label" "$repo"
}

# test_clean_admin_checkout: clean refuses a --checkout that is a git admin
# directory (or a path inside one), exits 2 and changes nothing. A checkout
# that is a plain non-git directory still exits 1.
test_clean_admin_checkout() {
  local root="$SCRATCH/clean-admin"
  local elsewhere="$SCRATCH/elsewhere"
  local repo admin plain

  mkdir -p "$root" "$elsewhere"

  # (1) absolute admin path.
  repo="$root/abs"
  clean_fixture "$repo" c1
  admin="$(physical "$repo")/.git/worktrees/agent-c1"
  clean_admin_case "admin absolute path" "$repo" "$elsewhere" "$admin"

  # (2) relative admin path, run from the repository.
  repo="$root/rel"
  clean_fixture "$repo" c1
  clean_admin_case "admin relative path" "$repo" "$repo" .git/worktrees/agent-c1

  # (3) absolute admin path with a trailing slash.
  repo="$root/slash"
  clean_fixture "$repo" c1
  admin="$(physical "$repo")/.git/worktrees/agent-c1"
  clean_admin_case "admin path with trailing slash" "$repo" "$elsewhere" "$admin/"

  # (4) a sub-path inside the admin directory.
  repo="$root/sub"
  clean_fixture "$repo" c1
  admin="$(physical "$repo")/.git/worktrees/agent-c1"
  mkdir -p "$admin/logs"
  clean_admin_case "admin sub-path" "$repo" "$elsewhere" "$admin/logs"

  # (5) the admin directory of a different worktree, agent-c2, while agent-c1
  # is the one cleaned.
  repo="$root/other"
  clean_fixture "$repo" c1
  git -C "$repo" worktree add -q -b agent/c2 "$repo/.worktrees/agent-c2" HEAD
  clean_admin_case "admin of another worktree" "$repo" "$elsewhere" "$(physical "$repo")/.git/worktrees/agent-c2"

  # (6) the worktrees folder of the admin directory itself.
  repo="$root/folder"
  clean_fixture "$repo" c1
  clean_admin_case "admin worktrees folder itself" "$repo" "$elsewhere" "$(physical "$repo")/.git/worktrees"

  # A plain non-git directory as the checkout keeps the exit-1 refusal.
  repo="$root/plain"
  clean_fixture "$repo" c1
  plain="$root/plain-dir"
  mkdir -p "$plain"
  expect_clean_failure "plain directory checkout still exit 1" 1 "checkout is not a worktree of repo" \
    "$repo" c1 --repo "$repo" --checkout "$plain"
}

# test_check_prompt: the check-prompt subcommand against the prompt contract.
# Fixtures are written into SCRATCH/prompt; the real repository is untouched.
test_check_prompt() {
  local dir="$SCRATCH/prompt"
  local f g h i utf8_locale expected ok lines n first_out reason

  mkdir -p "$dir"

  # Clean file: plain ASCII with no forbidden pattern.
  f="$dir/clean.md"
  printf '%s\n' "Plain ASCII text." "Nothing forbidden in this file." >"$f"
  run_script check-prompt "$f"
  assert_status "clean: exit status" 0
  assert_stdout_equals "clean: stdout" "0 hits"
  assert_stderr_empty "clean: stderr"

  # Word tokens: positives, one per word; then negatives (longer words, lower case).
  f="$dir/word-pos.md"
  printf '%s\n' "TODO: fix" "FIXME here" "HACK around" "XXX marker" \
    "PLACEHOLDER text" "TBD later" >"$f"
  run_script check-prompt "$f"
  assert_status "word-token positives: exit status" 1
  assert_stdout_equals "word-token positives: stdout" \
    "$(printf '%s\n' "$f:1: word-token" "$f:2: word-token" "$f:3: word-token" \
      "$f:4: word-token" "$f:5: word-token" "$f:6: word-token" "6 hits")"
  assert_stderr_empty "word-token positives: stderr"

  f="$dir/word-neg.md"
  printf '%s\n' "TODOS list" "FIXMES list" "HACKS list" "XXXL size" \
    "PLACEHOLDERS list" "TBDS list" "ATODO suffix" "todo lower" \
    "hack lower" "placeholder lower" >"$f"
  run_script check-prompt "$f"
  assert_status "word-token negatives: exit status" 0
  assert_stdout_equals "word-token negatives: stdout" "0 hits"
  assert_stderr_empty "word-token negatives: stderr"

  # Unclear marker: literal "[UNCLEAR:" hits without the flag.
  f="$dir/unclear-pos.md"
  printf '%s\n' "[UNCLEAR: optional?]" "[UNCLEAR: other]" >"$f"
  run_script check-prompt "$f"
  assert_status "unclear-marker positives: exit status" 1
  assert_stdout_equals "unclear-marker positives: stdout" \
    "$(printf '%s\n' "$f:1: unclear-marker" "$f:2: unclear-marker" "2 hits")"
  assert_stderr_empty "unclear-marker positives: stderr"

  # Hash digits: positives include a hex colour; negatives have no digits after #.
  f="$dir/hash-pos.md"
  printf '%s\n' "Step #7 follows." "Colour #123456 is hex." >"$f"
  run_script check-prompt "$f"
  assert_status "hash-digits positives: exit status" 1
  assert_stdout_equals "hash-digits positives: stdout" \
    "$(printf '%s\n' "$f:1: hash-digits" "$f:2: hash-digits" "2 hits")"
  assert_stderr_empty "hash-digits positives: stderr"

  f="$dir/hash-neg.md"
  printf '%s\n' "# Heading only" "Colour #abc and a # b" >"$f"
  run_script check-prompt "$f"
  assert_status "hash-digits negatives: exit status" 0
  assert_stdout_equals "hash-digits negatives: stdout" "0 hits"
  assert_stderr_empty "hash-digits negatives: stderr"

  # Issue reference: line 2 also carries hash-digits, so hit order within the
  # line is not fixed; each expected line is checked by membership.
  f="$dir/issue-pos.md"
  printf '%s\n' "issue 123" "issue #123" "Issue 123" "Issues 123" "ISSUE 5" >"$f"
  run_script check-prompt "$f"
  assert_status "issue-reference positives: exit status" 1
  for expected in "$f:1: issue-reference" "$f:2: issue-reference" \
    "$f:2: hash-digits" "$f:3: issue-reference" "$f:4: issue-reference" \
    "$f:5: issue-reference"; do
    ok=1
    if printf '%s\n' "$RUN_STDOUT" | grep -qxF -- "$expected"; then ok=0; fi
    check "issue-reference positives: hit [$expected]" "$ok" "stdout was [$RUN_STDOUT]"
  done
  n="$(printf '%s\n' "$RUN_STDOUT" | grep -c ' issue-reference$')"
  assert_equals "issue-reference positives: issue-reference hit count" "$n" 5
  lines="$(printf '%s\n' "$RUN_STDOUT" | tail -n 1)"
  assert_equals "issue-reference positives: total line" "$lines" "6 hits"
  assert_stderr_empty "issue-reference positives: stderr"

  f="$dir/issue-neg.md"
  printf '%s\n' "We track issues in the tracker." "Open an issue number later." >"$f"
  run_script check-prompt "$f"
  assert_status "issue-reference negatives: exit status" 0
  assert_stdout_equals "issue-reference negatives: stdout" "0 hits"
  assert_stderr_empty "issue-reference negatives: stderr"

  # Numbered label: Task or Phase then digits, or Stage then digits other than Stage 1 or 2; plurals and lower case do not hit.
  f="$dir/label-pos.md"
  printf '%s\n' "Task 4 begins" "Phase 2 done" "Stage 10 ok" >"$f"
  run_script check-prompt "$f"
  assert_status "numbered-label positives: exit status" 1
  assert_stdout_equals "numbered-label positives: stdout" \
    "$(printf '%s\n' "$f:1: numbered-label" "$f:2: numbered-label" \
      "$f:3: numbered-label" "3 hits")"
  assert_stderr_empty "numbered-label positives: stderr"

  f="$dir/label-neg.md"
  printf '%s\n' "Tasks list" "task 4 lower" >"$f"
  run_script check-prompt "$f"
  assert_status "numbered-label negatives: exit status" 0
  assert_stdout_equals "numbered-label negatives: stdout" "0 hits"
  assert_stderr_empty "numbered-label negatives: stderr"

  # Stage 1 and Stage 2 are allowed, with any text after them or a double space before the digit.
  f="$dir/label-stage-allowed.md"
  printf '%s\n' "Stage 1 spec compliance review" "Stage 2 code quality review" \
    "Stage 1." "Stage 2, then" "Stage 1.5 split" "Stage  1 two spaces" >"$f"
  run_script check-prompt "$f"
  assert_status "numbered-label Stage 1 and 2 allowed: exit status" 0
  assert_stdout_equals "numbered-label Stage 1 and 2 allowed: stdout" "0 hits"
  assert_stderr_empty "numbered-label Stage 1 and 2 allowed: stderr"

  # Every other numbered label still hits, one line per input line.
  f="$dir/label-other-pos.md"
  printf '%s\n' "Stage 0" "Stage 3" "Stage 10" "Stage 11" "Stage 12" "Stage 21" \
    "Stage 01" "Stage 1 and Stage 3" "Task 1" "Phase 2" >"$f"
  run_script check-prompt "$f"
  assert_status "numbered-label other labels: exit status" 1
  assert_stdout_equals "numbered-label other labels: stdout" \
    "$(printf '%s\n' "$f:1: numbered-label" "$f:2: numbered-label" \
      "$f:3: numbered-label" "$f:4: numbered-label" "$f:5: numbered-label" \
      "$f:6: numbered-label" "$f:7: numbered-label" "$f:8: numbered-label" \
      "$f:9: numbered-label" "$f:10: numbered-label" "10 hits")"
  assert_stderr_empty "numbered-label other labels: stderr"

  # Cross-tree path: the ../../skills/ form and the skills/<name>/references/ form.
  f="$dir/path-pos.md"
  printf '%s\n' "see ../../skills/testing/SKILL.md" \
    "see skills/testing/references/guide.md" >"$f"
  run_script check-prompt "$f"
  assert_status "cross-tree-path positives: exit status" 1
  assert_stdout_equals "cross-tree-path positives: stdout" \
    "$(printf '%s\n' "$f:1: cross-tree-path" "$f:2: cross-tree-path" "2 hits")"
  assert_stderr_empty "cross-tree-path positives: stderr"

  f="$dir/path-neg.md"
  printf '%s\n' "see skills/name/other/file.md" >"$f"
  run_script check-prompt "$f"
  assert_status "cross-tree-path negatives: exit status" 0
  assert_stdout_equals "cross-tree-path negatives: stdout" "0 hits"
  assert_stderr_empty "cross-tree-path negatives: stderr"

  # Non-ASCII: em-dash on line 1, curly quotes on line 2, under C and a UTF-8 locale.
  f="$dir/nonascii.md"
  printf 'Dash \xe2\x80\x94 here\nQuote \xe2\x80\x9chi\xe2\x80\x9d\n' >"$f"
  expected="$(printf '%s\n' "$f:1: non-ascii" "$f:2: non-ascii" "2 hits")"
  LC_ALL=C run_script check-prompt "$f"
  assert_status "non-ascii under LC_ALL=C: exit status" 1
  assert_stdout_equals "non-ascii under LC_ALL=C: stdout" "$expected"
  assert_stderr_empty "non-ascii under LC_ALL=C: stderr"

  utf8_locale="$(locale -a 2>/dev/null | grep -iE 'utf-?8$' | head -n 1)"
  if [ -z "$utf8_locale" ]; then
    printf 'SKIP: check-prompt non-ascii under a UTF-8 locale: no UTF-8 locale installed\n'
  else
    LC_ALL="$utf8_locale" run_script check-prompt "$f"
    assert_status "non-ascii under $utf8_locale: exit status" 1
    assert_stdout_equals "non-ascii under $utf8_locale: stdout" "$expected"
    assert_stderr_empty "non-ascii under $utf8_locale: stderr"
  fi

  # Line numbers and counts.
  f="$dir/lines-a.md"
  printf '%s\n' "ok" "TODO" "ok" "ok" "colour #9" >"$f"
  run_script check-prompt "$f"
  assert_status "line numbers: exit status" 1
  assert_stdout_equals "line numbers: stdout" \
    "$(printf '%s\n' "$f:2: word-token" "$f:5: hash-digits" "2 hits")"
  assert_stderr_empty "line numbers: stderr"

  g="$dir/lines-b.md"
  h="$dir/lines-c.md"
  printf '%s\n' "XXX" >"$g"
  printf '%s\n' "TBD" >"$h"
  run_script check-prompt "$g" "$h"
  assert_status "several files: exit status" 1
  assert_stdout_equals "several files: stdout" \
    "$(printf '%s\n' "$g:1: word-token" "$h:1: word-token" "2 hits")"
  assert_stderr_empty "several files: stderr"

  f="$dir/lines-d.md"
  printf '%s\n' "TODO and #5" >"$f"
  run_script check-prompt "$f"
  assert_status "two hits on one line: exit status" 1
  n="$(printf '%s\n' "$RUN_STDOUT" | grep -c "^$f:1: ")"
  assert_equals "two hits on one line: hit lines" "$n" 2
  for expected in "$f:1: word-token" "$f:1: hash-digits"; do
    ok=1
    if printf '%s\n' "$RUN_STDOUT" | grep -qxF -- "$expected"; then ok=0; fi
    check "two hits on one line: hit [$expected]" "$ok" "stdout was [$RUN_STDOUT]"
  done
  lines="$(printf '%s\n' "$RUN_STDOUT" | tail -n 1)"
  assert_equals "two hits on one line: total line" "$lines" "2 hits"

  # --allow-discovery-markers: marker-only lines pass with the flag.
  f="$dir/marker-optional.md"
  printf '%s\n' "[UNCLEAR: optional?]" >"$f"
  run_script check-prompt --allow-discovery-markers "$f"
  assert_status "markers optional with flag: exit status" 0
  assert_stdout_equals "markers optional with flag: stdout" "0 hits"
  assert_stderr_empty "markers optional with flag: stderr"
  run_script check-prompt "$f"
  assert_status "markers optional without flag: exit status" 1
  assert_stdout_equals "markers optional without flag: stdout" \
    "$(printf '%s\n' "$f:1: unclear-marker" "1 hits")"

  g="$dir/marker-unplanned.md"
  printf '%s\n' "[UNPLANNED: entry-path]" >"$g"
  run_script check-prompt --allow-discovery-markers "$g"
  assert_status "markers unplanned with flag: exit status" 0
  assert_stdout_equals "markers unplanned with flag: stdout" "0 hits"
  run_script check-prompt "$g"
  assert_status "markers unplanned without flag: exit status" 0
  assert_stdout_equals "markers unplanned without flag: stdout" "0 hits"

  h="$dir/marker-word.md"
  printf '%s\n' "[UNCLEAR: optional?] and TODO" >"$h"
  run_script check-prompt --allow-discovery-markers "$h"
  assert_status "marker plus forbidden word with flag: exit status" 1
  assert_stdout_equals "marker plus forbidden word with flag: stdout" \
    "$(printf '%s\n' "$h:1: word-token" "1 hits")"

  i="$dir/marker-other.md"
  printf '%s\n' "[UNCLEAR: other]" >"$i"
  run_script check-prompt --allow-discovery-markers "$i"
  assert_status "UNCLEAR other with flag: exit status" 1
  assert_stdout_equals "UNCLEAR other with flag: stdout" \
    "$(printf '%s\n' "$i:1: unclear-marker" "1 hits")"

  # Discovery reference path: allowed under the flag bare or after a prefix
  # of whole segments; every other cross-tree path stays flagged.
  local disc_path="skills/three-amigos/references/FORMULATION.md"
  local ft ft_b

  ft="$dir/ft-allowed.md"
  printf '%s\n' \
    "Read $disc_path" \
    "Read \`$disc_path\`, then more" \
    "see $disc_path." \
    "$disc_path and $disc_path" \
    "($disc_path)" \
    "$disc_path,$disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "discovery path with flag: exit status" 0
  assert_stdout_equals "discovery path with flag: stdout" "0 hits"
  assert_stderr_empty "discovery path with flag: stderr"
  run_script check-prompt "$ft"
  assert_status "discovery path without flag: exit status" 1
  assert_stdout_equals "discovery path without flag: stdout" \
    "$(printf '%s\n' \
      "$ft:1: cross-tree-path" \
      "$ft:2: cross-tree-path" \
      "$ft:3: cross-tree-path" \
      "$ft:4: cross-tree-path" \
      "$ft:5: cross-tree-path" \
      "$ft:6: cross-tree-path" \
      "6 hits")"

  ft="$dir/ft-flag-position.md"
  ft_b="$dir/ft-flag-position-b.md"
  printf '%s\n' "Read $disc_path" >"$ft"
  printf '%s\n' "Read $disc_path" >"$ft_b"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "discovery path flag before file: exit status" 0
  assert_stdout_equals "discovery path flag before file: stdout" "0 hits"
  run_script check-prompt "$ft" --allow-discovery-markers
  assert_status "discovery path flag after file: exit status" 0
  assert_stdout_equals "discovery path flag after file: stdout" "0 hits"
  run_script check-prompt "$ft" --allow-discovery-markers "$ft_b"
  assert_status "discovery path flag between files: exit status" 0
  assert_stdout_equals "discovery path flag between files: stdout" "0 hits"

  ft="$dir/ft-still-flagged.md"
  printf '%s\n' \
    "skills/architecture-review/references/foo.md" \
    "../../skills/other/SKILL.md" \
    "$disc_path skills/foo/references/bar.md" \
    "../../$disc_path" \
    "${disc_path}x" \
    "$disc_path.bak" \
    "$disc_path/x" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "other cross-tree paths with flag: exit status" 1
  assert_stdout_equals "other cross-tree paths with flag: stdout" \
    "$(printf '%s\n' \
      "$ft:1: cross-tree-path" \
      "$ft:2: cross-tree-path" \
      "$ft:3: cross-tree-path" \
      "$ft:4: cross-tree-path" \
      "$ft:5: cross-tree-path" \
      "$ft:6: cross-tree-path" \
      "$ft:7: cross-tree-path" \
      "7 hits")"

  # A path prefix of whole segments (names, dot-names such as .claude, or ./)
  # before the exact path is allowed under the flag.
  # The worktree-rooted form is the one Discovery briefs write.
  local rooted="/home/example/projects/story-to-ship/.worktrees/amigo-x/$disc_path"

  ft="$dir/ft-allowed-prefix.md"
  printf '%s\n' \
    "$rooted" \
    "- $rooted" \
    "Read $rooted." \
    "\`$rooted\`," \
    ".claude/$disc_path" \
    "x/$disc_path" \
    "./$disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "prefixed discovery path with flag: exit status" 0
  assert_stdout_equals "prefixed discovery path with flag: stdout" "0 hits"
  assert_stderr_empty "prefixed discovery path with flag: stderr"
  run_script check-prompt "$ft"
  assert_status "prefixed discovery path without flag: exit status" 1
  assert_stdout_equals "prefixed discovery path without flag: stdout" \
    "$(printf '%s\n' \
      "$ft:1: cross-tree-path" \
      "$ft:2: cross-tree-path" \
      "$ft:3: cross-tree-path" \
      "$ft:4: cross-tree-path" \
      "$ft:5: cross-tree-path" \
      "$ft:6: cross-tree-path" \
      "$ft:7: cross-tree-path" \
      "7 hits")"

  # A path that continues straight from a parent-directory step stays flagged.
  ft="$dir/ft-flagged-parent.md"
  printf '%s\n' \
    "../../$disc_path" \
    "/r/x/../../$disc_path" \
    "x/../$disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "parent segment prefix with flag: exit status" 1
  assert_stdout_equals "parent segment prefix with flag: stdout" \
    "$(printf '%s\n' \
      "$ft:1: cross-tree-path" \
      "$ft:2: cross-tree-path" \
      "$ft:3: cross-tree-path" \
      "3 hits")"
  run_script check-prompt "$ft"
  assert_status "parent segment prefix without flag: exit status" 1
  assert_stdout_equals "parent segment prefix without flag: stdout" \
    "$(printf '%s\n' \
      "$ft:1: cross-tree-path" \
      "$ft:2: cross-tree-path" \
      "$ft:3: cross-tree-path" \
      "3 hits")"

  # A rooted path does not hide another cross-tree path on the same line,
  # nor a prefix that itself names a cross-tree path.
  ft="$dir/ft-flagged-rooted.md"
  printf '%s\n' \
    "$rooted skills/foo/references/bar.md" \
    "/r/skills/foo/references/$disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "rooted path with other cross-tree path: exit status" 1
  assert_stdout_equals "rooted path with other cross-tree path: stdout" \
    "$(printf '%s\n' \
      "$ft:1: cross-tree-path" \
      "$ft:2: cross-tree-path" \
      "2 hits")"

  # A non-ASCII directory name in the rooted path: only the non-ascii class hits.
  ft="$dir/ft-rooted-non-ascii.md"
  printf '/home/example/projects/story-to-ship/.worktrees/\303\251-x/%s\n' "$disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "rooted non-ASCII path with flag: exit status" 1
  assert_stdout_equals "rooted non-ASCII path with flag: stdout" \
    "$(printf '%s\n' "$ft:1: non-ascii" "1 hits")"

  ft="$dir/ft-allowed-punctuation.md"
  printf '%s\n' \
    "\"$disc_path.\"" \
    "($disc_path.)" \
    "**$disc_path.**" \
    "[$disc_path]" \
    "<$disc_path>" \
    "| $disc_path |" \
    "a: $disc_path;" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "discovery path punctuation with flag: exit status" 0
  assert_stdout_equals "discovery path punctuation with flag: stdout" "0 hits"

  ft="$dir/ft-flagged-neighbours.md"
  printf '%s\n' \
    "x $disc_path~" \
    "x\\$disc_path" \
    "+$disc_path" \
    "$disc_path+x" \
    "@$disc_path" \
    "$disc_path%20" \
    "]$disc_path" \
    "x]$disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "discovery path flagged neighbours with flag: exit status" 1
  assert_stdout_equals "discovery path flagged neighbours with flag: stdout" \
    "$(printf '%s\n' \
      "$ft:1: cross-tree-path" \
      "$ft:2: cross-tree-path" \
      "$ft:3: cross-tree-path" \
      "$ft:4: cross-tree-path" \
      "$ft:5: cross-tree-path" \
      "$ft:6: cross-tree-path" \
      "$ft:7: cross-tree-path" \
      "$ft:8: cross-tree-path" \
      "8 hits")"

  ft="$dir/ft-marker-and-labels.md"
  printf '%s\n' \
    "[UNCLEAR: optional?] $disc_path" \
    "$disc_path and #7" \
    "Task $disc_path 3" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "discovery path with markers and labels: exit status" 1
  assert_stdout_equals "discovery path with markers and labels: stdout" \
    "$(printf '%s\n' "$ft:2: hash-digits" "1 hits")"

  ft="$dir/ft-stage.md"
  printf '%s\n' \
    "Stage 1 spec review" \
    "Stage  1 two spaces" \
    "Stage 2 code review" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "stage labels with flag: exit status" 0
  assert_stdout_equals "stage labels with flag: stdout" "0 hits"

  ft="$dir/ft-lines.md"
  printf '%s\n' \
    "Read $disc_path" \
    "plain" \
    "TBD-style word: use the literal word TODO here" \
    "Read $disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "discovery path line numbers with flag: exit status" 1
  assert_stdout_equals "discovery path line numbers with flag: stdout" \
    "$(printf '%s\n' "$ft:3: word-token" "1 hits")"

  ft="$dir/ft-crlf.md"
  printf 'Read %s\r\n' "$disc_path" >"$ft"
  run_script check-prompt --allow-discovery-markers "$ft"
  assert_status "discovery path CRLF with flag: exit status" 0
  assert_stdout_equals "discovery path CRLF with flag: stdout" "0 hits"

  # Flag placement: before the files and after them give the same result.
  run_script check-prompt --allow-discovery-markers "$f" "$h"
  first_out="$RUN_STDOUT"
  assert_status "flag before files: exit status" 1
  run_script check-prompt "$f" "$h" --allow-discovery-markers
  assert_status "flag after files: exit status" 1
  assert_equals "flag placement: same stdout" "$RUN_STDOUT" "$first_out"
  assert_stdout_equals "flag after files: stdout" \
    "$(printf '%s\n' "$h:1: word-token" "1 hits")"

  # Format edge cases: CRLF, empty file, and a last line with no newline.
  f="$dir/crlf.md"
  printf 'plain line\r\nsecond line\r\n' >"$f"
  run_script check-prompt "$f"
  assert_status "CRLF file: exit status" 0
  assert_stdout_equals "CRLF file: stdout" "0 hits"
  assert_stderr_empty "CRLF file: stderr"

  f="$dir/empty.md"
  : >"$f"
  run_script check-prompt "$f"
  assert_status "empty file: exit status" 0
  assert_stdout_equals "empty file: stdout" "0 hits"
  assert_stderr_empty "empty file: stderr"

  f="$dir/no-newline.md"
  printf 'first line\nlast TODO' >"$f"
  run_script check-prompt "$f"
  assert_status "no trailing newline: exit status" 1
  assert_stdout_equals "no trailing newline: stdout" \
    "$(printf '%s\n' "$f:2: word-token" "1 hits")"
  assert_stderr_empty "no trailing newline: stderr"

  # Unreadable prompt file: exit 1 before any scan, so no hits line and no
  # grep error reaches the output; one stderr line names the file.
  f="$dir/unreadable.md"
  printf '%s\n' "TODO" >"$f"
  reason="$(unreadable_skip_reason)"
  if [ -n "$reason" ]; then
    printf 'SKIP: check-prompt unreadable file: %s\n' "$reason"
  else
    chmod 000 "$f"
    run_script check-prompt "$f"
    chmod 644 "$f"
    assert_status "unreadable prompt file: exit status" 1
    assert_stdout_empty "unreadable prompt file: stdout"
    assert_one_error_line check-prompt "unreadable prompt file"
    assert_stderr_contains "unreadable prompt file: stderr reason" "cannot read"
    assert_stderr_contains "unreadable prompt file: stderr names file" "$(quoted "$f")"
  fi

  # Existence before readability: an unreadable file listed before a missing
  # one exits 2 with the missing-file line, not 1 with the cannot-read line.
  f="$dir/order-unreadable.md"
  printf '%s\n' "clean" >"$f"
  reason="$(unreadable_skip_reason)"
  if [ -n "$reason" ]; then
    printf 'SKIP: check-prompt missing file after unreadable: %s\n' "$reason"
  else
    chmod 000 "$f"
    run_script check-prompt "$f" "$dir/order-missing.md"
    chmod 644 "$f"
    assert_status "missing file after unreadable: exit status" 2
    assert_stdout_empty "missing file after unreadable: stdout"
    assert_one_error_line check-prompt "missing file after unreadable"
    assert_stderr_contains "missing file after unreadable: stderr reason" "no such file"
    assert_stderr_contains "missing file after unreadable: stderr names file" "$(quoted "$dir/order-missing.md")"
  fi

  # Argument errors: stdout empty, one stderr line with the prefix, exit 2.
  f="$dir/clean.md"
  run_script check-prompt
  assert_status "arg no file: exit status" 2
  assert_stdout_empty "arg no file: stdout"
  assert_one_error_line check-prompt "arg no file"
  assert_stderr_contains "arg no file: stderr reason" "missing file"

  run_script check-prompt "$f" --bogus
  assert_status "arg unknown flag: exit status" 2
  assert_stdout_empty "arg unknown flag: stdout"
  assert_one_error_line check-prompt "arg unknown flag"
  assert_stderr_contains "arg unknown flag: stderr reason" "unknown option"

  run_script check-prompt "$dir/nope.md"
  assert_status "arg nonexistent path: exit status" 2
  assert_stdout_empty "arg nonexistent path: stdout"
  assert_one_error_line check-prompt "arg nonexistent path"
  assert_stderr_contains "arg nonexistent path: stderr reason" "no such file"
  assert_stderr_contains "arg nonexistent path: stderr names path" "$(quoted "$dir/nope.md")"

  run_script check-prompt "$dir"
  assert_status "arg directory: exit status" 2
  assert_stdout_empty "arg directory: stdout"
  assert_one_error_line check-prompt "arg directory"
  assert_stderr_contains "arg directory: stderr reason" "not a file"

  # One bad path fails the whole call, so the good TODO file is not scanned.
  g="$dir/bad-first.md"
  printf '%s\n' "TODO" >"$g"
  run_script check-prompt "$g" "$dir/nope2.md"
  assert_status "arg good plus missing: exit status" 2
  assert_stdout_empty "arg good plus missing: stdout"
  lines="$(wc -l <"$SCRATCH/stderr.txt" | tr -d ' ')"
  assert_equals "arg good plus missing: stderr line count" "$lines" 1
  assert_stderr_contains "arg good plus missing: stderr reason" "no such file"
}

# test_check_prompt_blank: a tab between the word Issue and its number is a
# blank like a space, so it hits issue-reference; the two-space and negative
# fixtures pin the existing behavior.
test_check_prompt_blank() {
  local dir="$SCRATCH/prompt-blank"
  local f expected ok issue_hits total_line

  mkdir -p "$dir"

  # Positives: tab, tab before hash digits, space-tab-space, plural with tab.
  f="$dir/blank-pos.md"
  printf 'Issue\t123\nIssue\t#123\nissue \t 123\nISSUES\t5\n' >"$f"
  run_script check-prompt "$f"
  assert_status "blank positives: exit status" 1
  # Line 2 also carries hash-digits, so hit order within the line is not fixed.
  for expected in "$f:1: issue-reference" "$f:2: issue-reference" \
    "$f:2: hash-digits" "$f:3: issue-reference" "$f:4: issue-reference"; do
    ok=1
    if printf '%s\n' "$RUN_STDOUT" | grep -qxF -- "$expected"; then ok=0; fi
    check "blank positives: hit [$expected]" "$ok" "stdout was [$RUN_STDOUT]"
  done
  issue_hits="$(printf '%s\n' "$RUN_STDOUT" | grep -c ' issue-reference$')"
  assert_equals "blank positives: issue-reference hit count" "$issue_hits" 4
  total_line="$(printf '%s\n' "$RUN_STDOUT" | tail -n 1)"
  assert_equals "blank positives: total line" "$total_line" "5 hits"
  assert_stderr_empty "blank positives: stderr"

  # Pin: two spaces and a single space still hit as before.
  f="$dir/blank-same.md"
  printf 'Issue  123\nissue 123\n' >"$f"
  run_script check-prompt "$f"
  assert_status "blank same-run pins: exit status" 1
  assert_stdout_equals "blank same-run pins: stdout" \
    "$(printf '%s\n' "$f:1: issue-reference" "$f:2: issue-reference" "2 hits")"
  assert_stderr_empty "blank same-run pins: stderr"

  # Pin: a tab followed by a word, and a plural word after a tab, do not hit.
  f="$dir/blank-neg.md"
  printf 'Issue\tnumber later\nWe track issues\tin the tracker.\n' >"$f"
  run_script check-prompt "$f"
  assert_status "blank negatives: exit status" 0
  assert_stdout_equals "blank negatives: stdout" "0 hits"
  assert_stderr_empty "blank negatives: stderr"

  # Pin: the numbered-label class keeps a plain space, so a tab after
  # Task, Phase or Stage does not hit.
  f="$dir/blank-label.md"
  printf 'Task\t5\nStage\t1\nPhase\t2\n' >"$f"
  run_script check-prompt "$f"
  assert_status "blank label pins: exit status" 0
  assert_stdout_equals "blank label pins: stdout" "0 hits"
  assert_stderr_empty "blank label pins: stderr"
}

# test_check_readset: the check-readset subcommand against the readset contract.
# Fixtures are written into SCRATCH/readset; the real repository is untouched.
test_check_readset() {
  local dir="$SCRATCH/readset"
  local paths b1 b2 m1 m2 e e2 c good miss first_out reason

  mkdir -p "$dir"

  # readset success: two paths, two briefs that each hold both.
  paths="$dir/readset-ok.paths"
  printf '%s\n' "skills/a.md" "skills/b.md" >"$paths"
  b1="$dir/readset-ok-1.md"
  b2="$dir/readset-ok-2.md"
  printf '%s\n' "uses skills/a.md" "and skills/b.md" >"$b1"
  printf '%s\n' "skills/b.md then skills/a.md" >"$b2"
  run_script check-readset --paths-file "$paths" --brief "$b1" --brief "$b2"
  assert_status "readset success: exit status" 0
  assert_stdout_equals "readset success: stdout" "0 missing"
  assert_stderr_empty "readset success: stderr"

  # readset failure: one brief lacks one path.
  paths="$dir/readset-fail.paths"
  printf '%s\n' "skills/a.md" "skills/b.md" >"$paths"
  b1="$dir/readset-fail-1.md"
  printf '%s\n' "skills/a.md" >"$b1"
  run_script check-readset --paths-file "$paths" --brief "$b1"
  assert_status "readset one path missing: exit status" 1
  assert_stdout_equals "readset one path missing: stdout" \
    "$(printf '%s\n' "$b1: skills/b.md" "1 missing")"
  assert_stderr_empty "readset one path missing: stderr"

  # readset failure: two briefs each missing a different path, one missing two.
  # Briefs are given m2 then m1, so brief order must follow the command line.
  paths="$dir/readset-multi.paths"
  printf '%s\n' "skills/a.md" "skills/b.md" "skills/c.md" >"$paths"
  m1="$dir/readset-multi-1.md"
  m2="$dir/readset-multi-2.md"
  printf '%s\n' "skills/b.md" "skills/c.md" >"$m1"
  printf '%s\n' "skills/a.md" >"$m2"
  run_script check-readset --paths-file "$paths" --brief "$m2" --brief "$m1"
  assert_status "readset two briefs missing: exit status" 1
  assert_stdout_equals "readset two briefs missing: stdout" \
    "$(printf '%s\n' "$m2: skills/b.md" "$m2: skills/c.md" "$m1: skills/a.md" "3 missing")"
  assert_stderr_empty "readset two briefs missing: stderr"

  # Parsing: blank lines, whitespace-only lines, whole-line and indented
  # comments, leading and trailing whitespace, and a duplicate path are all
  # handled; the brief holds both real paths, so the result is 0 missing.
  paths="$dir/parse-mixed.paths"
  printf '%s\n' "" "   " "# whole-line comment" "   # indented comment" \
    "skills/a.md" "  skills/b.md  " "skills/a.md" >"$paths"
  b1="$dir/parse-mixed-1.md"
  printf '%s\n' "skills/a.md skills/b.md" >"$b1"
  run_script check-readset --paths-file "$paths" --brief "$b1"
  assert_status "parse mixed lines: exit status" 0
  assert_stdout_equals "parse mixed lines: stdout" "0 missing"
  assert_stderr_empty "parse mixed lines: stderr"

  # Parsing: "skills/a.md # note" is the literal path, so it is missing from
  # a brief holding only skills/a.md and present in a brief holding the line.
  paths="$dir/parse-note.paths"
  printf '%s\n' "skills/a.md # note" >"$paths"
  b1="$dir/parse-note-1.md"
  b2="$dir/parse-note-2.md"
  printf '%s\n' "skills/a.md" >"$b1"
  printf '%s\n' "skills/a.md # note" >"$b2"
  run_script check-readset --paths-file "$paths" --brief "$b1" --brief "$b2"
  assert_status "parse inline note: exit status" 1
  assert_stdout_equals "parse inline note: stdout" \
    "$(printf '%s\n' "$b1: skills/a.md # note" "1 missing")"
  assert_stderr_empty "parse inline note: stderr"

  # Parsing: CRLF line endings in the paths file are removed, both for the
  # match and in the printed path.
  paths="$dir/parse-crlf.paths"
  printf 'skills/a.md\r\nskills/b.md\r\n' >"$paths"
  b1="$dir/parse-crlf-1.md"
  b2="$dir/parse-crlf-2.md"
  printf '%s\n' "skills/a.md" "skills/b.md" >"$b1"
  printf '%s\n' "skills/a.md" >"$b2"
  run_script check-readset --paths-file "$paths" --brief "$b1"
  assert_status "parse CRLF present: exit status" 0
  assert_stdout_equals "parse CRLF present: stdout" "0 missing"
  assert_stderr_empty "parse CRLF present: stderr"
  run_script check-readset --paths-file "$paths" --brief "$b2"
  assert_status "parse CRLF missing: exit status" 1
  assert_stdout_equals "parse CRLF missing: stdout" \
    "$(printf '%s\n' "$b2: skills/b.md" "1 missing")"
  assert_stderr_empty "parse CRLF missing: stderr"

  # Parsing: a path listed twice counts once.
  paths="$dir/parse-dup.paths"
  printf '%s\n' "skills/a.md" "skills/a.md" "skills/b.md" >"$paths"
  b1="$dir/parse-dup-1.md"
  printf '%s\n' "skills/b.md" >"$b1"
  run_script check-readset --paths-file "$paths" --brief "$b1"
  assert_status "parse duplicate path: exit status" 1
  assert_stdout_equals "parse duplicate path: stdout" \
    "$(printf '%s\n' "$b1: skills/a.md" "1 missing")"
  assert_stderr_empty "parse duplicate path: stderr"

  # Parsing: the same brief given twice counts once.
  run_script check-readset --paths-file "$paths" --brief "$b1" --brief "$b1"
  assert_status "parse duplicate brief: exit status" 1
  assert_stdout_equals "parse duplicate brief: stdout" \
    "$(printf '%s\n' "$b1: skills/a.md" "1 missing")"
  assert_stderr_empty "parse duplicate brief: stderr"

  # Matching: a path inside a longer path in the brief counts as present.
  paths="$dir/match-sub.paths"
  printf '%s\n' "skills/a.md" >"$paths"
  b1="$dir/match-sub-1.md"
  printf '%s\n' "xskills/a.mdx" >"$b1"
  run_script check-readset --paths-file "$paths" --brief "$b1"
  assert_status "match substring: exit status" 0
  assert_stdout_equals "match substring: stdout" "0 missing"
  assert_stderr_empty "match substring: stderr"

  # Matching: "." is literal, so "axb" does not satisfy "a.b".
  paths="$dir/match-dot.paths"
  printf '%s\n' "a.b" >"$paths"
  b1="$dir/match-dot-1.md"
  printf '%s\n' "axb" >"$b1"
  run_script check-readset --paths-file "$paths" --brief "$b1"
  assert_status "match dot literal: exit status" 1
  assert_stdout_equals "match dot literal: stdout" \
    "$(printf '%s\n' "$b1: a.b" "1 missing")"
  assert_stderr_empty "match dot literal: stderr"

  # Matching: "[" is literal, so "a[1]" is satisfied by "a[1]" but not "a1".
  paths="$dir/match-bracket.paths"
  printf '%s\n' "a[1]" >"$paths"
  b1="$dir/match-bracket-1.md"
  b2="$dir/match-bracket-2.md"
  printf '%s\n' "a[1]" >"$b1"
  printf '%s\n' "a1" >"$b2"
  run_script check-readset --paths-file "$paths" --brief "$b1" --brief "$b2"
  assert_status "match bracket literal: exit status" 1
  assert_stdout_equals "match bracket literal: stdout" \
    "$(printf '%s\n' "$b2: a[1]" "1 missing")"
  assert_stderr_empty "match bracket literal: stderr"

  # Matching: a 0-byte brief misses every path.
  paths="$dir/match-empty.paths"
  printf '%s\n' "skills/a.md" "skills/b.md" >"$paths"
  e="$dir/match-empty.md"
  : >"$e"
  run_script check-readset --paths-file "$paths" --brief "$e"
  assert_status "match empty brief: exit status" 1
  assert_stdout_equals "match empty brief: stdout" \
    "$(printf '%s\n' "$e: skills/a.md" "$e: skills/b.md" "2 missing")"
  assert_stderr_empty "match empty brief: stderr"

  # Flag order: the same flags in another order give the same result.
  paths="$dir/readset-multi.paths"
  run_script check-readset --paths-file "$paths" --brief "$m2" --brief "$m1"
  assert_status "flag order paths first: exit status" 1
  first_out="$RUN_STDOUT"
  run_script check-readset --brief "$m2" --brief "$m1" --paths-file "$paths"
  assert_status "flag order paths last: exit status" 1
  assert_equals "flag order: same stdout" "$RUN_STDOUT" "$first_out"
  assert_stderr_empty "flag order: stderr"

  # Unreadable brief: exit 1 from the validation phase, so stdout stays empty
  # and one stderr line says the file cannot be read.
  paths="$dir/readset-unreadable.paths"
  printf '%s\n' "skills/a.md" >"$paths"
  b1="$dir/readset-unreadable-brief.md"
  printf '%s\n' "skills/a.md" >"$b1"
  reason="$(unreadable_skip_reason)"
  if [ -n "$reason" ]; then
    printf 'SKIP: check-readset unreadable brief: %s\n' "$reason"
  else
    chmod 000 "$b1"
    run_script check-readset --paths-file "$paths" --brief "$b1"
    chmod 644 "$b1"
    assert_status "unreadable brief: exit status" 1
    assert_stdout_empty "unreadable brief: stdout"
    assert_one_error_line check-readset "unreadable brief"
    assert_stderr_contains "unreadable brief: stderr reason" "cannot read"
  fi

  # Unreadable paths file: exit 2 as an argument error, one stderr line that
  # says the file cannot be read.
  b1="$dir/readset-unreadable-paths-brief.md"
  printf '%s\n' "skills/a.md" >"$b1"
  paths="$dir/readset-unreadable-paths.paths"
  printf '%s\n' "skills/a.md" >"$paths"
  if [ -n "$reason" ]; then
    printf 'SKIP: check-readset unreadable paths file: %s\n' "$reason"
  else
    chmod 000 "$paths"
    run_script check-readset --paths-file "$paths" --brief "$b1"
    chmod 644 "$paths"
    assert_status "unreadable paths file: exit status" 2
    assert_stdout_empty "unreadable paths file: stdout"
    assert_one_error_line check-readset "unreadable paths file"
    assert_stderr_contains "unreadable paths file: stderr reason" "cannot read"
  fi

  # Two briefs, the first readable and missing a path, the second unreadable.
  # Every brief is read-checked before any scan, so stdout stays empty; a scan
  # of the first brief would print its missing line before the second failed.
  paths="$dir/readset-two-briefs.paths"
  printf '%s\n' "skills/a.md" >"$paths"
  b1="$dir/readset-two-briefs-1.md"
  printf '%s\n' "nothing relevant" >"$b1"
  b2="$dir/readset-two-briefs-2.md"
  printf '%s\n' "skills/a.md" >"$b2"
  reason="$(unreadable_skip_reason)"
  if [ -n "$reason" ]; then
    printf 'SKIP: check-readset readable brief before unreadable brief: %s\n' "$reason"
  else
    chmod 000 "$b2"
    run_script check-readset --paths-file "$paths" --brief "$b1" --brief "$b2"
    chmod 644 "$b2"
    assert_status "readable brief before unreadable brief: exit status" 1
    assert_stdout_empty "readable brief before unreadable brief: stdout"
    assert_one_error_line check-readset "readable brief before unreadable brief"
    assert_stderr_contains "readable brief before unreadable brief: stderr reason" "cannot read"
  fi

  # Existence before readability for briefs: an unreadable brief listed before
  # a missing brief exits 2 with the missing-file line, not 1.
  paths="$dir/readset-order.paths"
  printf '%s\n' "skills/a.md" >"$paths"
  b1="$dir/readset-order-unreadable.md"
  printf '%s\n' "skills/a.md" >"$b1"
  reason="$(unreadable_skip_reason)"
  if [ -n "$reason" ]; then
    printf 'SKIP: check-readset missing brief after unreadable: %s\n' "$reason"
  else
    chmod 000 "$b1"
    run_script check-readset --paths-file "$paths" --brief "$b1" --brief "$dir/readset-order-missing.md"
    chmod 644 "$b1"
    assert_status "missing brief after unreadable: exit status" 2
    assert_stdout_empty "missing brief after unreadable: stdout"
    assert_one_error_line check-readset "missing brief after unreadable"
    assert_stderr_contains "missing brief after unreadable: stderr reason" "no such file"
    assert_stderr_contains "missing brief after unreadable: stderr names file" "$(quoted "$dir/readset-order-missing.md")"
  fi

  # Existence before readability for the paths file too: an unreadable paths
  # file with a missing brief exits 2 with the missing-file line that names
  # the brief, not the paths file's own unreadable line.
  paths="$dir/readset-paths-order.paths"
  printf '%s\n' "skills/a.md" >"$paths"
  b1="$dir/readset-paths-order-missing.md"
  reason="$(unreadable_skip_reason)"
  if [ -n "$reason" ]; then
    printf 'SKIP: check-readset unreadable paths file with missing brief: %s\n' "$reason"
  else
    chmod 000 "$paths"
    run_script check-readset --paths-file "$paths" --brief "$b1"
    chmod 644 "$paths"
    assert_status "unreadable paths file with missing brief: exit status" 2
    assert_stdout_empty "unreadable paths file with missing brief: stdout"
    assert_one_error_line check-readset "unreadable paths file with missing brief"
    assert_stderr_contains "unreadable paths file with missing brief: stderr reason" "no such file"
    assert_stderr_contains "unreadable paths file with missing brief: stderr names brief" "$(quoted "$b1")"
  fi

  # Argument errors: stdout empty, one stderr line with the prefix, exit 2.
  good="$dir/args-good.md"
  printf '%s\n' "skills/a.md" >"$good"
  paths="$dir/args.paths"
  printf '%s\n' "skills/a.md" >"$paths"

  run_script check-readset --brief "$good"
  assert_status "arg no paths file: exit status" 2
  assert_stdout_empty "arg no paths file: stdout"
  assert_one_error_line check-readset "arg no paths file"
  assert_stderr_contains "arg no paths file: stderr reason" "missing --paths-file"

  run_script check-readset --paths-file "$paths"
  assert_status "arg no brief: exit status" 2
  assert_stdout_empty "arg no brief: stdout"
  assert_one_error_line check-readset "arg no brief"
  assert_stderr_contains "arg no brief: stderr reason" "missing --brief"

  run_script check-readset --paths-file "$paths" --brief "$good" --bogus
  assert_status "arg unknown flag: exit status" 2
  assert_stdout_empty "arg unknown flag: stdout"
  assert_one_error_line check-readset "arg unknown flag"
  assert_stderr_contains "arg unknown flag: stderr reason" "unknown option"

  run_script check-readset --brief "$good" --paths-file
  assert_status "arg paths-file without value: exit status" 2
  assert_stdout_empty "arg paths-file without value: stdout"
  assert_one_error_line check-readset "arg paths-file without value"
  assert_stderr_contains "arg paths-file without value: stderr reason" "missing value for"

  run_script check-readset --paths-file "$paths" --brief
  assert_status "arg brief without value: exit status" 2
  assert_stdout_empty "arg brief without value: stdout"
  assert_one_error_line check-readset "arg brief without value"
  assert_stderr_contains "arg brief without value: stderr reason" "missing value for"

  run_script check-readset --paths-file "$paths" --brief "$good" extra
  assert_status "arg positional: exit status" 2
  assert_stdout_empty "arg positional: stdout"
  assert_one_error_line check-readset "arg positional"
  assert_stderr_contains "arg positional: stderr reason" "unexpected argument"

  run_script check-readset --paths-file "$dir/nope.paths" --brief "$good"
  assert_status "arg nonexistent paths file: exit status" 2
  assert_stdout_empty "arg nonexistent paths file: stdout"
  assert_one_error_line check-readset "arg nonexistent paths file"
  assert_stderr_contains "arg nonexistent paths file: stderr reason" "no such file"
  assert_stderr_contains "arg nonexistent paths file: stderr names path" "$(quoted "$dir/nope.paths")"

  run_script check-readset --paths-file "$paths" --brief "$dir/nope.md"
  assert_status "arg nonexistent brief: exit status" 2
  assert_stdout_empty "arg nonexistent brief: stdout"
  assert_one_error_line check-readset "arg nonexistent brief"
  assert_stderr_contains "arg nonexistent brief: stderr reason" "no such file"

  run_script check-readset --paths-file "$dir" --brief "$good"
  assert_status "arg directory as paths file: exit status" 2
  assert_stdout_empty "arg directory as paths file: stdout"
  assert_one_error_line check-readset "arg directory as paths file"
  assert_stderr_contains "arg directory as paths file: stderr reason" "not a file"

  run_script check-readset --paths-file "$paths" --brief "$dir"
  assert_status "arg directory as brief: exit status" 2
  assert_stdout_empty "arg directory as brief: stdout"
  assert_one_error_line check-readset "arg directory as brief"
  assert_stderr_contains "arg directory as brief: stderr reason" "not a file"

  e2="$dir/args-empty.paths"
  : >"$e2"
  run_script check-readset --paths-file "$e2" --brief "$good"
  assert_status "arg empty paths file: exit status" 2
  assert_stdout_empty "arg empty paths file: stdout"
  assert_one_error_line check-readset "arg empty paths file"
  assert_stderr_contains "arg empty paths file: stderr reason" "empty paths file"

  c="$dir/args-comments.paths"
  printf '%s\n' "# only a comment" "" "   " >"$c"
  run_script check-readset --paths-file "$c" --brief "$good"
  assert_status "arg comments-only paths file: exit status" 2
  assert_stdout_empty "arg comments-only paths file: stdout"
  assert_one_error_line check-readset "arg comments-only paths file"
  assert_stderr_contains "arg comments-only paths file: stderr reason" "empty paths file"

  # One missing brief fails the whole call: the good brief misses skills/a.md,
  # so a scan would print a line; stdout must stay empty.
  miss="$dir/args-miss.md"
  printf '%s\n' "nothing relevant" >"$miss"
  run_script check-readset --paths-file "$paths" --brief "$miss" --brief "$dir/nope2.md"
  assert_status "arg good plus missing brief: exit status" 2
  assert_stdout_empty "arg good plus missing brief: stdout"
  assert_one_error_line check-readset "arg good plus missing brief"
  assert_stderr_contains "arg good plus missing brief: stderr reason" "no such file"
}

# assert_empty_value_refusal LABEL SUB FLAG: the last run refused an empty
# value for FLAG with exit status 2, empty stdout, the first stderr line
# "dispatch-preflight: SUB: empty value for FLAG", and the usage block.
assert_empty_value_refusal() {
  local first
  assert_status "$1: exit status" 2
  assert_stdout_empty "$1: stdout"
  first="$(printf '%s\n' "$RUN_STDERR" | head -n 1)"
  assert_equals "$1: first stderr line" "$first" "dispatch-preflight: $2: empty value for $3"
  assert_stderr_contains "$1: usage line" "usage: dispatch-preflight <subcommand> [options]"
  assert_stderr_contains "$1: subcommands line" "subcommands:"
}

# test_empty_path_args: an empty value for --repo or --checkout on create and
# clean is a usage error that changes no state. An absent --checkout and an
# empty --branch keep their existing behavior.
test_empty_path_args() {
  local root="$SCRATCH/empty-path"
  local elsewhere="$root/elsewhere"
  local repo ok

  mkdir -p "$elsewhere"

  # create --repo "" run from inside the repository: refused, no worktree
  # and no branch created.
  repo="$root/create-empty-repo"
  ignored_repo "$repo" ".worktrees/"
  run_from "$repo" create zz --base HEAD --repo ""
  assert_empty_value_refusal "create --repo empty, run inside repo" create --repo
  ok=1
  if worktree_gone "$repo" zz; then ok=0; fi
  check "create --repo empty: worktree not created" "$ok" "$repo/.worktrees/agent-zz exists"
  ok=1
  if ! branch_exists "$repo" agent/zz; then ok=0; fi
  check "create --repo empty: branch not created" "$ok" "branch agent/zz exists"

  # clean --checkout "" with a valid --repo, both argument orders.
  repo="$root/clean-empty-checkout"
  clean_fixture "$repo" c1
  run_from "$elsewhere" clean c1 --checkout "" --repo "$repo"
  assert_empty_value_refusal "clean --checkout empty, --checkout first" clean --checkout
  check_clean_intact "clean --checkout empty, --checkout first" "$repo" c1 agent/c1

  repo="$root/clean-empty-checkout-last"
  clean_fixture "$repo" c1
  run_from "$elsewhere" clean c1 --repo "$repo" --checkout ""
  assert_empty_value_refusal "clean --checkout empty, --repo first" clean --checkout
  check_clean_intact "clean --checkout empty, --repo first" "$repo" c1 agent/c1

  # clean --repo "" run from inside the repository: refused, worktree kept.
  repo="$root/clean-empty-repo"
  clean_fixture "$repo" c1
  run_from "$repo" clean c1 --repo ""
  assert_empty_value_refusal "clean --repo empty, run inside repo" clean --repo
  check_clean_intact "clean --repo empty, run inside repo" "$repo" c1 agent/c1

  # clean --repo "" with a valid --checkout: the empty --repo is refused.
  repo="$root/clean-empty-repo-valid-checkout"
  clean_fixture "$repo" c1
  run_from "$elsewhere" clean c1 --repo "" --checkout "$repo"
  assert_empty_value_refusal "clean --repo empty, valid --checkout" clean --repo
  check_clean_intact "clean --repo empty, valid --checkout" "$repo" c1 agent/c1

  # Pin: clean without --checkout still removes the worktree and branch.
  repo="$root/pin-clean-no-checkout"
  clean_fixture "$repo" c1
  run_from "$elsewhere" clean c1 --repo "$repo"
  check_clean_removed "pin: clean without --checkout" "$repo" c1 agent/c1

  # Pin: create with no other flags still succeeds.
  repo="$root/pin-create-plain"
  ignored_repo "$repo" ".worktrees/"
  run_from "$elsewhere" create zz2 --base HEAD --repo "$repo"
  check_created "pin: create with no other flags" "$repo" zz2 agent/zz2

  # Pin: an empty --branch is not part of this change; it still exits 1 and
  # leaves the worktree and branch in place.
  repo="$root/pin-clean-empty-branch"
  clean_fixture "$repo" c1
  run_from "$elsewhere" clean c1 --branch "" --repo "$repo"
  assert_status "pin: clean --branch empty: exit status" 1
  check_clean_intact "pin: clean --branch empty" "$repo" c1 agent/c1
}

# The manual non-ASCII search of the fallback reference, read from the
# reference itself, must find a byte that is not valid UTF-8.
test_fallback_non_ascii() {
  local ref="$SCRIPT_DIR/../../../skills/subagent-driven-development/references/PREFLIGHT_FALLBACK.md"
  local cmd bad="$SCRATCH/fallback-bad.txt" plain="$SCRATCH/fallback-plain.txt" loc ok
  cmd="$(grep -F "'[^\x00-\x7F]'" "$ref")"
  ok=1
  if [ -n "$cmd" ]; then ok=0; fi
  check "fallback non-ascii: reference command found" "$ok" "no reference line matches the non-ASCII grep"
  printf 'bad \xff byte\nnul \0 here\n' >"$bad"
  printf 'plain text\n' >"$plain"
  for loc in C.UTF-8 C; do
    RUN_STDOUT="$(f="$bad" LC_ALL="$loc" bash -c "$cmd")"
    RUN_STATUS=$?
    assert_status "fallback non-ascii, invalid byte, $loc: exit status" 0
    ok=1
    case "$RUN_STDOUT" in 1:*) ok=0 ;; esac
    check "fallback non-ascii, invalid byte, $loc: line printed" "$ok" "stdout was [$RUN_STDOUT]"
    RUN_STDOUT="$(f="$plain" LC_ALL="$loc" bash -c "$cmd")"
    RUN_STATUS=$?
    assert_status "fallback non-ascii, plain ascii, $loc: exit status" 1
    assert_stdout_empty "fallback non-ascii, plain ascii, $loc: no output"
  done
}

# Test list: each test function name is appended here.
TESTS=(
  test_dispatcher_usage
  test_create
  test_create_default_base
  test_create_failure_after_validation
  test_clean
  test_clean_cdpath
  test_runner_cdpath
  test_spaced_path
  test_clean_admin_checkout
  test_check_prompt
  test_check_prompt_blank
  test_empty_path_args
  test_check_readset
  test_fallback_non_ascii
)

# DP_NESTED=1 runs only test_dispatcher_usage. The CDPATH test sets it on one
# nested call to keep that run short; it is never set in a normal run.
if [ "${DP_NESTED:-}" = "1" ]; then
  TESTS=(test_dispatcher_usage)
fi

for test_name in "${TESTS[@]}"; do
  "$test_name"
done

printf '%d passed, %d failed\n' "$PASS" "$FAIL"
if [ "$FAIL" -eq 0 ]; then
  exit 0
fi
exit 1
