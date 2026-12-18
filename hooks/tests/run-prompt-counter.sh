#!/usr/bin/env bash
# Hermetic test runner for the prompt counter in hooks/pre-message-gates.sh:
# every UserPromptSubmit it counts the prompts of a session in
# $STATE_DIR/.prompt-count-<session_id> and, once the count reaches the
# threshold (SKILL_REFRESH_PROMPT_THRESHOLD, default 3), adds this advisory
# to additionalContext:
#   [SKILL-REFRESH: N prompts since last skill load -- reload the skill for your active task before acting.]
#
# Sibling to run-pre-message.sh and run-bootstrap-gate.sh. Each case gets a
# fresh temp dir under ${TMPDIR:-/tmp}, removed at the end of the case, and
# prints "PASS: <name>", "FAIL: <name> -- <reason>" or "SKIP: <name> --
# <reason>". The summary exits 1 if any case failed or if no case passed or
# failed (never a vacuous pass), else 0.

HOOKS_DIR="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
HOOK="$HOOKS_DIR/pre-message-gates.sh"
MD_FILE="$HOOKS_DIR/pre-message-gates.md"
BASH_BIN="$(command -v bash)"
JSON_MAIN='{"session_id":"sess-1"}'
JSON_SUB='{"session_id":"sess-1","agent_id":"ag-9"}'
NO_PYTHON_LINE='[ERROR: python3 not found; hook content unavailable]'

pass=0
fail=0
skipped=0
CASE_NAME=""
CASE_TMP=""
CASE_REASON=""
CASE_SKIP=""
COPY_DIR=""
COPY_HOOK=""
RUN_EXIT=0

# begin_case NAME: fresh temp dir, globals reset, env cleared.
begin_case() {
  CASE_NAME="$1"
  CASE_REASON=""
  CASE_SKIP=""
  unset SKILL_REFRESH_PROMPT_THRESHOLD CLAUDE_PROJECT_DIR CDPATH
  CASE_TMP="$(mktemp -d "${TMPDIR:-/tmp}/prompt-counter-test.XXXXXX")" || {
    echo "FAIL: $1 -- mktemp failed"
    exit 1
  }
}

# end_case: restore permissions, remove the temp dir, print the result.
end_case() {
  chmod -R u+rwx -- "$CASE_TMP" 2>/dev/null
  rm -rf -- "$CASE_TMP"
  if [[ -n "$CASE_SKIP" ]]; then
    echo "SKIP: $CASE_NAME -- $CASE_SKIP"
    skipped=$((skipped + 1))
  elif [[ -z "$CASE_REASON" ]]; then
    echo "PASS: $CASE_NAME"
    pass=$((pass + 1))
  else
    echo "FAIL: $CASE_NAME -- $CASE_REASON"
    fail=$((fail + 1))
  fi
}

# note REASON: record the first failure reason of the case.
note() {
  local msg="$*"
  if [[ -z "$CASE_REASON" ]]; then
    CASE_REASON="${msg//$'\n'/ }"
  fi
}

# advisory N: the exact advisory line for count N.
advisory() {
  printf '[SKILL-REFRESH: %s prompts since last skill load -- reload the skill for your active task before acting.]' "$1"
}

# ctx_of FILE: additionalContext of a hook's JSON output (empty if none).
ctx_of() {
  jq -r '.hookSpecificOutput.additionalContext // empty' "$1" 2>/dev/null
}

# run_prompt STATE_DIR JSON [HOOK]: pipe JSON into the hook; sets RUN_EXIT,
# stdout goes to $CASE_TMP/stdout.
run_prompt() {
  printf '%s' "$2" | BOOTSTRAP_GATE_STATE_DIR="$1" bash "${3:-$HOOK}" \
    >"$CASE_TMP/stdout" 2>"$CASE_TMP/stderr"
  RUN_EXIT=$?
}

expect_exit0() {
  if [[ "$RUN_EXIT" -ne 0 ]]; then
    note "exit $RUN_EXIT, expected 0 at $1"
  fi
}

expect_silent() {
  expect_exit0 "$1"
  if [[ -s "$CASE_TMP/stdout" ]]; then
    note "expected silent output at $1, got [$(head -c 160 "$CASE_TMP/stdout")]"
  fi
}

expect_advisory() { # expect_advisory N LABEL
  local ctx
  expect_exit0 "$2"
  ctx="$(ctx_of "$CASE_TMP/stdout")"
  if [[ "$ctx" != "$(advisory "$1")" ]]; then
    note "expected SKILL-REFRESH N=$1 at $2, got [$ctx]"
  fi
}

# expect_advisory_loose N LABEL: as expect_advisory, but whitespace may lead.
expect_advisory_loose() {
  local ctx
  expect_exit0 "$2"
  ctx="$(ctx_of "$CASE_TMP/stdout")"
  ctx="${ctx#"${ctx%%[![:space:]]*}"}"
  if [[ "$ctx" != "$(advisory "$1")" ]]; then
    note "expected only the SKILL-REFRESH N=$1 line at $2, got [$ctx]"
  fi
}

expect_full() { # expect_full LABEL: additionalContext is the full md text
  local ctx
  expect_exit0 "$1"
  ctx="$(ctx_of "$CASE_TMP/stdout")"
  if [[ "$ctx" != "$(cat -- "$MD_FILE")" ]]; then
    note "expected full pre-message-gates.md text at $1, got [${ctx:0:120}]"
  fi
}

no_refresh_line() { # no_refresh_line LABEL
  if grep -q 'SKILL-REFRESH' "$CASE_TMP/stdout"; then
    note "unexpected SKILL-REFRESH line at $1"
  fi
}

no_count_file_created() {
  if [[ -n "$(find "$CASE_TMP" -name '.prompt-count-*' -print -quit 2>/dev/null)" ]]; then
    note "a .prompt-count-* file was created"
  fi
}

count_is() { # count_is FILE VALUE: the file holds VALUE (trailing newline ignored)
  [[ -f "$1" && "$(cat -- "$1")" == "$2" ]] || note "count file does not hold $2 (path ${1##*/})"
}

# expect_three_prompt_sequence STATE [HOOK]: prompts 1,2 silent, prompt 3 emits N=3.
expect_three_prompt_sequence() {
  local hook="${2:-$HOOK}"
  run_prompt "$1" "$JSON_MAIN" "$hook"
  expect_silent "prompt 1"
  run_prompt "$1" "$JSON_MAIN" "$hook"
  expect_silent "prompt 2"
  run_prompt "$1" "$JSON_MAIN" "$hook"
  expect_advisory 3 "prompt 3"
}

# make_hook_copy: copy the hook and its full md into COPY_DIR.
make_hook_copy() {
  COPY_DIR="$CASE_TMP/hook-copy"
  if ! { mkdir -p -- "$COPY_DIR" &&
    cp -- "$HOOK" "$COPY_DIR/pre-message-gates.sh" &&
    cp -- "$MD_FILE" "$COPY_DIR/pre-message-gates.md"; }; then
    note "could not copy the hook into $COPY_DIR"
    return 1
  fi
  COPY_HOOK="$COPY_DIR/pre-message-gates.sh"
}

# ---- counting -------------------------------------------------------------

case_counting() {
  begin_case "counting: prompts 1 and 2 silent, prompt 3 emits N=3, prompt 4 emits N=4, file holds 4"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  run_prompt "$state" "$JSON_MAIN"; expect_silent "prompt 1"
  run_prompt "$state" "$JSON_MAIN"; expect_silent "prompt 2"
  run_prompt "$state" "$JSON_MAIN"; expect_advisory 3 "prompt 3"
  run_prompt "$state" "$JSON_MAIN"; expect_advisory 4 "prompt 4"
  count_is "$state/.prompt-count-sess-1" 4
  end_case
}

case_threshold_5() {
  begin_case "threshold 5: silent at prompts 1-4, emits N=5 at prompt 5"
  local state="$CASE_TMP/state" n
  mkdir -p -- "$state"
  export SKILL_REFRESH_PROMPT_THRESHOLD=5
  for n in 1 2 3 4; do
    run_prompt "$state" "$JSON_MAIN"
    expect_silent "prompt $n"
  done
  run_prompt "$state" "$JSON_MAIN"; expect_advisory 5 "prompt 5"
  end_case
}

# case_bad_threshold VALUE LABEL: an unusable threshold acts as 3.
case_bad_threshold() {
  begin_case "threshold $2 acts as 3: silent at 2, emits N=3 at prompt 3"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  export SKILL_REFRESH_PROMPT_THRESHOLD="$1"
  expect_three_prompt_sequence "$state"
  end_case
}

# case_counter_read CONTENT NEW_N LABEL: a count file holding CONTENT is read
# as described; the prompt leaves the count at NEW_N (below 3 means silent).
case_counter_read() {
  begin_case "$3"
  local state="$CASE_TMP/state" file
  mkdir -p -- "$state"
  file="$state/.prompt-count-sess-1"
  printf '%s' "$1" >"$file"
  run_prompt "$state" "$JSON_MAIN"
  if [[ "$2" -ge 3 ]]; then
    expect_advisory "$2" "prompt"
  else
    expect_silent "prompt"
  fi
  count_is "$file" "$2"
  end_case
}

case_counter_dir() {
  begin_case "counter path that is a directory: exit 0, no crash"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state/.prompt-count-sess-1"
  run_prompt "$state" "$JSON_MAIN"
  expect_exit0 "prompt 1"
  end_case
}

case_subagent() {
  begin_case "subagent payload (agent_id ag-9) leaves count at 2 and prints nothing; next main prompt emits N=3"
  local state="$CASE_TMP/state" file
  mkdir -p -- "$state"
  file="$state/.prompt-count-sess-1"
  printf '2\n' >"$file"
  run_prompt "$state" "$JSON_SUB"
  expect_silent "subagent prompt"
  count_is "$file" 2
  run_prompt "$state" "$JSON_MAIN"
  expect_advisory 3 "main prompt"
  end_case
}

case_pending_flag() {
  begin_case "pending flag: no counting, full text, no SKILL-REFRESH, count file stays 9"
  local state="$CASE_TMP/state" file
  mkdir -p -- "$state"
  file="$state/.prompt-count-sess-1"
  : >"$state/.bootstrap-pending-sess-1"
  printf '9\n' >"$file"
  run_prompt "$state" "$JSON_MAIN"
  expect_full "pending prompt"
  no_refresh_line "pending prompt"
  count_is "$file" 9
  end_case
}

case_state_dir_missing() {
  begin_case "state dir missing: exit 0, full text, no SKILL-REFRESH, no count file created"
  local state="$CASE_TMP/absent"
  run_prompt "$state" "$JSON_MAIN"
  expect_full "prompt 1"
  no_refresh_line "prompt 1"
  no_count_file_created
  end_case
}

case_invalid_session() {
  begin_case "invalid session_id a/b: exit 0, full text, no count file"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  run_prompt "$state" '{"session_id":"a/b"}'
  expect_full "prompt"
  no_refresh_line "prompt"
  no_count_file_created
  end_case
}

# case_bad_stdin LABEL PAYLOAD: malformed or empty stdin.
case_bad_stdin() {
  begin_case "$1"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  run_prompt "$state" "$2"
  expect_exit0 "prompt"
  no_refresh_line "prompt"
  no_count_file_created
  end_case
}

# ---- counter file contents -----------------------------------------------

# case_readonly OLD_COUNT LABEL: read-only state dir, silent, no tmp left.
case_readonly() {
  begin_case "$2"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  if [[ -n "$1" ]]; then
    printf '2\n' >"$state/.prompt-count-sess-1"
  fi
  chmod 555 -- "$state"
  if [[ "$(id -u)" -eq 0 || -w "$state" ]]; then
    CASE_SKIP="running as root"
  else
    run_prompt "$state" "$JSON_MAIN"
    expect_silent "prompt"
    if [[ -n "$(find "$state" -name '*tmp*' -print -quit 2>/dev/null)" ]]; then
      note "a tmp file was left behind in the state dir"
    fi
  fi
  chmod 755 -- "$state"
  end_case
}

case_rename_fail() {
  begin_case "rename failure: count path is a non-empty directory -> exit 0, silent, no tmp file left"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state/.prompt-count-sess-1/x"
  run_prompt "$state" "$JSON_MAIN"
  expect_silent "prompt"
  if [[ -n "$(find "$state" -name '*tmp*' -print -quit 2>/dev/null)" ]]; then
    note "a tmp file was left behind in the state dir"
  fi
  end_case
}

# ---- loaded-file variants -------------------------------------------------

case_loaded_one_line() {
  begin_case "loaded file one line: below threshold exactly that line; at threshold the line then the advisory"
  local state="$CASE_TMP/state" ctx
  mkdir -p -- "$state"
  if make_hook_copy; then
    printf 'Reload skills on a new todo.\n' >"$COPY_DIR/pre-message-gates-loaded.md"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 1"
    ctx="$(ctx_of "$CASE_TMP/stdout")"
    [[ "$ctx" == "Reload skills on a new todo." ]] || note "prompt 1: expected the one line, got [${ctx:0:120}]"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 2"
    ctx="$(ctx_of "$CASE_TMP/stdout")"
    [[ "$ctx" == "Reload skills on a new todo." ]] || note "prompt 2: expected the one line, got [${ctx:0:120}]"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 3"
    ctx="$(ctx_of "$CASE_TMP/stdout")"
    [[ "$ctx" == "Reload skills on a new todo."*"$(advisory 3)" ]] || note "prompt 3: expected the line then the advisory N=3, got [${ctx:0:160}]"
  fi
  end_case
}

case_loaded_whitespace() {
  begin_case "loaded file whitespace only: below threshold silent; at threshold only the advisory line"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  if make_hook_copy; then
    printf ' \n\t\n\n   \n' >"$COPY_DIR/pre-message-gates-loaded.md"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_silent "prompt 1"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_silent "prompt 2"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_advisory_loose 3 "prompt 3"
  fi
  end_case
}

case_loaded_missing() {
  begin_case "loaded file missing: full text below threshold; at threshold full text then the advisory"
  local state="$CASE_TMP/state" ctx full
  mkdir -p -- "$state"
  if make_hook_copy; then
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_full "prompt 1"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_full "prompt 2"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 3"
    full="$(cat -- "$MD_FILE")"
    ctx="$(ctx_of "$CASE_TMP/stdout")"
    [[ "$ctx" == "$full"*"$(advisory 3)" ]] || note "prompt 3: expected full text then advisory N=3, got [${ctx:0:120}]"
  fi
  end_case
}

# ---- python3 missing ------------------------------------------------------

case_no_python3() {
  begin_case "python3 missing: exit 0, the existing ERROR output, no SKILL-REFRESH line"
  local bin="$CASE_TMP/bin" state="$CASE_TMP/state" tool p
  mkdir -p -- "$bin" "$state"
  printf '2\n' >"$state/.prompt-count-sess-1"
  for tool in bash jq grep timeout cat dirname mv rm mkdir chmod cp sed tr head tail cut wc id ls mktemp date sort basename stat; do
    p="$(command -v "$tool")" || continue
    ln -s -- "$p" "$bin/$tool"
  done
  if [[ -n "$(PATH="$bin" command -v python3)" ]]; then
    CASE_SKIP="python3 cannot be hidden from PATH on this machine"
  else
    printf '%s' "$JSON_MAIN" | PATH="$bin" BOOTSTRAP_GATE_STATE_DIR="$state" "$BASH_BIN" "$HOOK" \
      >"$CASE_TMP/stdout" 2>"$CASE_TMP/stderr"
    RUN_EXIT=$?
    expect_exit0 "prompt"
    if [[ "$(ctx_of "$CASE_TMP/stdout")" != "$NO_PYTHON_LINE" ]]; then
      note "expected the python3 ERROR line, got [$(head -c 160 "$CASE_TMP/stdout")]"
    fi
    no_refresh_line "prompt"
  fi
  end_case
}

# ---- harness variants -----------------------------------------------------

case_harness_cdpath() {
  begin_case "harness: CDPATH holds a folder named like a hook-dir path component"
  local hdir_name root old state="$CASE_TMP/state"
  hdir_name="$(basename -- "$HOOKS_DIR")"
  root="$(dirname -- "$HOOKS_DIR")"
  old="$PWD"
  mkdir -p -- "$CASE_TMP/cd/$hdir_name" "$state"
  export CDPATH="$CASE_TMP/cd"
  cd -- "$root" || note "could not cd to $root"
  expect_three_prompt_sequence "$state" "$hdir_name/pre-message-gates.sh"
  cd -- "$old" || note "could not cd back to $old"
  end_case
}

case_harness_relative_cwd() {
  begin_case "harness: cwd is hooks/tests and the hook is given as a relative path"
  local old state="$CASE_TMP/state"
  old="$PWD"
  mkdir -p -- "$state"
  cd -- "$HOOKS_DIR/tests" || note "could not cd to hooks/tests"
  expect_three_prompt_sequence "$state" "../pre-message-gates.sh"
  cd -- "$old" || note "could not cd back to $old"
  end_case
}

case_harness_space_nonascii() {
  begin_case "harness: state dir path with spaces and a non-ASCII letter"
  local na=$'\xc3\xa9' state
  state="$CASE_TMP/sta te-$na"
  mkdir -p -- "$state"
  expect_three_prompt_sequence "$state"
  end_case
}

case_harness_symlink_state() {
  begin_case "harness: state dir reached through a symlink"
  local real="$CASE_TMP/real" link="$CASE_TMP/link"
  mkdir -p -- "$real"
  ln -s -- "$real" "$link"
  expect_three_prompt_sequence "$link"
  end_case
}

case_harness_tmpdir_space() {
  begin_case "harness: TMPDIR containing a space"
  local saved_set=0 saved="" tdir="$CASE_TMP/t mp"
  if [[ -n "${TMPDIR+x}" ]]; then
    saved_set=1
    saved="$TMPDIR"
  fi
  mkdir -p -- "$tdir/state"
  export TMPDIR="$tdir"
  expect_three_prompt_sequence "$tdir/state"
  if [[ "$saved_set" -eq 1 ]]; then
    export TMPDIR="$saved"
  else
    unset TMPDIR
  fi
  end_case
}

# ---- run every case -------------------------------------------------------

case_counter_read "x7" 1 "counter file x7 restarts: prompt reads 1, silent, file holds 1"
case_counter_read "" 1 "counter file empty restarts: prompt reads 1, silent, file holds 1"
case_counter_read "-1" 1 "counter file -1 restarts: prompt reads 1, silent, file holds 1"
case_counter_read " 3" 1 "counter file ' 3' restarts: prompt reads 1, silent, file holds 1"
case_counter_read "3 " 1 "counter file '3 ' restarts: prompt reads 1, silent, file holds 1"
case_counter_read $'3\n' 4 "counter file '3' plus newline counts as 3: prompt emits N=4"
case_counter_read "03" 4 "counter file 03 counts as 3: prompt emits N=4"
case_counter_read "08" 9 "counter file 08 counts as 8: prompt emits N=9"
case_counter_read "09" 10 "counter file 09 counts as 9: prompt emits N=10"
case_counter_read "007" 8 "counter file 007 counts as 7: prompt emits N=8"
case_counter_read "123456789012" 1 "counter file 12-digit number counts as 0: prompt reads 1, silent"

case_counting
case_threshold_5
case_bad_threshold "abc" "abc"
case_bad_threshold "0" "0"
case_bad_threshold "-1" "-1"
case_bad_threshold "1.5" "1.5"
case_bad_threshold "9223372036854775808" "9223372036854775808"
case_bad_threshold "0003" "0003"
case_bad_threshold "0005" "0005"
case_bad_threshold "" "(empty string)"
case_counter_dir
case_subagent
case_pending_flag
case_state_dir_missing
case_invalid_session
case_bad_stdin "malformed stdin 'not json': exit 0, no SKILL-REFRESH line" "not json"
case_bad_stdin "empty stdin: exit 0, no SKILL-REFRESH line" ""
case_readonly "" "read-only state dir (no old count file): exit 0, silent, no tmp file left"
case_readonly "2" "read-only state dir (old count file 2): exit 0, silent, no tmp file left"
case_rename_fail
case_loaded_one_line
case_loaded_whitespace
case_loaded_missing
case_no_python3
case_harness_cdpath
case_harness_relative_cwd
case_harness_space_nonascii
case_harness_symlink_state
case_harness_tmpdir_space

echo ""
echo "Total: $((pass + fail + skipped))  Pass: $pass  Fail: $fail  Skip: $skipped"

if [[ "$fail" -gt 0 || $((pass + fail)) -eq 0 ]]; then
  exit 1
fi
exit 0
