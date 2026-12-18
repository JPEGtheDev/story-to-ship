#!/bin/sh
# Hermetic test of scripts/ci-local.sh, the local mirror of the fast CI checks.
# Every run goes against a fixture repository under a mktemp -d directory that an
# EXIT trap removes; the real suites, the real guard and the real repository are
# never run or written. Usage: sh scripts/tests/test-ci-local.sh (from any directory).
# Output: one PASS or FAIL line per case, then CASES RUN: n; FAILED: m.
# Exit: 1 when a case failed or the case count differs from EXPECTED_CASES, else 0.

EXPECTED_CASES=13

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE CDPATH
SH_BIN=$(command -v sh)
TAB=$(printf '\t')
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$SCRIPT_DIR/../.." && pwd)
REAL_SCRIPT=$ROOT/scripts/ci-local.sh
REAL_WF=$ROOT/.github/workflows/validate.yml

TMP=$(mktemp -d) || exit 1
trap 'rm -rf "$TMP"' EXIT

CASES_RUN=0
CASES_FAILED=0

# record NAME REASONS: count the case; PASS when REASONS is empty, else FAIL with REASONS.
record() {
  CASES_RUN=$((CASES_RUN + 1))
  if [ -z "$2" ]; then
    printf 'PASS: %s\n' "$1"
  else
    CASES_FAILED=$((CASES_FAILED + 1))
    printf 'FAIL: %s: %s\n' "$1" "$2"
  fi
}

# append REASONS NEW: join a new reason onto the reason list.
append() {
  printf '%s' "${1:+$1; }$2"
}

# ascii_only FILE: true when FILE exists and holds only printable ASCII or tabs.
ascii_only() {
  [ -f "$1" ] && ! LC_ALL=C grep -q "[^ -~$TAB]" "$1"
}

# names_for GROUP: the step names of the data lines of GROUP, in list order.
names_for() {
  awk -F'|' -v want="$1" '$1 == want { sub(/^[^|]*\|/, ""); print }' "$DATA"
}

# write_workflow FILE SKIPNAME: one job validate with one step per data line of DATA;
# the step named SKIPNAME is left out.
write_workflow() {
  {
    printf 'name: Validate\n'
    printf 'jobs:\n'
    printf '  validate:\n'
    printf '    steps:\n'
    while IFS= read -r line; do
      [ -n "$line" ] || continue
      name=${line#*|}
      if [ -n "$2" ] && [ "$name" = "$2" ]; then
        continue
      fi
      printf '      - name: %s\n' "$name"
      printf '        run: |\n'
      # shellcheck disable=SC2016
      printf '          echo "RAN %s" >> "$LOG"\n' "$name"
      case $name in
        'Validate hooks.json') printf '          jq empty hooks/hooks.json\n' ;;
        'Shellcheck shell scripts') printf '          shellcheck scripts/ci-local.sh\n' ;;
        'Run '*'unit tests'*) printf "          python3 -m unittest discover -s x -p 'test_*.py'\n" ;;
      esac
    done < "$DATA"
  } > "$1"
}

# make_fixture DIR SKIPNAME: a git repository with the script under test (when present)
# and the generated workflow, committed as the base commit.
make_fixture() {
  git init -q "$1" > /dev/null 2>&1
  mkdir -p "$1/scripts" "$1/.github/workflows"
  git -C "$1" config user.name "ci-local test"
  git -C "$1" config user.email "ci-local-test@example.invalid"
  git -C "$1" config commit.gpgsign false
  if [ -f "$REAL_SCRIPT" ]; then
    cp "$REAL_SCRIPT" "$1/scripts/ci-local.sh"
    chmod 755 "$1/scripts/ci-local.sh"
  fi
  write_workflow "$1/.github/workflows/validate.yml" "$2"
  git -C "$1" add -A > /dev/null 2>&1
  git -C "$1" commit -q -m "base" > /dev/null 2>&1
}

# run_case NAME DIR SCRIPT SHIMFAIL [ARG...]: run sh SCRIPT from DIR with the shims first on
# PATH and LOG set to TMP/NAME.log; stdout, stderr and the exit status go to TMP/NAME.*.
run_case() {
  rc_name=$1
  rc_dir=$2
  rc_script=$3
  rc_fail=$4
  shift 4
  : > "$TMP/$rc_name.log"
  : > "$TMP/$rc_name.out"
  : > "$TMP/$rc_name.err"
  # CASE_CDPATH, when set by the caller, is exported to the run as CDPATH; it is empty by default.
  (
    cd "$rc_dir" || exit 1
    if [ -n "$CASE_CDPATH" ]; then
      CDPATH=$CASE_CDPATH
      export CDPATH
    fi
    env PATH="$TMP/shims:$PATH" LOG="$TMP/$rc_name.log" SHIM_FAIL="$rc_fail" \
      "$SH_BIN" "$rc_script" "$@" > "$TMP/$rc_name.out" 2> "$TMP/$rc_name.err"
  )
  printf '%s\n' "$?" > "$TMP/$rc_name.rc"
}

# ran_lines FILE: the RAN lines of a LOG file.
ran_lines() {
  grep '^RAN ' "$1" 2> /dev/null
}

# rc_of NAME: the saved exit status of run NAME.
rc_of() {
  cat "$TMP/$1.rc" 2> /dev/null
}

case_default_runs() {
  rs=""
  [ -s "$TMP/names_default" ] || rs=$(append "$rs" "no static or tests step names read from scripts/ci-local.sh")
  [ "$(rc_of default)" = 0 ] || rs=$(append "$rs" "exit $(rc_of default), expected 0")
  while IFS= read -r n; do
    grep -qxF "[+] $n" "$TMP/default.out" || rs=$(append "$rs" "no stdout line [+] $n")
    grep -qxF "RAN $n" "$TMP/default.log" || rs=$(append "$rs" "no RAN line for $n")
  done < "$TMP/names_default"
  while IFS= read -r n; do
    grep -qxF "RAN $n" "$TMP/default.log" && rs=$(append "$rs" "guard step ran without --with-guard: $n")
  done < "$TMP/names_guard"
  ascii_only "$TMP/default.out" || rs=$(append "$rs" "stdout is not ASCII")
  ascii_only "$TMP/default.err" || rs=$(append "$rs" "stderr is not ASCII")
  record "default-runs-static-and-tests" "$rs"
}

case_default_order() {
  rs=""
  [ -s "$TMP/names_default" ] || rs=$(append "$rs" "no static or tests step names read from scripts/ci-local.sh")
  ran_lines "$TMP/default.log" > "$TMP/default.ran"
  cmp -s "$TMP/exp_default.ran" "$TMP/default.ran" || rs=$(append "$rs" "RAN lines are not in list order (static, then tests)")
  record "default-order" "$rs"
}

case_with_guard() {
  rs=""
  [ -s "$TMP/names_guard" ] || rs=$(append "$rs" "no guard step names read from scripts/ci-local.sh")
  [ "$(rc_of guard)" = 0 ] || rs=$(append "$rs" "exit $(rc_of guard), expected 0")
  ran_lines "$TMP/guard.log" > "$TMP/guard.ran"
  cmp -s "$TMP/exp_guard.ran" "$TMP/guard.ran" || rs=$(append "$rs" "RAN lines are not static, tests, then guard in list order")
  record "with-guard-adds-guard-last" "$rs"
}

case_unknown_flag() {
  rs=""
  [ "$(rc_of unk)" = 2 ] || rs=$(append "$rs" "exit $(rc_of unk), expected 2")
  [ ! -s "$TMP/unk.out" ] || rs=$(append "$rs" "stdout is not empty")
  first=$(head -n 1 "$TMP/unk.err" 2> /dev/null)
  case $first in
    usage*) ;;
    *) rs=$(append "$rs" "stderr does not start with usage") ;;
  esac
  ascii_only "$TMP/unk.err" || rs=$(append "$rs" "stderr is not ASCII")
  [ ! -s "$TMP/unk.log" ] || rs=$(append "$rs" "a step ran for an unknown flag")
  record "unknown-flag-exit-2" "$rs"
}

case_help() {
  rs=""
  [ "$(rc_of help)" = 0 ] || rs=$(append "$rs" "exit $(rc_of help), expected 0")
  grep -qi usage "$TMP/help.out" || rs=$(append "$rs" "stdout has no usage text")
  grep -qF -- --with-guard "$TMP/help.out" || rs=$(append "$rs" "stdout does not name --with-guard")
  grep -qF "may fetch origin/main" "$TMP/help.out" || rs=$(append "$rs" "stdout does not say --with-guard may fetch origin/main")
  sed -n 1,12p "$REAL_SCRIPT" | grep -qF "may fetch origin/main" || rs=$(append "$rs" "header comment does not say --with-guard may fetch origin/main")
  [ ! -s "$TMP/help.err" ] || rs=$(append "$rs" "stderr is not empty")
  [ ! -s "$TMP/help.log" ] || rs=$(append "$rs" "a step ran for --help")
  record "help-exit-0" "$rs"
}

case_failing_step() {
  rs=""
  [ "$(rc_of fail)" = 1 ] || rs=$(append "$rs" "exit $(rc_of fail), expected 1")
  grep -qF "[-] Shellcheck shell scripts" "$TMP/fail.out" || rs=$(append "$rs" "stdout has no [-] Shellcheck shell scripts line")
  cat "$TMP/fail.out" "$TMP/fail.err" > "$TMP/fail.both"
  grep -qF "simulated failure" "$TMP/fail.both" || rs=$(append "$rs" "shim text simulated failure is missing")
  grep -qxF "RAN Shellcheck shell scripts" "$TMP/fail.log" || rs=$(append "$rs" "no RAN line for Shellcheck shell scripts")
  while IFS= read -r n; do
    grep -qxF "RAN $n" "$TMP/fail.log" && rs=$(append "$rs" "a tests step ran after the failure: $n")
  done < "$TMP/names_tests"
  record "failing-step-exits-1-and-stops" "$rs"
}

case_tree_unchanged() {
  rs=""
  [ "$(rc_of default)" = 0 ] || rs=$(append "$rs" "default run exit $(rc_of default), expected 0")
  [ "$(rc_of guard)" = 0 ] || rs=$(append "$rs" "--with-guard run exit $(rc_of guard), expected 0")
  [ "$(rc_of fail)" = 1 ] || rs=$(append "$rs" "failing run exit $(rc_of fail), expected 1")
  [ ! -s "$TMP/st-before.txt" ] || rs=$(append "$rs" "fixture not clean before the runs")
  [ ! -s "$TMP/st-default.txt" ] || rs=$(append "$rs" "the default run dirtied the tree")
  [ ! -s "$TMP/st-guard.txt" ] || rs=$(append "$rs" "the --with-guard run dirtied the tree")
  [ ! -s "$TMP/st-fail.txt" ] || rs=$(append "$rs" "the failing run dirtied the tree")
  record "failing-step-leaves-tree-unchanged" "$rs"
}

case_worktree() {
  rs=""
  [ -s "$TMP/names_default" ] || rs=$(append "$rs" "no static or tests step names read from scripts/ci-local.sh")
  [ "$(rc_of wt)" = 0 ] || rs=$(append "$rs" "exit $(rc_of wt), expected 0")
  ran_lines "$TMP/wt.log" > "$TMP/wt.ran"
  cmp -s "$TMP/exp_default.ran" "$TMP/wt.ran" || rs=$(append "$rs" "RAN lines from the worktree run differ from the static and tests lines")
  [ ! -s "$TMP/st-wt.txt" ] || rs=$(append "$rs" "main fixture status is dirty after the worktree run")
  record "runs-from-a-worktree" "$rs"
}

case_missing_step() {
  rs=""
  [ "$(rc_of miss)" = 2 ] || rs=$(append "$rs" "exit $(rc_of miss), expected 2")
  grep -qF "step not found: Run eval runner unit tests" "$TMP/miss.err" || rs=$(append "$rs" "stderr has no step not found line")
  [ ! -s "$TMP/miss.log" ] || rs=$(append "$rs" "a step ran before the missing-step check")
  record "missing-step-exits-2-before-running" "$rs"
}

case_cdpath_exported() {
  # Arrange: the run is the cdpath run of the fixture with CDPATH exported.
  rs=""
  # Act: the saved status and RAN lines come from that run.
  ran_lines "$TMP/cdpath.log" > "$TMP/cdpath.ran"
  # Assert: exit 0 and the same RAN lines as the plain default run.
  [ "$(rc_of cdpath)" = 0 ] || rs=$(append "$rs" "exit $(rc_of cdpath), expected 0")
  cmp -s "$TMP/exp_default.ran" "$TMP/cdpath.ran" || rs=$(append "$rs" "RAN lines with CDPATH exported differ from the default run")
  record "cdpath-exported" "$rs"
}

case_bytecode() {
  rs=""
  grep -qxF "BYTECODE=1" "$TMP/default.log" || rs=$(append "$rs" "no BYTECODE=1 line in the default run LOG")
  record "no-bytecode-flag-for-python" "$rs"
}

case_real_names() {
  rs=""
  [ -s "$TMP/names_all" ] || rs=$(append "$rs" "no step names read from scripts/ci-local.sh")
  while IFS= read -r n; do
    c=$(grep -cxF -- "      - name: $n" "$REAL_WF" 2> /dev/null)
    [ "$c" = 1 ] || rs=$(append "$rs" "[$n] matches ${c:-0} lines in validate.yml, expected 1")
  done < "$TMP/names_all"
  record "step-names-exist-once-in-real-workflow" "$rs"
}

case_extract_run_copy() {
  # Arrange: the real copy in scripts/ci-local.sh and the guard in tools/validate_workflow/run.sh.
  rs=""
  guard_fn=$ROOT/tools/validate_workflow/run.sh
  # Act: extract the extract_run body from each file, from its first line through the first line that is exactly "}".
  awk '$0 == "extract_run() {" { on = 1 } on { print } on && $0 == "}" { exit }' "$REAL_SCRIPT" > "$TMP/copy-ci-local.fn"
  awk '$0 == "extract_run() {" { on = 1 } on { print } on && $0 == "}" { exit }' "$guard_fn" > "$TMP/copy-run.fn"
  # Assert: both bodies are non-empty and identical.
  [ -s "$TMP/copy-ci-local.fn" ] || rs=$(append "$rs" "no extract_run body read from scripts/ci-local.sh")
  [ -s "$TMP/copy-run.fn" ] || rs=$(append "$rs" "no extract_run body read from tools/validate_workflow/run.sh")
  cmp -s "$TMP/copy-ci-local.fn" "$TMP/copy-run.fn" || rs=$(append "$rs" "extract_run body in scripts/ci-local.sh differs from tools/validate_workflow/run.sh")
  record "extract-run-copy-matches-guard" "$rs"
}

# Data lines between the step markers of the REAL script; none when a marker is missing.
DATA=$TMP/data.txt
if grep -qx '# BEGIN STEPS' "$REAL_SCRIPT" 2> /dev/null && grep -qx '# END STEPS' "$REAL_SCRIPT" 2> /dev/null; then
  sed -n '/^# BEGIN STEPS$/,/^# END STEPS$/{
/^# BEGIN STEPS$/d
/^# END STEPS$/d
p
}' "$REAL_SCRIPT" > "$DATA"
else
  : > "$DATA"
fi

names_for static > "$TMP/names_static"
names_for tests > "$TMP/names_tests"
names_for guard > "$TMP/names_guard"
cat "$TMP/names_static" "$TMP/names_tests" > "$TMP/names_default"
cat "$TMP/names_default" "$TMP/names_guard" > "$TMP/names_all"
sed 's/^/RAN /' "$TMP/names_default" > "$TMP/exp_default.ran"
sed 's/^/RAN /' "$TMP/names_all" > "$TMP/exp_guard.ran"

# Shims: jq, shellcheck and python3 log their arguments and fail on SHIM_FAIL.
mkdir -p "$TMP/shims"
cat > "$TMP/shim.tpl" <<'SHIMEOF'
#!/bin/sh
echo "@NAME@ $*" >> "$LOG"
@EXTRA@
if [ "$SHIM_FAIL" = "@NAME@" ]; then
  echo "@NAME@: simulated failure" >&2
  exit 1
fi
exit 0
SHIMEOF
sed -e 's/@NAME@/jq/g' -e '/@EXTRA@/d' "$TMP/shim.tpl" > "$TMP/shims/jq"
sed -e 's/@NAME@/shellcheck/g' -e '/@EXTRA@/d' "$TMP/shim.tpl" > "$TMP/shims/shellcheck"
# shellcheck disable=SC2016
sed -e 's/@NAME@/python3/g' -e 's/@EXTRA@/echo "BYTECODE=$PYTHONDONTWRITEBYTECODE" >> "$LOG"/' "$TMP/shim.tpl" > "$TMP/shims/python3"
chmod 755 "$TMP/shims/jq" "$TMP/shims/shellcheck" "$TMP/shims/python3"

# Fixtures: FIX is the main fixture, FIXMISS lacks one tests step.
FIX=$TMP/fix
FIXMISS=$TMP/fixmiss
make_fixture "$FIX" ""
make_fixture "$FIXMISS" "Run eval runner unit tests"
git -C "$FIX" status --porcelain > "$TMP/st-before.txt" 2>&1

# The runs: one per fixture scenario.
run_case default "$FIX" "$FIX/scripts/ci-local.sh" ""
git -C "$FIX" status --porcelain > "$TMP/st-default.txt" 2>&1
run_case guard "$FIX" "$FIX/scripts/ci-local.sh" "" --with-guard
git -C "$FIX" status --porcelain > "$TMP/st-guard.txt" 2>&1
run_case fail "$FIX" "$FIX/scripts/ci-local.sh" shellcheck
git -C "$FIX" status --porcelain > "$TMP/st-fail.txt" 2>&1
git -C "$FIX" worktree add -q "$TMP/fixwt" -b wt > /dev/null 2>&1
run_case wt "$TMP" "$TMP/fixwt/scripts/ci-local.sh" ""
git -C "$FIX" status --porcelain > "$TMP/st-wt.txt" 2>&1
run_case unk "$FIX" "$FIX/scripts/ci-local.sh" "" --bogus
run_case help "$FIX" "$FIX/scripts/ci-local.sh" "" --help
run_case miss "$FIXMISS" "$FIXMISS/scripts/ci-local.sh" ""
# The cdpath run: a relative script path from the fixture with CDPATH exported in the run environment.
CASE_CDPATH=.:$TMP
run_case cdpath "$FIX" "scripts/ci-local.sh" ""
CASE_CDPATH=

case_default_runs
case_default_order
case_with_guard
case_unknown_flag
case_help
case_failing_step
case_tree_unchanged
case_worktree
case_missing_step
case_cdpath_exported
case_bytecode
case_real_names
case_extract_run_copy

printf 'CASES RUN: %s; FAILED: %s\n' "$CASES_RUN" "$CASES_FAILED"
if [ "$CASES_FAILED" -ne 0 ] || [ "$CASES_RUN" -ne "$EXPECTED_CASES" ]; then
  exit 1
fi
exit 0
