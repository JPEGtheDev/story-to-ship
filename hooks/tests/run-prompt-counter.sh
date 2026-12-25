#!/usr/bin/env bash
# Hermetic test runner for the prompt counter in hooks/pre-message-gates.sh:
# every UserPromptSubmit it counts the prompts of a session in
# $STATE_DIR/.prompt-count-<session_id> and, once the count reaches the
# threshold (SKILL_REFRESH_PROMPT_THRESHOLD, default 3), adds this advisory
# to additionalContext:
#   [SKILL-REFRESH: N prompts since last skill load -- reload the skill for your active task before acting.]
#
# It also covers the count-file resets: a main-session Skill call (through
# bootstrap-gate-post.sh) and a main-session SessionStart (through
# session-start.sh) delete the count file, so the next main prompt reads 1,
# while subagent payloads, an invalid session_id, a non-Skill tool and the
# fail-open inputs leave it alone.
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
POST_HOOK="$HOOKS_DIR/bootstrap-gate-post.sh"
START_HOOK="$HOOKS_DIR/session-start.sh"

pass=0
fail=0
skipped=0
CASE_NAME=""
CASE_TMP=""
CASE_REASON=""
CASE_SKIP=""
COPY_DIR=""
COPY_HOOK=""
EXACT_CTX=""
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

# load_exact_ctx FILE: sets EXACT_CTX to the additionalContext bytes, with
# every trailing newline kept (only the newline jq adds is removed).
load_exact_ctx() {
  local out
  out="$(jq -r '.hookSpecificOutput.additionalContext // empty' "$1" 2>/dev/null; printf x)"
  out="${out%x}"
  EXACT_CTX="${out%$'\n'}"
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

no_count_tmp_left() { # no_count_tmp_left LABEL
  if [[ -n "$(find "$CASE_TMP" -name '.prompt-count-*.tmp.*' -print -quit 2>/dev/null)" ]]; then
    note "a .prompt-count-*.tmp.* file was left at $1"
  fi
}

count_is() { # count_is FILE VALUE: the file holds VALUE (trailing newline ignored)
  [[ -f "$1" && "$(cat -- "$1")" == "$2" ]] || note "count file does not hold $2 (path ${1##*/})"
}

# expect_three_prompt_sequence STATE HOOK: prompts 1,2 silent, prompt 3 emits N=3.
expect_three_prompt_sequence() {
  local hook="$2"
  run_prompt "$1" "$JSON_MAIN" "$hook"
  expect_silent "prompt 1"
  run_prompt "$1" "$JSON_MAIN" "$hook"
  expect_silent "prompt 2"
  run_prompt "$1" "$JSON_MAIN" "$hook"
  expect_advisory 3 "prompt 3"
}

# copy_hook_into DIR: copy the hook and its full md into DIR, with an empty
# (0-byte) loaded file, so a silent case is not affected by shipped text.
copy_hook_into() {
  if ! { mkdir -p -- "$1" &&
    cp -- "$HOOK" "$1/pre-message-gates.sh" &&
    cp -- "$MD_FILE" "$1/pre-message-gates.md" &&
    : >"$1/pre-message-gates-loaded.md"; }; then
    note "could not copy the hook into $1"
    return 1
  fi
}

# make_hook_copy: a hook copy under CASE_TMP; sets COPY_DIR and COPY_HOOK.
make_hook_copy() {
  COPY_DIR="$CASE_TMP/hook-copy"
  if ! copy_hook_into "$COPY_DIR"; then
    return 1
  fi
  COPY_HOOK="$COPY_DIR/pre-message-gates.sh"
}

# ---- counting -------------------------------------------------------------

case_counting() {
  begin_case "counting: prompts 1 and 2 silent, prompt 3 emits N=3, prompt 4 emits N=4, file holds 4"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  make_hook_copy
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"; expect_silent "prompt 1"
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"; expect_silent "prompt 2"
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"; expect_advisory 3 "prompt 3"
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"; expect_advisory 4 "prompt 4"
  count_is "$state/.prompt-count-sess-1" 4
  end_case
}

case_threshold_5() {
  begin_case "threshold 5: silent at prompts 1-4, emits N=5 at prompt 5"
  local state="$CASE_TMP/state" n
  mkdir -p -- "$state"
  make_hook_copy
  export SKILL_REFRESH_PROMPT_THRESHOLD=5
  for n in 1 2 3 4; do
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_silent "prompt $n"
  done
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"; expect_advisory 5 "prompt 5"
  end_case
}

# case_bad_threshold VALUE LABEL: an unusable threshold acts as 3.
case_bad_threshold() {
  begin_case "threshold $2 acts as 3: silent at 2, emits N=3 at prompt 3"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  make_hook_copy
  export SKILL_REFRESH_PROMPT_THRESHOLD="$1"
  expect_three_prompt_sequence "$state" "$COPY_HOOK"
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
  make_hook_copy
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  if [[ "$2" -ge 3 ]]; then
    expect_advisory "$2" "prompt"
  else
    expect_silent "prompt"
  fi
  count_is "$file" "$2"
  end_case
}

case_counter_dir() {
  begin_case "counter path that is a directory: exit 0, silent, no tmp file left"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state/.prompt-count-sess-1"
  make_hook_copy
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  expect_silent "prompt 1"
  no_count_tmp_left "prompt 1"
  end_case
}

case_subagent() {
  begin_case "subagent payload (agent_id ag-9) leaves count at 2 and prints nothing; next main prompt emits N=3"
  local state="$CASE_TMP/state" file
  mkdir -p -- "$state"
  file="$state/.prompt-count-sess-1"
  printf '2\n' >"$file"
  make_hook_copy
  run_prompt "$state" "$JSON_SUB" "$COPY_HOOK"
  expect_silent "subagent prompt"
  count_is "$file" 2
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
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

# case_rejected_stdin LABEL PAYLOAD: multi-object or non-object JSON stdin ->
# exit 0, full bootstrap gate text, no SKILL-REFRESH line, no count file
# created or existing count file modified.
case_rejected_stdin() {
  begin_case "$1"
  local state="$CASE_TMP/state" existing
  mkdir -p -- "$state"
  run_prompt "$state" "$2"
  expect_full "prompt (fresh state)"
  no_refresh_line "prompt (fresh state)"
  no_count_file_created
  existing="$state/.prompt-count-s1"
  printf '2\n' >"$existing"
  run_prompt "$state" "$2"
  expect_full "prompt (existing count)"
  no_refresh_line "prompt (existing count)"
  count_is "$existing" 2
  if [[ -n "$(find "$state" -name '.prompt-count-*' ! -name '.prompt-count-s1' -print -quit 2>/dev/null)" ]]; then
    note "unexpected .prompt-count-* file created alongside existing count"
  fi
  end_case
}

# ---- counter file contents -----------------------------------------------

# case_counter_nul: a count file holding 3, a NUL byte and a newline is read
# as 3: the prompt exits 0, leaves stderr empty, emits N=4 and the file holds 4.
case_counter_nul() {
  begin_case "counter file '3' plus NUL byte and newline: exit 0, empty stderr, prompt emits N=4, file holds 4"
  local state="$CASE_TMP/state" file
  mkdir -p -- "$state"
  file="$state/.prompt-count-sess-1"
  printf '3\0\n' >"$file"
  make_hook_copy
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  expect_advisory 4 "prompt"
  if [[ -s "$CASE_TMP/stderr" ]]; then
    note "stderr not empty at prompt: [$(head -c 160 "$CASE_TMP/stderr")]"
  fi
  count_is "$file" 4
  end_case
}

# find_utf8_locale: sets UTF8_LOCALE to the first installed UTF-8 locale, or to
# empty when none is installed.
find_utf8_locale() {
  UTF8_LOCALE="$(locale -a 2>/dev/null | grep -iE '^[a-z][a-z]_[A-Z][A-Z]\.utf-?8$' | head -n 1)"
}

# case_utf8_digit_counter: a count file holding a superscript two (bytes C2 B2)
# under a UTF-8 locale is not a count: the prompt exits 0, stays silent, leaves
# stderr empty and the file holds 1.
case_utf8_digit_counter() {
  begin_case "counter file with superscript two under a UTF-8 locale: exit 0, silent, empty stderr, file holds 1"
  find_utf8_locale
  if [[ -z "$UTF8_LOCALE" ]]; then
    CASE_SKIP="no installed UTF-8 locale"
  else
    local state="$CASE_TMP/state" file
    mkdir -p -- "$state"
    file="$state/.prompt-count-sess-1"
    printf '%s' $'\302\262' >"$file"
    make_hook_copy
    printf '%s' "$JSON_MAIN" | LC_ALL="$UTF8_LOCALE" BOOTSTRAP_GATE_STATE_DIR="$state" bash "$COPY_HOOK" \
      >"$CASE_TMP/stdout" 2>"$CASE_TMP/stderr"
    RUN_EXIT=$?
    expect_silent "prompt"
    if [[ -s "$CASE_TMP/stderr" ]]; then
      note "stderr not empty at prompt: [$(head -c 160 "$CASE_TMP/stderr")]"
    fi
    count_is "$file" 1
  fi
  end_case
}

# case_utf8_digit_threshold: a threshold of 1 plus a superscript two under a
# UTF-8 locale is unusable and acts as 3: a count file holding 5 emits N=6,
# stderr stays empty.
case_utf8_digit_threshold() {
  begin_case "threshold 1 plus superscript two under a UTF-8 locale acts as 3: count 5 emits N=6, empty stderr"
  find_utf8_locale
  if [[ -z "$UTF8_LOCALE" ]]; then
    CASE_SKIP="no installed UTF-8 locale"
  else
    local state="$CASE_TMP/state" file
    mkdir -p -- "$state"
    file="$state/.prompt-count-sess-1"
    printf '5\n' >"$file"
    make_hook_copy
    export SKILL_REFRESH_PROMPT_THRESHOLD=$'1\302\262'
    printf '%s' "$JSON_MAIN" | LC_ALL="$UTF8_LOCALE" BOOTSTRAP_GATE_STATE_DIR="$state" bash "$COPY_HOOK" \
      >"$CASE_TMP/stdout" 2>"$CASE_TMP/stderr"
    RUN_EXIT=$?
    expect_advisory 6 "prompt"
    if [[ -s "$CASE_TMP/stderr" ]]; then
      note "stderr not empty at prompt: [$(head -c 160 "$CASE_TMP/stderr")]"
    fi
    count_is "$file" 6
  fi
  end_case
}

# case_readonly OLD_COUNT LABEL: read-only state dir, silent, no stderr, no tmp file left.
case_readonly() {
  begin_case "$2"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  if [[ -n "$1" ]]; then
    printf '%s\n' "$1" >"$state/.prompt-count-sess-1"
  fi
  chmod 555 -- "$state"
  if [[ "$(id -u)" -eq 0 || -w "$state" ]]; then
    CASE_SKIP="running as root"
  else
    make_hook_copy
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_silent "prompt"
    if [[ -s "$CASE_TMP/stderr" ]]; then
      note "stderr not empty at prompt: [$(head -c 160 "$CASE_TMP/stderr")]"
    fi
    if [[ -n "$(find "$state" -name '*tmp*' -print -quit 2>/dev/null)" ]]; then
      note "a tmp file was left behind in the state dir"
    fi
  fi
  chmod 755 -- "$state"
  end_case
}

case_rename_fail() {
  begin_case "count path is a non-empty directory: no write is attempted, exit 0, silent, no tmp file left"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state/.prompt-count-sess-1/x"
  make_hook_copy
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  expect_silent "prompt"
  if [[ -n "$(find "$state" -name '*tmp*' -print -quit 2>/dev/null)" ]]; then
    note "a tmp file was left behind in the state dir"
  fi
  end_case
}

# case_mv_fail: a shim mv (first on PATH) exits 1 after the tmp file is
# written; the count stays at 2 (a success would emit N=3) and the tmp file
# is removed.
case_mv_fail() {
  begin_case "mv failure: count file holds 2, mv exits 1 -> exit 0, silent, count stays 2, no .prompt-count-*.tmp.* left"
  local state="$CASE_TMP/state" shim="$CASE_TMP/shim" file
  mkdir -p -- "$state" "$shim"
  file="$state/.prompt-count-sess-1"
  printf '2\n' >"$file"
  printf '#!/bin/sh\nexit 1\n' >"$shim/mv"
  chmod 755 -- "$shim/mv"
  make_hook_copy
  printf '%s' "$JSON_MAIN" | PATH="$shim:$PATH" BOOTSTRAP_GATE_STATE_DIR="$state" bash "$COPY_HOOK" \
    >"$CASE_TMP/stdout" 2>"$CASE_TMP/stderr"
  RUN_EXIT=$?
  expect_silent "prompt"
  count_is "$file" 2
  no_count_tmp_left "prompt"
  end_case
}

# ---- loaded-file variants -------------------------------------------------

case_loaded_one_line() {
  begin_case "loaded file one line, no final newline: below threshold exactly that line; at threshold that line, a newline, then the advisory"
  local state="$CASE_TMP/state"
  mkdir -p -- "$state"
  if make_hook_copy; then
    printf 'Reload skills on a new todo.' >"$COPY_DIR/pre-message-gates-loaded.md"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 1"
    load_exact_ctx "$CASE_TMP/stdout"
    [[ "$EXACT_CTX" == "Reload skills on a new todo." ]] || note "prompt 1: expected the one line, got [${EXACT_CTX:0:120}]"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 2"
    load_exact_ctx "$CASE_TMP/stdout"
    [[ "$EXACT_CTX" == "Reload skills on a new todo." ]] || note "prompt 2: expected the one line, got [${EXACT_CTX:0:120}]"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 3"
    load_exact_ctx "$CASE_TMP/stdout"
    [[ "$EXACT_CTX" == "Reload skills on a new todo."$'\n'"$(advisory 3)" ]] || note "prompt 3: expected the line, a newline, then the advisory N=3, got [${EXACT_CTX:0:160}]"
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
    expect_exit0 "prompt 3"
    load_exact_ctx "$CASE_TMP/stdout"
    [[ "$EXACT_CTX" == "$(advisory 3)" ]] || note "prompt 3: expected only the SKILL-REFRESH N=3 line, got [${EXACT_CTX:0:160}]"
  fi
  end_case
}

case_loaded_missing() {
  begin_case "loaded file missing: full text below threshold; at threshold full text, a newline if it lacks one, then the advisory"
  local state="$CASE_TMP/state" full
  mkdir -p -- "$state"
  if make_hook_copy; then
    rm -f -- "$COPY_DIR/pre-message-gates-loaded.md"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_full "prompt 1"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_full "prompt 2"
    run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
    expect_exit0 "prompt 3"
    full="$(cat -- "$MD_FILE"; printf x)"
    full="${full%x}"
    if [[ "$full" != *$'\n' ]]; then
      full+=$'\n'
    fi
    load_exact_ctx "$CASE_TMP/stdout"
    [[ "$EXACT_CTX" == "$full$(advisory 3)" ]] || note "prompt 3: expected full text, newline if needed, then advisory N=3, got [${EXACT_CTX:0:120}]"
  fi
  end_case
}

# ---- python3 missing ------------------------------------------------------

case_no_python3() {
  begin_case "python3 missing (jq present): exit 0, emits SKILL-REFRESH N=3, no python3 ERROR line"
  local bin="$CASE_TMP/bin" state="$CASE_TMP/state" tool p
  mkdir -p -- "$bin" "$state"
  printf '2\n' >"$state/.prompt-count-sess-1"
  make_hook_copy
  for tool in bash jq grep timeout cat dirname mv rm mkdir chmod cp sed tr head tail cut wc id ls mktemp date sort basename stat; do
    p="$(command -v "$tool")" || continue
    ln -s -- "$p" "$bin/$tool"
  done
  if [[ -n "$(PATH="$bin" command -v python3)" ]]; then
    CASE_SKIP="python3 cannot be hidden from PATH on this machine"
  else
    printf '%s' "$JSON_MAIN" | PATH="$bin" BOOTSTRAP_GATE_STATE_DIR="$state" "$BASH_BIN" "$COPY_HOOK" \
      >"$CASE_TMP/stdout" 2>"$CASE_TMP/stderr"
    RUN_EXIT=$?
    expect_advisory 3 "prompt"
    if grep -qF "$NO_PYTHON_LINE" "$CASE_TMP/stdout"; then
      note "unexpected python3 ERROR line when jq is present"
    fi
  fi
  end_case
}

case_no_jq_no_python3() {
  begin_case "both jq and python3 missing: exit 0, the existing ERROR output, no SKILL-REFRESH line"
  local bin="$CASE_TMP/bin" state="$CASE_TMP/state" tool p
  mkdir -p -- "$bin" "$state"
  printf '2\n' >"$state/.prompt-count-sess-1"
  for tool in bash grep timeout cat dirname mv rm mkdir chmod cp sed tr head tail cut wc id ls mktemp date sort basename stat; do
    p="$(command -v "$tool")" || continue
    ln -s -- "$p" "$bin/$tool"
  done
  if [[ -n "$(PATH="$bin" command -v jq)" || -n "$(PATH="$bin" command -v python3)" ]]; then
    CASE_SKIP="jq or python3 cannot be hidden from PATH on this machine"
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
  old="$PWD"
  root="$CASE_TMP/copy"
  mkdir -p -- "$CASE_TMP/cd/$hdir_name" "$state"
  if copy_hook_into "$root/$hdir_name"; then
    export CDPATH="$CASE_TMP/cd"
    cd -- "$root" || note "could not cd to $root"
    expect_three_prompt_sequence "$state" "$hdir_name/pre-message-gates.sh"
    cd -- "$old" || note "could not cd back to $old"
  fi
  end_case
}

case_harness_relative_cwd() {
  begin_case "harness: cwd is hooks/tests and the hook is given as a relative path"
  local old state="$CASE_TMP/state"
  old="$PWD"
  mkdir -p -- "$state" "$CASE_TMP/rel/hooks/tests"
  if copy_hook_into "$CASE_TMP/rel/hooks"; then
    cd -- "$CASE_TMP/rel/hooks/tests" || note "could not cd to hooks/tests"
    expect_three_prompt_sequence "$state" "../pre-message-gates.sh"
    cd -- "$old" || note "could not cd back to $old"
  fi
  end_case
}

case_harness_space_nonascii() {
  begin_case "harness: state dir path with spaces and a non-ASCII letter"
  local na=$'\xc3\xa9' state
  state="$CASE_TMP/sta te-$na"
  mkdir -p -- "$state"
  make_hook_copy
  expect_three_prompt_sequence "$state" "$COPY_HOOK"
  end_case
}

case_harness_symlink_state() {
  begin_case "harness: state dir reached through a symlink"
  local real="$CASE_TMP/real" link="$CASE_TMP/link"
  mkdir -p -- "$real"
  ln -s -- "$real" "$link"
  make_hook_copy
  expect_three_prompt_sequence "$link" "$COPY_HOOK"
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
  make_hook_copy
  export TMPDIR="$tdir"
  expect_three_prompt_sequence "$tdir/state" "$COPY_HOOK"
  if [[ "$saved_set" -eq 1 ]]; then
    export TMPDIR="$saved"
  else
    unset TMPDIR
  fi
  end_case
}

# ---- count-file resets ----------------------------------------------------

# skill_payload NAME: a main-session Skill call payload naming NAME.
skill_payload() {
  jq -cn --arg s "$1" '{session_id: "sess-1", tool_name: "Skill", tool_input: {skill: $s}}'
}

# case_skill_reset NAME: a main-session Skill(NAME) call deletes a count file
# holding 3; the next main prompt reads 1 and the file holds 1.
case_skill_reset() {
  begin_case "skill reset: Skill(\"$1\") deletes a count file holding 3; next main prompt reads 1, silent, file holds 1"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$state"
  printf '3\n' >"$file"
  make_hook_copy
  run_prompt "$state" "$(skill_payload "$1")" "$POST_HOOK"
  if [[ -e "$file" ]]; then
    note "count file still present after the skill call"
  fi
  expect_exit0 "skill call"
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  expect_silent "prompt 1"
  count_is "$file" 1
  end_case
}

# case_skill_reset_after_three: three main prompts hold the count at 3; the
# honesty Skill call deletes it; the next main prompt reads 1.
case_skill_reset_after_three() {
  begin_case "skill reset after three prompts: count file holds 3, Skill(honesty) deletes it, next prompt reads 1"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$state"
  make_hook_copy
  expect_three_prompt_sequence "$state" "$COPY_HOOK"
  count_is "$file" 3
  run_prompt "$state" "$(skill_payload honesty)" "$POST_HOOK"
  if [[ -e "$file" ]]; then
    note "count file still present after the skill call"
  fi
  expect_exit0 "skill call"
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  expect_silent "prompt 1"
  count_is "$file" 1
  end_case
}

case_skill_other_tool() {
  begin_case "non-Skill tool (Bash) with session sess-1: count file holding 3 is not deleted"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$state"
  printf '3\n' >"$file"
  run_prompt "$state" '{"session_id":"sess-1","tool_name":"Bash","tool_input":{"command":"ls"}}' "$POST_HOOK"
  count_is "$file" 3
  expect_silent "bash call"
  end_case
}

case_skill_subagent() {
  begin_case "subagent Skill(honesty) (agent_id ag-9) with count file holding 3: file is not deleted"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$state"
  printf '3\n' >"$file"
  run_prompt "$state" '{"session_id":"sess-1","agent_id":"ag-9","tool_name":"Skill","tool_input":{"skill":"honesty"}}' "$POST_HOOK"
  count_is "$file" 3
  expect_silent "subagent skill call"
  end_case
}

case_skill_invalid_session() {
  begin_case "session_id a/b with Skill(honesty): nothing deleted; sess-1 count file, the state/.prompt-count-a/b file and an outside sibling all remain"
  local state="$CASE_TMP/state" outside="$CASE_TMP/outside"
  local file="$CASE_TMP/state/.prompt-count-sess-1" sibling="$CASE_TMP/outside/.prompt-count-x"
  local traversed="$CASE_TMP/state/.prompt-count-a/b"
  mkdir -p -- "$state" "$outside" "$CASE_TMP/state/.prompt-count-a"
  printf '3\n' >"$file"
  printf '5\n' >"$sibling"
  printf '5\n' >"$traversed"
  run_prompt "$state" '{"session_id":"a/b","tool_name":"Skill","tool_input":{"skill":"honesty"}}' "$POST_HOOK"
  count_is "$file" 3
  count_is "$sibling" 5
  count_is "$traversed" 5
  expect_silent "invalid-session skill call"
  end_case
}

# case_session_start_reset LABEL PAYLOAD: a main-session SessionStart deletes a
# count file holding 3 before the next prompt, which then reads 1.
case_session_start_reset() {
  begin_case "session start ($1): start hook deletes a count file holding 3 before the next prompt, which reads 1"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$state"
  printf '3\n' >"$file"
  make_hook_copy
  run_prompt "$state" "$2" "$START_HOOK"
  if [[ -e "$file" ]]; then
    note "count file still present after the session-start hook"
  fi
  expect_exit0 "session-start hook"
  if [[ ! -e "$state/.bootstrap-pending-sess-1" ]]; then
    note "session-start hook did not stamp .bootstrap-pending-sess-1"
  fi
  rm -f -- "$state/.bootstrap-pending-sess-1"
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  expect_silent "prompt 1"
  count_is "$file" 1
  end_case
}

# case_session_start_invalid: a SessionStart whose session_id is "a/b" leaves
# both the state/.prompt-count-a/b file and the sess-1 count file unchanged.
case_session_start_invalid() {
  begin_case "session start with session_id a/b: start hook leaves state/.prompt-count-a/b (5) and sess-1 count file (3) unchanged, exit 0"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  local traversed="$CASE_TMP/state/.prompt-count-a/b"
  mkdir -p -- "$state" "$CASE_TMP/state/.prompt-count-a"
  printf '3\n' >"$file"
  printf '5\n' >"$traversed"
  run_prompt "$state" '{"session_id":"a/b","source":"startup"}' "$START_HOOK"
  expect_exit0 "session start a/b"
  count_is "$file" 3
  count_is "$traversed" 5
  end_case
}

case_subagent_isolation() {
  begin_case "subagent isolation: ag-9 start, Skill and prompt leave a count file holding 2; main prompt then emits N=3"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$state"
  printf '2\n' >"$file"
  make_hook_copy
  run_prompt "$state" '{"session_id":"sess-1","agent_id":"ag-9","source":"startup"}' "$START_HOOK"
  count_is "$file" 2
  run_prompt "$state" '{"session_id":"sess-1","agent_id":"ag-9","tool_name":"Skill","tool_input":{"skill":"honesty"}}' "$POST_HOOK"
  count_is "$file" 2
  run_prompt "$state" "$JSON_SUB" "$COPY_HOOK"
  count_is "$file" 2
  expect_silent "subagent prompt"
  run_prompt "$state" "$JSON_MAIN" "$COPY_HOOK"
  expect_advisory 3 "main prompt"
  end_case
}

case_fail_open_absent() {
  begin_case "fail open: state dir absent -> Skill and start hooks exit 0, no count file created"
  local state="$CASE_TMP/absent"
  run_prompt "$state" "$(skill_payload honesty)" "$POST_HOOK"
  expect_silent "skill call"
  no_count_file_created
  run_prompt "$state" '{"session_id":"sess-1","source":"startup"}' "$START_HOOK"
  expect_exit0 "session start"
  no_count_file_created
  end_case
}

case_fail_open_dir() {
  begin_case "fail open: count file path is a directory -> Skill and start hooks exit 0, directory kept"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$file"
  run_prompt "$state" "$(skill_payload honesty)" "$POST_HOOK"
  expect_silent "skill call"
  run_prompt "$state" '{"session_id":"sess-1","source":"startup"}' "$START_HOOK"
  expect_exit0 "session start"
  if [[ ! -d "$file" ]]; then
    note "count-file directory was removed"
  fi
  end_case
}

case_fail_open_stdin() {
  begin_case "fail open: malformed stdin 'not json' to the Skill and start hooks -> exit 0, count file holding 3 unchanged"
  local state="$CASE_TMP/state" file="$CASE_TMP/state/.prompt-count-sess-1"
  mkdir -p -- "$state"
  printf '3\n' >"$file"
  run_prompt "$state" "not json" "$POST_HOOK"
  expect_silent "skill call"
  count_is "$file" 3
  run_prompt "$state" "not json" "$START_HOOK"
  expect_exit0 "session start"
  count_is "$file" 3
  end_case
}

# ---- run every case -------------------------------------------------------

case_counter_read "x7" 1 "counter file x7 restarts: prompt reads 1, silent, file holds 1"
case_counter_read "" 1 "counter file empty restarts: prompt reads 1, silent, file holds 1"
case_counter_read "-1" 1 "counter file -1 restarts: prompt reads 1, silent, file holds 1"
case_counter_read " 3" 1 "counter file ' 3' restarts: prompt reads 1, silent, file holds 1"
case_counter_read "3 " 1 "counter file '3 ' restarts: prompt reads 1, silent, file holds 1"
case_counter_read $'3\n' 4 "counter file '3' plus newline counts as 3: prompt emits N=4"
case_counter_read $'3\nfoo' 4 "counter file '3' plus newline plus text counts as 3: prompt emits N=4"
case_counter_read "03" 4 "counter file 03 counts as 3: prompt emits N=4"
case_counter_read "08" 9 "counter file 08 counts as 8: prompt emits N=9"
case_counter_read "09" 10 "counter file 09 counts as 9: prompt emits N=10"
case_counter_read "007" 8 "counter file 007 counts as 7: prompt emits N=8"
case_counter_read "123456789012" 1 "counter file 12-digit number counts as 0: prompt reads 1, silent"
case_counter_nul
case_utf8_digit_counter
case_utf8_digit_threshold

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
case_rejected_stdin "multi-object JSON stream (two sessions): exit 0, full text, no count file created/modified" '{"session_id":"s1"}{"session_id":"s2"}'
case_rejected_stdin "multi-object JSON stream (session then agent_id): exit 0, full text, no count file created/modified" '{"session_id":"s1"}{"agent_id":"sub1"}'
case_rejected_stdin "multi-object JSON stream (subagent then trailing object): exit 0, full text, no count file created/modified" '{"session_id":"s1","agent_id":"sub1"}{"foo":1}'
case_rejected_stdin "non-object JSON array: exit 0, full text, no count file created/modified" '[{"session_id":"s1"}]'
case_readonly "" "read-only state dir (no old count file): exit 0, silent, no tmp file left"
case_readonly "2" "read-only state dir (old count file 2): exit 0, silent, no tmp file left"
case_rename_fail
case_mv_fail
case_loaded_one_line
case_loaded_whitespace
case_loaded_missing
case_no_python3
case_no_jq_no_python3
case_harness_cdpath
case_harness_relative_cwd
case_harness_space_nonascii
case_harness_symlink_state
case_harness_tmpdir_space

case_skill_reset honesty
case_skill_reset session-bootstrap
case_skill_reset some-unmapped-skill
case_skill_reset ""
case_skill_reset story-to-ship:honesty
case_skill_reset "a/b"
case_skill_reset_after_three
case_skill_other_tool
case_skill_subagent
case_skill_invalid_session
case_session_start_reset "source startup" '{"session_id":"sess-1","source":"startup"}'
case_session_start_reset "source resume" '{"session_id":"sess-1","source":"resume"}'
case_session_start_reset "source compact" '{"session_id":"sess-1","source":"compact"}'
case_session_start_reset "source clear" '{"session_id":"sess-1","source":"clear"}'
case_session_start_reset "no source key" '{"session_id":"sess-1"}'
case_session_start_invalid
case_subagent_isolation
case_fail_open_absent
case_fail_open_dir
case_fail_open_stdin

echo ""
echo "Total: $((pass + fail + skipped))  Pass: $pass  Fail: $fail  Skip: $skipped"

if [[ "$fail" -gt 0 || $((pass + fail)) -eq 0 ]]; then
  exit 1
fi
exit 0
