#!/bin/sh
# Fixture tests for tools/rule_text_order/check.sh (POSIX sh, git only).
# Each case builds a throwaway git repo under its own directory inside one
# mktemp -d root, runs the check with that repo as the current directory, and
# asserts the exit status and stdout lines. The root is removed by the EXIT trap.
# Run: sh tools/rule_text_order/tests/run.sh   (exit 0 all pass, 1 any fail)
# shellcheck disable=SC2329 # test and helper functions are invoked by name via run_case

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

HERE=$(cd "$(dirname "$0")" && pwd) || exit 2
CHECK="$HERE/../check.sh"
TMPROOT=$(mktemp -d) || exit 2
trap 'rm -rf "$TMPROOT"' EXIT
trap 'exit 2' INT TERM HUP

PASS=0
FAILS=0
N=0
REPO=""
TESTDIR=""
ERRF=""
RC=0
OUT=""
GOT=0
STATUS=0

# ---- assertions: a failed assertion prints a detail line and ends the case ----

fail() {
  printf '    %s\n' "$*" >&2
  exit 1
}

expect_rc() {
  [ "$RC" -eq "$1" ] || fail "exit status $RC, expected $1"
}

expect_line() { # exact stdout line
  printf '%s\n' "$OUT" | grep -qxF -- "$1" || fail "stdout has no line: $1"
}

expect_text() { # substring of stdout
  printf '%s\n' "$OUT" | grep -qF -- "$1" || fail "stdout lacks text: $1"
}

expect_findings() { # n: the FINDINGS line and the count of FINDING lines
  expect_line "FINDINGS: $1"
  GOT=$(printf '%s\n' "$OUT" | grep -c '^FINDING ' || true)
  [ "$GOT" -eq "$1" ] || fail "FINDING lines: $GOT, expected $1"
}

expect_no_findings_line() {
  if printf '%s\n' "$OUT" | grep -q '^FINDINGS:'; then
    fail "stdout has a FINDINGS line"
  fi
}

expect_stderr_message() {
  [ -s "$ERRF" ] || fail "no message on stderr"
}

expect_stderr_text() { # substring of stderr
  grep -qF -- "$1" "$ERRF" || fail "stderr lacks text: $1"
}

# ---- fixture helpers: all git work happens in REPO ----

new_repo() {
  REPO="$TESTDIR/repo"
  mkdir -p "$REPO"
  git -C "$REPO" init -q
  git -C "$REPO" symbolic-ref HEAD refs/heads/main
  git -C "$REPO" config user.name "Fixture"
  git -C "$REPO" config user.email "fixture@example.invalid"
  git -C "$REPO" config commit.gpgsign false
}

base_repo() { # repo with one base commit on main
  new_repo
  put README.md "base"
  cm -m "base"
}

g() {
  git -C "$REPO" "$@"
}

put() { # path content: write and stage one file
  mkdir -p "$REPO/$(dirname "$1")"
  printf '%s\n' "$2" > "$REPO/$1"
  g add -- "$1"
}

cm() { # commit with the given -m arguments
  g commit -q "$@"
}

start_work() { # branch the work line off main
  g checkout -q -b work
}

run_check() { # [base-ref]: sets RC, OUT and the stderr file ERRF
  RC=0
  OUT=$(cd "$REPO" && sh "$CHECK" "$@" 2>"$ERRF") || RC=$?
}

# ---- cases: one function per case, named after it ----

test_case_then_rule() {
  base_repo
  start_work
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_rule_then_case() {
  base_repo
  start_work
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "rule text with no earlier eval case commit: skills/a/SKILL.md"
}

test_one_commit_holds_both() {
  base_repo
  start_work
  put evals/alpha/case.yaml "name: alpha"
  put skills/a/SKILL.md "rule"
  cm -m "add case and rule"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/a/SKILL.md"
}

test_eval_only_branch() {
  base_repo
  start_work
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  put evals/alpha/prompt.md "prompt"
  cm -m "add prompt"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_agents_line_no_case() {
  base_repo
  start_work
  put agents/reviewer.md "agent"
  cm -m "add agent"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "agents/reviewer.md"
}

test_rename_only_rule_text() {
  base_repo
  put skills/a/SKILL.md "rule"
  cm -m "base rule"
  start_work
  mkdir -p "$REPO/skills/b"
  g mv skills/a/SKILL.md skills/b/SKILL.md
  cm -m "rename rule"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_real_trailer_exempts() {
  base_repo
  start_work
  put skills/a/SKILL.md "rule"
  cm -m "add rule" -m "Rule-text: none"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_trailer_words_in_body_paragraph() {
  base_repo
  start_work
  put skills/a/SKILL.md "rule"
  cm -m "add rule" -m "Rule-text: none" -m "Prose paragraph closes the message."
  run_check main
  expect_rc 1
  expect_findings 1
}

test_trailer_words_in_subject() {
  base_repo
  start_work
  put skills/a/SKILL.md "rule"
  cm -m "Rule-text: none" -m "Prose body."
  run_check main
  expect_rc 1
  expect_findings 1
}

test_unknown_base_ref() {
  base_repo
  run_check no-such-ref
  expect_rc 2
  expect_no_findings_line
  expect_stderr_message
}

test_not_a_git_repo() {
  REPO="$TESTDIR/plain"
  mkdir -p "$REPO"
  run_check
  expect_rc 2
  expect_no_findings_line
  expect_stderr_message
}

test_shallow_clone_missing_base() {
  base_repo
  BASE=$(g rev-parse main)
  start_work
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  git clone -q --depth 1 "file://$REPO" "$TESTDIR/clone" 2>/dev/null
  REPO="$TESTDIR/clone"
  run_check "$BASE"
  expect_rc 2
  expect_no_findings_line
  expect_stderr_message
}

test_empty_range() {
  base_repo
  run_check main
  expect_rc 0
  expect_findings 0
}

test_merge_of_newer_main() {
  base_repo
  start_work
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  g checkout -q main
  put skills/m/SKILL.md "main rule"
  cm -m "main rule"
  g checkout -q work
  g merge -q --no-ff -m "merge main into work" main
  run_check main
  expect_rc 0
  expect_findings 0
}

test_unrelated_commit_between() {
  base_repo
  start_work
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  put docs/notes.md "notes"
  cm -m "unrelated notes"
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_several_rule_commits_after_case() {
  base_repo
  start_work
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  put skills/a/SKILL.md "rule"
  cm -m "first rule"
  put agents/x.md "agent"
  cm -m "second rule"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_several_rule_commits_before_case() {
  base_repo
  start_work
  put skills/a/SKILL.md "rule"
  cm -m "first rule"
  put agents/x.md "agent"
  cm -m "second rule"
  put evals/alpha/case.yaml "name: alpha"
  cm -m "add eval case"
  run_check main
  expect_rc 1
  expect_findings 2
}

test_deleted_case_yaml_is_not_case() {
  base_repo
  put evals/alpha/case.yaml "name: alpha"
  cm -m "base case"
  start_work
  g rm -q evals/alpha/case.yaml
  cm -m "drop eval case"
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/a/SKILL.md"
}

test_deleted_rule_path_is_not_rule_text() {
  base_repo
  put skills/a/SKILL.md "rule"
  cm -m "base rule"
  start_work
  g rm -q skills/a/SKILL.md
  cm -m "drop rule"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_grader_or_prompt_only_is_not_case() {
  base_repo
  start_work
  put evals/alpha/prompt.md "prompt"
  cm -m "add prompt"
  put evals/alpha/graders/g.md "grader"
  cm -m "add grader"
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/a/SKILL.md"
}

test_expected_default_case_counts() {
  base_repo
  start_work
  put evals-expected-default/alpha/case.yaml "name: alpha"
  cm -m "add expected-default case"
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_deep_references_path_is_rule_text() {
  base_repo
  start_work
  put skills/a/references/b.md "reference"
  cm -m "add reference"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/a/references/b.md"
}

test_non_rule_skill_file_ignored() {
  base_repo
  start_work
  put skills/a/other.md "other"
  cm -m "add other"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_non_rule_template_ignored() {
  base_repo
  start_work
  put skills/x/templates/y.md "template"
  cm -m "add template"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_non_rule_nested_reference_ignored() {
  base_repo
  start_work
  put skills/a/references/sub/x.md "nested"
  cm -m "add nested reference"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_non_rule_agent_subdir_ignored() {
  base_repo
  start_work
  put agents/sub/x.md "agent"
  cm -m "add nested agent"
  run_check main
  expect_rc 0
  expect_findings 0
}

test_space_in_rule_path() {
  base_repo
  start_work
  put "skills/a b/SKILL.md" "rule"
  cm -m "add spaced rule"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/a b/SKILL.md"
}

test_lowercase_trailer_key_not_exempt() {
  base_repo
  start_work
  put skills/a/SKILL.md "rule"
  cm -m "add rule" -m "rule-text: none"
  run_check main
  expect_rc 1
  expect_findings 1
}

test_modify_existing_rule_file() {
  base_repo
  put skills/a/SKILL.md "rule"
  cm -m "base rule"
  start_work
  put skills/a/SKILL.md "rule changed"
  cm -m "change rule"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/a/SKILL.md"
}

test_git_mv_non_rule_into_rule_path() {
  base_repo
  put docs/x.md "same text"
  cm -m "base doc"
  start_work
  mkdir -p "$REPO/skills/b"
  g mv docs/x.md skills/b/SKILL.md
  cm -m "move doc into rule path"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/b/SKILL.md"
}

test_rename_rule_with_added_line() {
  base_repo
  put skills/a/SKILL.md "$(printf 'line %s\n' 1 2 3 4 5 6 7 8 9 10)"
  cm -m "base rule"
  start_work
  mkdir -p "$REPO/skills/b"
  g mv skills/a/SKILL.md skills/b/SKILL.md
  put skills/b/SKILL.md "$(printf 'line %s\n' 1 2 3 4 5 6 7 8 9 10; printf 'added line\n')"
  cm -m "rename rule and add a line"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/b/SKILL.md"
}

test_newline_in_path_exits_two() {
  base_repo
  start_work
  put "$(printf 'skills/a\nb/SKILL.md')" "rule"
  put skills/c/SKILL.md "rule"
  cm -m "add two rules, one with an odd name"
  run_check main
  expect_rc 2
  expect_no_findings_line
  expect_stderr_text "path that git C-quotes"
}

test_newline_rename_into_rule_path() {
  base_repo
  put "$(printf 'docs/a\nb.md')" "text"
  cm -m "base oddly named file"
  start_work
  mkdir -p "$REPO/skills/b"
  g mv "$(printf 'docs/a\nb.md')" skills/b/SKILL.md
  cm -m "rename into a rule path"
  run_check main
  expect_rc 2
  expect_no_findings_line
  expect_stderr_text "path that git C-quotes"
}

test_two_paths_one_finding() {
  base_repo
  start_work
  put skills/a/SKILL.md "rule"
  put agents/reviewer.md "agent"
  cm -m "add rule and agent"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "agents/reviewer.md, skills/a/SKILL.md"
}

test_case_yaml_nested_is_not_case() {
  base_repo
  start_work
  put evals/a/b/case.yaml "name: nested"
  cm -m "add nested case.yaml"
  put skills/a/SKILL.md "rule"
  cm -m "add rule"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/a/SKILL.md"
}

test_references_root_is_rule_text() {
  base_repo
  start_work
  put skills/references/x.md "reference"
  cm -m "add root reference"
  run_check main
  expect_rc 1
  expect_findings 1
  expect_text "skills/references/x.md"
}

test_no_merge_base_exits_two() {
  base_repo
  g checkout -q --orphan other
  put skills/a/SKILL.md "rule"
  cm -m "unrelated rule"
  run_check main
  expect_rc 2
  expect_no_findings_line
  expect_stderr_text "no merge base"
}

# ---- driver: every case runs in a subshell so a failure never stops the run ----

run_case() { # name function
  N=$((N + 1))
  TESTDIR="$TMPROOT/case$N"
  ERRF="$TESTDIR/stderr"
  mkdir -p "$TESTDIR"
  # No if/&&/|| around the subshell: set -e must stay on for setup commands.
  ( set -e; "$2" )
  STATUS=$?
  if [ "$STATUS" -eq 0 ]; then
    PASS=$((PASS + 1))
    printf '[+] %s\n' "$1"
  else
    FAILS=$((FAILS + 1))
    printf '[-] %s\n' "$1"
  fi
}

run_case "case commit then rule commit" test_case_then_rule
run_case "rule then case" test_rule_then_case
run_case "one commit holding both" test_one_commit_holds_both
run_case "eval-only branch" test_eval_only_branch
run_case "agents line with no case" test_agents_line_no_case
run_case "rename-only of a rule-text path" test_rename_only_rule_text
run_case "real trailer Rule-text: none" test_real_trailer_exempts
run_case "same words in a body paragraph" test_trailer_words_in_body_paragraph
run_case "same words in the subject" test_trailer_words_in_subject
run_case "unknown base ref" test_unknown_base_ref
run_case "not a git repo" test_not_a_git_repo
run_case "shallow clone missing the base" test_shallow_clone_missing_base
run_case "empty range" test_empty_range
run_case "merge of newer main into the branch" test_merge_of_newer_main
run_case "unrelated commit between case and rule" test_unrelated_commit_between
run_case "several rule commits after one early case" test_several_rule_commits_after_case
run_case "several rule commits before the case" test_several_rule_commits_before_case
run_case "deleted case.yaml is not a case commit" test_deleted_case_yaml_is_not_case
run_case "deleted rule path is not rule text" test_deleted_rule_path_is_not_rule_text
run_case "grader-only or prompt-only is not a case commit" test_grader_or_prompt_only_is_not_case
run_case "case under evals-expected-default counts" test_expected_default_case_counts
run_case "deep references path is rule text" test_deep_references_path_is_rule_text
run_case "skills/a/other.md is not rule text" test_non_rule_skill_file_ignored
run_case "skills/x/templates/y.md is not rule text" test_non_rule_template_ignored
run_case "skills/a/references/sub/x.md is not rule text" test_non_rule_nested_reference_ignored
run_case "agents/sub/x.md is not rule text" test_non_rule_agent_subdir_ignored
run_case "path with a space is rule text" test_space_in_rule_path
run_case "lower-case trailer key is not exempt" test_lowercase_trailer_key_not_exempt
run_case "modifying an existing rule file is rule text" test_modify_existing_rule_file
run_case "git mv of a non-rule file into a rule path" test_git_mv_non_rule_into_rule_path
run_case "rename into a rule path with an added line" test_rename_rule_with_added_line
run_case "path with a newline exits 2" test_newline_in_path_exits_two
run_case "rename of an oddly named file into a rule path exits 2" test_newline_rename_into_rule_path
run_case "two rule paths in one commit give one finding" test_two_paths_one_finding
run_case "nested evals/a/b/case.yaml is not a case" test_case_yaml_nested_is_not_case
run_case "skills/references/x.md is rule text" test_references_root_is_rule_text
run_case "unrelated history exits 2 with no merge base" test_no_merge_base_exits_two

printf '%s passed, %s failed\n' "$PASS" "$FAILS"
if [ "$FAILS" -gt 0 ]; then
  exit 1
fi
exit 0
