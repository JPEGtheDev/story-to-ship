#!/usr/bin/env bash
# Hermetic test harness for tools/first_action_audit/first-action-audit.sh
#
# Sibling to hooks/tests/run-bootstrap-gate.sh, following the same
# fixture-dir pattern: per-case directories under fixtures/ carry an input
# transcript and expected outputs; this runner invokes the detector script
# and asserts exit code and stdout content.
#
# Case directory contract:
#   input.jsonl          - transcript JSONL fed as the default argument to
#                           the script (may be ABSENT for cases that test
#                           missing-file handling; see "args" below)
#   args                 - optional; if present, its single line is
#                           word-split and used as the full argument list
#                           to the script INSTEAD of the default
#                           "<case_dir>/input.jsonl" argument. Any literal
#                           token {{INPUT}} in the resulting argument list
#                           is substituted with "<case_dir>/input.jsonl",
#                           so a case can combine its own input.jsonl with
#                           extra arguments (e.g. an explicit N).
#   expect_exit          - required; exact integer exit code
#   expect_stdout_grep   - required; newline list, every pattern must be
#                           found in stdout via grep -qF. A 0-byte (empty)
#                           file means no stdout assertions for this case.
#   expect_stderr_grep   - optional; newline list, every non-empty line must
#                           be found in stderr via grep -qF. Absent file
#                           means no stderr substring assertions.
#   expect_stderr_empty  - optional; marker file. When present, stderr must
#                           be 0 bytes. Its content is ignored. Absent file
#                           means no stderr-emptiness assertion.
#   expect_stdout_absent - optional; newline list, every non-empty line must
#                           NOT be found in stdout via grep -qF. Absent file
#                           means no negative stdout assertions.
#   expect_stdout_exact  - optional; stdout must equal this file's content
#                           exactly, after the usual command-substitution
#                           trailing-newline stripping on both sides. Absent
#                           file means no exact-stdout assertion.
#
# Robustness section (runs after the fixture loop, before the Total line):
# pins how the script handles a path with spaces and non-ASCII letters, a
# symlink, a subfolder cwd, an exported CDPATH, a spaced TMPDIR and an
# unreadable file. Every check except robust_unreadable_file and the
# robust_jq_failure_* checks (each asserts its own exit 2) must match the stdout and
# exit code of a direct run on fixtures/clean_bootstrap_first/input.jsonl.
# robust_reference pins that direct run to its expect_stdout_exact file. The
# unreadable check is skipped (SKIP line, no count) when running as root.

unset CDPATH
SCRIPT_DIR="$(cd -- "$(dirname "${BASH_SOURCE[0]}")" >/dev/null && pwd)"
SCRIPT_UNDER_TEST="$SCRIPT_DIR/../first-action-audit.sh"
FIXTURES_DIR="$SCRIPT_DIR/fixtures"

pass=0
fail=0

run_case() {
  local case_dir="$1"
  local name
  name="$(basename "$case_dir")"

  local input_file="$case_dir/input.jsonl"
  local args_file="$case_dir/args"
  local expect_exit_file="$case_dir/expect_exit"
  local expect_stdout_grep_file="$case_dir/expect_stdout_grep"
  local expect_stderr_grep_file="$case_dir/expect_stderr_grep"
  local expect_stderr_empty_file="$case_dir/expect_stderr_empty"
  local expect_stdout_absent_file="$case_dir/expect_stdout_absent"
  local expect_stdout_exact_file="$case_dir/expect_stdout_exact"

  local ok=1
  local reasons=()

  if [[ ! -f "$expect_exit_file" ]]; then
    ok=0
    reasons+=("missing required file: expect_exit")
  fi
  if [[ ! -f "$expect_stdout_grep_file" ]]; then
    ok=0
    reasons+=("missing required file: expect_stdout_grep")
  fi

  if [[ "$ok" -eq 0 ]]; then
    echo "FAIL: $name"
    for reason in "${reasons[@]}"; do
      echo "  - $reason"
    done
    fail=$((fail + 1))
    return
  fi

  if [[ ! -f "$SCRIPT_UNDER_TEST" ]]; then
    ok=0
    reasons+=("script missing: $SCRIPT_UNDER_TEST")
  fi

  local -a invoke_args
  if [[ -f "$args_file" ]]; then
    local args_line
    args_line="$(head -n 1 "$args_file")"
    # Unquoted on purpose (word-split into args); this also globs -- a literal * or ? in an args file would be pathname-expanded against CWD, not passed literally.
    # shellcheck disable=SC2206
    invoke_args=($args_line)
    # Substitute the {{INPUT}} token (if present) with this case's own
    # input.jsonl, so a case can pair its input with extra arguments.
    local i
    for i in "${!invoke_args[@]}"; do
      if [[ "${invoke_args[$i]}" == "{{INPUT}}" ]]; then
        invoke_args[i]="$input_file"
      fi
    done
  else
    invoke_args=("$input_file")
  fi

  local err_file
  err_file="$(mktemp)" || {
    echo "FAIL: $name"
    echo "  - mktemp failed for stderr capture"
    fail=$((fail + 1))
    return
  }

  local actual_stdout actual_exit
  actual_stdout="$(bash "$SCRIPT_UNDER_TEST" "${invoke_args[@]}" 2>"$err_file")"
  actual_exit=$?

  local stderr_nonempty=0
  [[ -s "$err_file" ]] && stderr_nonempty=1
  local actual_stderr
  actual_stderr="$(cat "$err_file")"
  rm -f "$err_file"

  local expect_exit
  expect_exit="$(tr -d '[:space:]' <"$expect_exit_file")"
  if [[ "$actual_exit" -ne "$expect_exit" ]]; then
    ok=0
    reasons+=("exit code mismatch: expected $expect_exit got $actual_exit")
  fi

  while IFS= read -r pattern; do
    [[ -z "$pattern" ]] && continue
    if ! grep -qF "$pattern" <<<"$actual_stdout"; then
      ok=0
      reasons+=("stdout missing expected substring: $pattern (got [$actual_stdout])")
    fi
  done <"$expect_stdout_grep_file"

  if [[ -f "$expect_stderr_grep_file" ]]; then
    while IFS= read -r pattern; do
      [[ -z "$pattern" ]] && continue
      if ! grep -qF "$pattern" <<<"$actual_stderr"; then
        ok=0
        reasons+=("stderr missing expected substring: $pattern (got [$actual_stderr])")
      fi
    done <"$expect_stderr_grep_file"
  fi

  if [[ -f "$expect_stderr_empty_file" && "$stderr_nonempty" -eq 1 ]]; then
    ok=0
    reasons+=("stderr expected to be empty but has content: [$actual_stderr]")
  fi

  if [[ -f "$expect_stdout_absent_file" ]]; then
    while IFS= read -r pattern; do
      [[ -z "$pattern" ]] && continue
      if grep -qF "$pattern" <<<"$actual_stdout"; then
        ok=0
        reasons+=("stdout contains forbidden substring: $pattern (got [$actual_stdout])")
      fi
    done <"$expect_stdout_absent_file"
  fi

  if [[ -f "$expect_stdout_exact_file" ]]; then
    local expected_stdout
    expected_stdout="$(cat "$expect_stdout_exact_file")"
    if [[ "$actual_stdout" != "$expected_stdout" ]]; then
      ok=0
      reasons+=("stdout mismatch: expected [$expected_stdout] got [$actual_stdout]")
    fi
  fi

  if [[ "$ok" -eq 1 ]]; then
    echo "PASS: $name"
    pass=$((pass + 1))
  else
    echo "FAIL: $name"
    for reason in "${reasons[@]}"; do
      echo "  - $reason"
    done
    fail=$((fail + 1))
  fi
}

for case_dir in "$FIXTURES_DIR"/*/; do
  run_case "${case_dir%/}"
done

# Robustness section. Pins of existing behavior, not proofs of a defect. The
# script itself reads neither TMPDIR nor CDPATH: bash may write large here-strings
# to a temp file under TMPDIR, so the spaced-TMPDIR check only bites on large
# input, and CDPATH is never read.
robust_input="$FIXTURES_DIR/clean_bootstrap_first/input.jsonl"
robust_scratch=""
trap '[[ -z "$robust_scratch" ]] || rm -rf -- "$robust_scratch"' EXIT

robust_ref_out="$(bash "$SCRIPT_UNDER_TEST" "$robust_input" 2>/dev/null)"
robust_ref_rc=$?

# The reference itself must equal the pinned exact output and exit 0, so the
# comparisons below cannot pass against a broken reference (for example, a stub).
robust_ref_expected="$(cat -- "$FIXTURES_DIR/clean_bootstrap_first/expect_stdout_exact")"
if [[ "$robust_ref_out" == "$robust_ref_expected" && "$robust_ref_rc" -eq 0 ]]; then
  echo "PASS: robust_reference"
  pass=$((pass + 1))
else
  echo "FAIL: robust_reference"
  echo "  - expected exit 0 stdout [$robust_ref_expected]"
  echo "  - got exit $robust_ref_rc stdout [$robust_ref_out]"
  fail=$((fail + 1))
fi

robust_compare() {
  local name="$1" out="$2" rc="$3"
  if [[ "$out" == "$robust_ref_out" && "$rc" -eq "$robust_ref_rc" ]]; then
    echo "PASS: robust_$name"
    pass=$((pass + 1))
  else
    echo "FAIL: robust_$name"
    echo "  - expected exit $robust_ref_rc stdout [$robust_ref_out]"
    echo "  - got exit $rc stdout [$out]"
    fail=$((fail + 1))
  fi
}

if robust_scratch="$(mktemp -d)"; then
  # Non-ASCII letters are built from UTF-8 octal escapes so this file stays ASCII.
  nonascii_name="$(printf 'na\303\257ve-\303\274n\303\257')"
  mkdir -p -- "$robust_scratch/dir with space/$nonascii_name"
  cp -- "$robust_input" "$robust_scratch/dir with space/$nonascii_name/in.jsonl"
  out="$(bash "$SCRIPT_UNDER_TEST" "$robust_scratch/dir with space/$nonascii_name/in.jsonl" 2>/dev/null)"
  robust_compare spaced_nonascii_path "$out" "$?"

  mkdir -p -- "$robust_scratch/link"
  cp -- "$robust_input" "$robust_scratch/link/target.jsonl"
  ln -s -- "$robust_scratch/link/target.jsonl" "$robust_scratch/link/link.jsonl"
  out="$(bash "$SCRIPT_UNDER_TEST" "$robust_scratch/link/link.jsonl" 2>/dev/null)"
  robust_compare symlink "$out" "$?"

  mkdir -p -- "$robust_scratch/sub"
  cp -- "$robust_input" "$robust_scratch/in.jsonl"
  out="$(cd -- "$robust_scratch/sub" && bash "$SCRIPT_UNDER_TEST" "$robust_scratch/in.jsonl" 2>/dev/null)"
  robust_compare subfolder_cwd "$out" "$?"

  mkdir -p -- "$robust_scratch/base/sub" "$robust_scratch/decoy/sub"
  cp -- "$robust_input" "$robust_scratch/base/sub/in.jsonl"
  out="$(cd -- "$robust_scratch/base" && export CDPATH="$robust_scratch/decoy" && bash "$SCRIPT_UNDER_TEST" sub/in.jsonl 2>/dev/null)"
  robust_compare exported_cdpath "$out" "$?"

  mkdir -p -- "$robust_scratch/tmp dir"
  out="$(TMPDIR="$robust_scratch/tmp dir" bash "$SCRIPT_UNDER_TEST" "$robust_input" 2>/dev/null)"
  robust_compare spaced_tmpdir "$out" "$?"

  if [[ "$(id -u)" -eq 0 ]]; then
    echo "SKIP: robust_unreadable_file (running as root; chmod 000 is not enforced)"
  else
    mkdir -p -- "$robust_scratch/unreadable"
    cp -- "$robust_input" "$robust_scratch/unreadable/in.jsonl"
    chmod 000 -- "$robust_scratch/unreadable/in.jsonl"
    err="$(bash "$SCRIPT_UNDER_TEST" "$robust_scratch/unreadable/in.jsonl" 2>&1 >/dev/null)"
    rc=$?
    if [[ "$rc" -eq 2 ]] && grep -qF "cannot read transcript file" <<<"$err"; then
      echo "PASS: robust_unreadable_file"
      pass=$((pass + 1))
    else
      echo "FAIL: robust_unreadable_file"
      echo "  - expected exit 2 with 'cannot read transcript file', got exit $rc [$err]"
      fail=$((fail + 1))
    fi
  fi

  # A jq that fails on its Nth call must abort with exit 2, never reach a verdict.
  # The shim counts every jq call in SHIM_COUNT_FILE and exits 5 on call number
  # SHIM_FAIL_AT; an unset or "none" SHIM_COUNT_FILE disables counting and failing.
  real_jq="$(command -v jq)"
  jq_shim_dir="$robust_scratch/jq-shim"
  mkdir -p -- "$jq_shim_dir"
  # The shim body is written literally on purpose; its $ expansions run at shim time.
  # shellcheck disable=SC2016
  printf '%s\n' '#!/usr/bin/env bash' \
    'count_file="${SHIM_COUNT_FILE:-none}"' \
    'fail_at="${SHIM_FAIL_AT:-none}"' \
    'if [[ "$count_file" != none ]]; then' \
    '  n=0' \
    '  if [[ -f "$count_file" ]]; then read -r n <"$count_file"; fi' \
    '  n=$((n + 1))' \
    '  printf "%s\n" "$n" >"$count_file"' \
    '  if [[ "$n" == "$fail_at" ]]; then exit 5; fi' \
    'fi' \
    "exec \"$real_jq\" \"\$@\"" >"$jq_shim_dir/jq"
  chmod +x -- "$jq_shim_dir/jq"

  # robust_jq_check NAME INPUT: run once with the shim counting (SHIM_FAIL_AT=0
  # never matches), take K from the counter, then fail call 1..K in turn.
  robust_jq_check() {
    local name="$1" input="$2"
    local count_file="$robust_scratch/$1.count" err_file="$robust_scratch/$1.stderr"
    local direct_out out rc k n err
    local ok=1 detail="" notes=""
    direct_out="$(bash "$SCRIPT_UNDER_TEST" "$input" 2>/dev/null)"
    rm -f -- "$count_file"
    out="$(PATH="$jq_shim_dir:$PATH" SHIM_COUNT_FILE="$count_file" SHIM_FAIL_AT=0 bash "$SCRIPT_UNDER_TEST" "$input" 2>/dev/null)"
    rc=$?
    k="$(cat -- "$count_file" 2>/dev/null || echo 0)"
    if [[ "$rc" -ne 0 || "$out" != "$direct_out" ]]; then
      ok=0
      detail+=" counting run differs from direct run (exit $rc);"
    fi
    if [[ "$k" -lt 5 ]]; then
      ok=0
      detail+=" jq call count K=$k is below 5;"
    fi
    for ((n = 1; n <= k; n++)); do
      rm -f -- "$count_file"
      out="$(PATH="$jq_shim_dir:$PATH" SHIM_COUNT_FILE="$count_file" SHIM_FAIL_AT="$n" bash "$SCRIPT_UNDER_TEST" "$input" 2>"$err_file")"
      rc=$?
      err="$(cat -- "$err_file")"
      if [[ "$rc" -ne 2 ]] || grep -q '^VERDICT=' <<<"$out"; then
        ok=0
        detail+=" N=$n: exit $rc or VERDICT line present;"
      elif ! grep -qF "internal jq failure" <<<"$err"; then
        notes+="  - note: N=$n stderr differs [$err] (exit 2 and no VERDICT checked only)"$'\n'
      fi
    done
    if [[ "$ok" -eq 1 ]]; then
      echo "PASS: $name (K=$k jq calls, each failed in turn)"
      pass=$((pass + 1))
    else
      echo "FAIL: $name"
      echo "  - failed:$detail"
      fail=$((fail + 1))
    fi
    [[ -z "$notes" ]] || printf '%s' "$notes"
  }

  robust_jq_check robust_jq_failure_antigravity "$FIXTURES_DIR/ag_clean_plain_path/input.jsonl"
  robust_jq_check robust_jq_failure_claude "$FIXTURES_DIR/clean_bootstrap_first/input.jsonl"
else
  echo "FAIL: robust_setup"
  echo "  - mktemp -d failed"
  fail=$((fail + 1))
fi

echo ""
echo "Total: $((pass + fail))  Pass: $pass  Fail: $fail"

if [[ "$fail" -gt 0 ]]; then
  exit 1
fi
exit 0
