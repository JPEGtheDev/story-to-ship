#!/usr/bin/env bash
# Hermetic test harness for the bootstrap-gate hook family:
#   hooks/bootstrap-gate-pre.sh   (PreToolUse, matcher *)
#   hooks/bootstrap-gate-post.sh  (PostToolUse, matcher Skill)
#   hooks/session-start.sh        (SessionStart, extended to stamp three
#                                  per-session pending flags: bootstrap,
#                                  honesty, communication -- and, on a
#                                  compact or resume source, to delete
#                                  .reload-fresh-<session_id> and write role
#                                  skills from .skills-loaded-<session_id>
#                                  plus the five action skills to
#                                  .reload-pending-<session_id>; or, on any
#                                  other source, to delete
#                                  .skills-loaded-<session_id>, write the
#                                  five action skills to
#                                  .reload-pending-<session_id>, and create
#                                  .reload-fresh-<session_id>)
#
# Sibling to hooks/tests/run.sh, following the same fixture-dir pattern:
# per-case directories under fixtures-bootstrap-gate/ carry env/input/expected
# files; this runner sources env, pipes input into the right hook, and asserts
# stdout shape, exit code, log-file effects, and flag-file effects.
#
# Case directory contract (all files optional except "hook" and "input"):
#   hook                    - "pre" | "post" | "session-start" (required)
#   env                     - sourced before invocation (e.g. sets
#                             BOOTSTRAP_GATE_MODE). The runner points
#                             BOOTSTRAP_GATE_STATE_DIR at a fresh per-case
#                             temp dir and unsets CLAUDE_PROJECT_DIR before
#                             sourcing it. An env file may unset the first
#                             and set the second to exercise the
#                             $CLAUDE_PROJECT_DIR/.claude state dir real
#                             sessions use. The expect_flag_* and
#                             expect_log_* checks still read the runner's
#                             own state dir, so such a case asserts with
#                             expect_file_exists / expect_file_absent paths
#                             under STATE_DIR_PARENT.
#   input                   - stdin JSON fed to the hook (required)
#   repeat                  - a positive decimal integer with no leading zero,
#                             at most three digits (1 to 999); default 1 when
#                             the file is absent. All whitespace is removed
#                             from the file before the value is checked, so
#                             a file holding "2" newline "3" reads as 23.
#                             The hook is run that many times in a row on the
#                             same state dir and env, inside the same subshell,
#                             and the case keeps the last run's exit code and
#                             stdout. Any other value (empty, 0, text,
#                             negative, 1000 or more) fails the case with a
#                             reason line and the hook is never run.
#   pre_flag_sessions       - newline list of session_ids; a flag file is
#                             created for each BEFORE the hook runs
#   pre_dirs                - newline list of directory path templates;
#                             each is mkdir -p'd BEFORE the hook runs. Used
#                             to stage adversarial fixtures (e.g. an
#                             intermediate directory a hostile session_id's
#                             ".." segments must traverse through). Templates
#                             may use the tokens STATE_DIR and
#                             STATE_DIR_PARENT (see token note below).
#   pre_files               - newline list of file path templates; each is
#                             touched (created empty) BEFORE the hook runs.
#                             Same token support as pre_dirs -- used to plant
#                             a traversal-target "canary" file.
#   expect_exit             - exact exit code (default 0)
#   expect_stdout           - exact-match stdout (used when deterministic,
#                             e.g. empty string for a plain allow)
#   expect_stdout_grep      - newline list; every pattern must appear in stdout
#   expect_stdout_not_grep  - newline list; no pattern may appear in stdout
#   expect_log_lines        - exact required line count in the gate log
#                             (0 means the log file must be absent or empty)
#   expect_log_min_lines    - minimum required line count in the gate log
#   expect_log_grep         - newline list; every pattern must appear
#                             somewhere in the gate log file
#   expect_flag_exists      - newline list of session_ids whose flag file
#                             must exist AFTER the hook runs
#   expect_flag_absent      - newline list of session_ids whose flag file
#                             must NOT exist AFTER the hook runs
#   expect_file_exists      - newline list of file path templates that must
#                             exist AFTER the hook runs. Same token support
#                             as pre_dirs/pre_files -- used to assert a
#                             traversal-target "canary" file survived a hook
#                             invocation that carried a hostile session_id,
#                             or that a flag file the hook must leave in
#                             place survived.
#   expect_file_absent      - newline list of file path templates that must
#                             NOT exist AFTER the hook runs. Same token
#                             support as pre_dirs/pre_files/expect_file_exists.
#                             Uses -e, so anything at the path (a directory
#                             too) counts as present.
#   pre_content/            - directory; every file inside it (including
#                             dotfiles) is copied into the state dir under
#                             its own name BEFORE the hook runs. Used to
#                             plant a state file with real content (e.g.
#                             .skills-loaded-<session_id>), where pre_files'
#                             empty-file semantics aren't enough.
#   expect_content/         - directory; every file inside it (including
#                             dotfiles) is compared byte-for-byte against the
#                             file of the same name in the state dir AFTER
#                             the hook runs. A missing state file or a byte
#                             mismatch fails the case.
#
# State dir layout matches the bootstrap-gate contract: one pending flag per
# session per tracked skill (session-bootstrap, honesty, communication), each
# deleted independently when its own skill loads, plus the gate log, the
# two session-start logs, the loaded-skills list, the reload-pending set, and
# the fresh-session action-gate marker:
#   $BOOTSTRAP_GATE_STATE_DIR/.bootstrap-pending-<session_id>
#   $BOOTSTRAP_GATE_STATE_DIR/.honesty-pending-<session_id>
#   $BOOTSTRAP_GATE_STATE_DIR/.communication-pending-<session_id>
#   $BOOTSTRAP_GATE_STATE_DIR/.bootstrap-gate-log.jsonl
#   $BOOTSTRAP_GATE_STATE_DIR/.session-start-payload-log.jsonl
#   $BOOTSTRAP_GATE_STATE_DIR/.session-start-fingerprint-log.jsonl
#   $BOOTSTRAP_GATE_STATE_DIR/.skills-loaded-<session_id>
#   $BOOTSTRAP_GATE_STATE_DIR/.reload-pending-<session_id>
#   $BOOTSTRAP_GATE_STATE_DIR/.reload-fresh-<session_id>
# On a compact or resume source, session-start.sh deletes
# .reload-fresh-<session_id> and writes role skills from
# .skills-loaded-<session_id> plus the five action skills to
# .reload-pending-<session_id>; on any other source, it deletes
# .skills-loaded-<session_id>, writes the five action skills to
# .reload-pending-<session_id>, and creates .reload-fresh-<session_id>.
# bootstrap-gate-post.sh deletes .reload-fresh-<session_id> when
# .reload-pending-<session_id> becomes empty.
#
# Sandbox layout: each case gets a fresh outer sandbox dir, with
# BOOTSTRAP_GATE_STATE_DIR pointed at a "state" subdirectory one level
# inside it. This leaves room, ABOVE the state dir but still INSIDE the
# per-case sandbox, to stage adversarial fixtures whose hostile session_id
# is designed to traverse out of the state dir (e.g. "a/../../CANARY") --
# the traversal target lands in the sandbox, never a shared path, and
# `rm -rf "$sandbox"` cleans it up unconditionally at the end of the case.
# pre_dirs/pre_files/expect_file_exists/expect_file_absent templates may
# reference:
#   STATE_DIR         - the state subdirectory itself
#   STATE_DIR_PARENT  - the sandbox root (one level above STATE_DIR)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Hook paths default to the repo's hooks. An environment variable of the same
# name replaces the default (the mutation case below points them at a copy).
PRE_HOOK="${PRE_HOOK:-$SCRIPT_DIR/../bootstrap-gate-pre.sh}"
POST_HOOK="${POST_HOOK:-$SCRIPT_DIR/../bootstrap-gate-post.sh}"
SESSION_START_HOOK="${SESSION_START_HOOK:-$SCRIPT_DIR/../session-start.sh}"
FIXTURES_DIR="$SCRIPT_DIR/fixtures-bootstrap-gate"
# RUN_ONLY=<case name> runs one fixture case or one standalone concurrent post
# case, skipping the remaining standalone cases and the mutant case.
RUN_ONLY="${RUN_ONLY:-}"

pass=0
fail=0

flag_path() {
  local state_dir="$1"
  local session_id="$2"
  printf '%s/.bootstrap-pending-%s' "$state_dir" "$session_id"
}

log_path() {
  local state_dir="$1"
  printf '%s/.bootstrap-gate-log.jsonl' "$state_dir"
}

# Expands the STATE_DIR / STATE_DIR_PARENT tokens in a pre_dirs/pre_files/
# expect_file_exists/expect_file_absent template into a concrete path.
# STATE_DIR_PARENT must be substituted before STATE_DIR since it contains
# STATE_DIR as a substring.
resolve_token_path() {
  local state_dir="$1"
  local template="$2"
  local parent
  parent="$(dirname "$state_dir")"
  template="${template//STATE_DIR_PARENT/$parent}"
  template="${template//STATE_DIR/$state_dir}"
  printf '%s' "$template"
}

run_case() {
  local case_dir="$1"
  local name
  name="$(basename "$case_dir")"

  local hook_file="$case_dir/hook"
  local env_file="$case_dir/env"
  local input_file="$case_dir/input"
  local repeat_file="$case_dir/repeat"
  local pre_flag_sessions_file="$case_dir/pre_flag_sessions"
  local pre_dirs_file="$case_dir/pre_dirs"
  local pre_files_file="$case_dir/pre_files"
  local expect_exit_file="$case_dir/expect_exit"
  local expect_stdout_file="$case_dir/expect_stdout"
  local expect_stdout_grep_file="$case_dir/expect_stdout_grep"
  local expect_stdout_not_grep_file="$case_dir/expect_stdout_not_grep"
  local expect_log_lines_file="$case_dir/expect_log_lines"
  local expect_log_min_lines_file="$case_dir/expect_log_min_lines"
  local expect_log_grep_file="$case_dir/expect_log_grep"
  local expect_flag_exists_file="$case_dir/expect_flag_exists"
  local expect_flag_absent_file="$case_dir/expect_flag_absent"
  local expect_file_exists_file="$case_dir/expect_file_exists"
  local expect_file_absent_file="$case_dir/expect_file_absent"
  local pre_content_dir="$case_dir/pre_content"
  local expect_content_dir="$case_dir/expect_content"
  local content_file content_base

  if [[ ! -f "$hook_file" ]]; then
    echo "FAIL: $name"
    echo "  - missing required 'hook' file"
    fail=$((fail + 1))
    return
  fi
  if [[ ! -f "$input_file" ]]; then
    echo "FAIL: $name"
    echo "  - missing required 'input' file"
    fail=$((fail + 1))
    return
  fi

  local hook_kind
  hook_kind="$(tr -d '[:space:]' <"$hook_file")"

  local hook_bin
  case "$hook_kind" in
    pre) hook_bin="$PRE_HOOK" ;;
    post) hook_bin="$POST_HOOK" ;;
    session-start) hook_bin="$SESSION_START_HOOK" ;;
    *)
      echo "FAIL: $name"
      echo "  - unknown hook kind: $hook_kind"
      fail=$((fail + 1))
      return
      ;;
  esac

  local repeat_count=1
  if [[ -f "$repeat_file" ]]; then
    repeat_count="$(tr -d '[:space:]' <"$repeat_file")"
    if [[ ! "$repeat_count" =~ ^[1-9][0-9]{0,2}$ ]]; then
      echo "FAIL: $name"
      echo "  - repeat file must hold a positive integer up to 999, got [$repeat_count]"
      fail=$((fail + 1))
      return
    fi
  fi

  local sandbox
  sandbox="$(mktemp -d "${TMPDIR:-/tmp}/bootstrap-gate-test.XXXXXX")"
  local state_dir="$sandbox/state"
  mkdir -p "$state_dir"

  # Pre-seed flag files, if requested, before the hook runs.
  if [[ -f "$pre_flag_sessions_file" ]]; then
    while IFS= read -r sid; do
      [[ -z "$sid" ]] && continue
      : >"$(flag_path "$state_dir" "$sid")"
    done <"$pre_flag_sessions_file"
  fi

  # Pre-create directories, if requested (see pre_dirs in the contract
  # comment above).
  if [[ -f "$pre_dirs_file" ]]; then
    while IFS= read -r template; do
      [[ -z "$template" ]] && continue
      mkdir -p "$(resolve_token_path "$state_dir" "$template")"
    done <"$pre_dirs_file"
  fi

  # Pre-create files, if requested (see pre_files in the contract comment
  # above).
  if [[ -f "$pre_files_file" ]]; then
    while IFS= read -r template; do
      [[ -z "$template" ]] && continue
      : >"$(resolve_token_path "$state_dir" "$template")"
    done <"$pre_files_file"
  fi

  # Copy content fixtures into the state dir, if requested (see pre_content
  # in the contract comment above). Dotfiles included. A non-regular entry
  # (e.g. a subdirectory) or a failed copy is recorded here and turned into
  # a case failure once $reasons exists below.
  local pre_content_failures=()
  if [[ -d "$pre_content_dir" ]]; then
    shopt -s dotglob nullglob
    for content_file in "$pre_content_dir"/*; do
      content_base="$(basename "$content_file")"
      if [[ ! -f "$content_file" ]]; then
        pre_content_failures+=("pre_content entry is not a regular file: $content_base")
        continue
      fi
      if ! cp "$content_file" "$state_dir/$content_base"; then
        pre_content_failures+=("failed to copy pre_content file: $content_base")
      fi
    done
    shopt -u dotglob nullglob
  fi

  local expect_exit=0
  [[ -f "$expect_exit_file" ]] && expect_exit="$(tr -d '[:space:]' <"$expect_exit_file")"

  local actual_stdout actual_exit
  actual_stdout="$(
    export BOOTSTRAP_GATE_STATE_DIR="$state_dir"
    unset CLAUDE_PROJECT_DIR
    if [[ -f "$env_file" ]]; then
      set -a
      # shellcheck disable=SC1090
      source "$env_file"
      set +a
    fi
    run_stdout=""
    run_exit=0
    for ((run_index = 1; run_index <= repeat_count; run_index++)); do
      run_stdout="$(bash "$hook_bin" <"$input_file")"
      run_exit=$?
    done
    printf '%s' "$run_stdout"
    exit "$run_exit"
  )"
  actual_exit=$?

  local ok=1
  local reasons=()

  if [[ "${#pre_content_failures[@]}" -gt 0 ]]; then
    ok=0
    reasons+=("${pre_content_failures[@]}")
  fi

  if [[ "$actual_exit" -ne "$expect_exit" ]]; then
    ok=0
    reasons+=("exit code mismatch: expected $expect_exit got $actual_exit")
  fi

  if [[ -f "$expect_stdout_file" ]]; then
    local expected_stdout
    expected_stdout="$(cat "$expect_stdout_file")"
    if [[ "$actual_stdout" != "$expected_stdout" ]]; then
      ok=0
      reasons+=("stdout mismatch: expected [$expected_stdout] got [$actual_stdout]")
    fi
  fi

  if [[ -f "$expect_stdout_grep_file" ]]; then
    while IFS= read -r pattern; do
      [[ -z "$pattern" ]] && continue
      if ! grep -qF "$pattern" <<<"$actual_stdout"; then
        ok=0
        reasons+=("stdout missing expected substring: $pattern (got [$actual_stdout])")
      fi
    done <"$expect_stdout_grep_file"
  fi

  if [[ -f "$expect_stdout_not_grep_file" ]]; then
    while IFS= read -r pattern; do
      [[ -z "$pattern" ]] && continue
      if grep -qF "$pattern" <<<"$actual_stdout"; then
        ok=0
        reasons+=("stdout contains forbidden substring: $pattern (got [$actual_stdout])")
      fi
    done <"$expect_stdout_not_grep_file"
  fi

  local log_file
  log_file="$(log_path "$state_dir")"
  local log_line_count=0
  if [[ -f "$log_file" ]]; then
    log_line_count="$(wc -l <"$log_file" | tr -d ' ')"
  fi

  if [[ -f "$expect_log_lines_file" ]]; then
    local expected_lines
    expected_lines="$(tr -d '[:space:]' <"$expect_log_lines_file")"
    if [[ "$log_line_count" -ne "$expected_lines" ]]; then
      ok=0
      reasons+=("log line count mismatch: expected $expected_lines got $log_line_count")
    fi
  fi

  if [[ -f "$expect_log_min_lines_file" ]]; then
    local expected_min
    expected_min="$(tr -d '[:space:]' <"$expect_log_min_lines_file")"
    if [[ "$log_line_count" -lt "$expected_min" ]]; then
      ok=0
      reasons+=("log line count too low: expected >= $expected_min got $log_line_count")
    fi
  fi

  if [[ -f "$expect_log_grep_file" ]]; then
    while IFS= read -r pattern; do
      [[ -z "$pattern" ]] && continue
      if [[ ! -f "$log_file" ]] || ! grep -qF "$pattern" "$log_file"; then
        ok=0
        reasons+=("log missing expected substring: $pattern")
      fi
    done <"$expect_log_grep_file"
  fi

  # If the log file exists and has content, every line must parse as JSON.
  if [[ -f "$log_file" && "$log_line_count" -gt 0 ]] && command -v jq &>/dev/null; then
    while IFS= read -r line; do
      [[ -z "$line" ]] && continue
      if ! printf '%s' "$line" | jq empty 2>/dev/null; then
        ok=0
        reasons+=("log line is not valid JSON: $line")
      fi
    done <"$log_file"
  fi

  if [[ -f "$expect_flag_exists_file" ]]; then
    while IFS= read -r sid; do
      [[ -z "$sid" ]] && continue
      if [[ ! -e "$(flag_path "$state_dir" "$sid")" ]]; then
        ok=0
        reasons+=("expected flag file to exist for session: $sid")
      fi
    done <"$expect_flag_exists_file"
  fi

  if [[ -f "$expect_flag_absent_file" ]]; then
    while IFS= read -r sid; do
      [[ -z "$sid" ]] && continue
      if [[ -e "$(flag_path "$state_dir" "$sid")" ]]; then
        ok=0
        reasons+=("expected flag file to be absent for session: $sid")
      fi
    done <"$expect_flag_absent_file"
  fi

  if [[ -f "$expect_file_exists_file" ]]; then
    while IFS= read -r template; do
      [[ -z "$template" ]] && continue
      local resolved
      resolved="$(resolve_token_path "$state_dir" "$template")"
      if [[ ! -f "$resolved" ]]; then
        ok=0
        reasons+=("expected file to exist: $resolved")
      fi
    done <"$expect_file_exists_file"
  fi

  if [[ -f "$expect_file_absent_file" ]]; then
    while IFS= read -r template; do
      [[ -z "$template" ]] && continue
      local resolved
      resolved="$(resolve_token_path "$state_dir" "$template")"
      if [[ -e "$resolved" ]]; then
        ok=0
        reasons+=("expected file to be absent: $resolved")
      fi
    done <"$expect_file_absent_file"
  fi

  # Compare content fixtures byte-for-byte against the state dir, if
  # requested (see expect_content in the contract comment above).
  if [[ -d "$expect_content_dir" ]]; then
    local actual_content_file
    shopt -s dotglob nullglob
    for content_file in "$expect_content_dir"/*; do
      content_base="$(basename "$content_file")"
      actual_content_file="$state_dir/$content_base"
      if [[ ! -f "$actual_content_file" ]]; then
        ok=0
        reasons+=("expected content file missing: $content_base")
        continue
      fi
      if ! cmp -s "$content_file" "$actual_content_file"; then
        ok=0
        local diff_info
        diff_info="$(awk -v actual="$actual_content_file" '
          {
            ln++
            rc = (getline line2 < actual)
            if (rc <= 0) line2 = "<EOF>"
            if ($0 != line2) {
              print ln
              print $0
              print line2
              found = 1
              exit
            }
          }
          END {
            if (!found) {
              rc = (getline line2 < actual)
              if (rc > 0) {
                print ln + 1
                print "<EOF>"
                print line2
              }
            }
          }
        ' "$content_file")"
        if [[ -z "$diff_info" ]]; then
          # cmp reported a byte-level difference but no differing line was
          # found by line-based comparison: the files agree line-for-line
          # and only differ in whether the final line is newline-terminated.
          reasons+=("content mismatch: $content_base differs only in final-line termination (trailing newline)")
        else
          local diff_line diff_expected diff_actual
          diff_line="$(sed -n '1p' <<<"$diff_info")"
          diff_expected="$(sed -n '2p' <<<"$diff_info")"
          diff_actual="$(sed -n '3p' <<<"$diff_info")"
          reasons+=("content mismatch: $content_base line $diff_line: expected [$diff_expected] got [$diff_actual]")
        fi
      fi
    done
    shopt -u dotglob nullglob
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

  rm -rf "$sandbox"
}

# Helper for concurrent post-hook tests under a caller-supplied PATH.
# Seeds .reload-pending-<sid> and .skills-loaded-<sid>, fires two Skill
# completions in parallel across 15 iterations (10 leaving 1 pending entry, 5
# removing the final two entries so the pending file must be deleted), and
# asserts zero lost updates, zero torn lines, intact lockfile, and empty
# stdout/stderr.
run_concurrent_post_helper() {
  local name="$1"
  local custom_path="${2:-}"
  local run_path="${custom_path:-$PATH}"
  local sandbox state_dir
  sandbox="$(mktemp -d "${TMPDIR:-/tmp}/bootstrap-gate-conc.XXXXXX")" || {
    echo "FAIL: $name"
    echo "  - mktemp failed"
    fail=$((fail + 1))
    return
  }
  state_dir="$sandbox/state"
  mkdir -p "$state_dir"

  local ok=1
  local reasons=()
  local i sid pid1 pid2 rc1 rc2
  local out1 err1 out2 err2 loaded_sorted pending_actual

  for ((i = 1; i <= 15; i++)); do
    sid="conc-$i"
    printf 'session-bootstrap\n' >"$state_dir/.skills-loaded-$sid"
    : >"$state_dir/.reload-fresh-$sid"
    if [[ "$i" -le 10 ]]; then
      printf 'versioning\nwriting-skills\nusing-git-worktrees\n' >"$state_dir/.reload-pending-$sid"
    else
      printf 'versioning\nwriting-skills\n' >"$state_dir/.reload-pending-$sid"
    fi

    out1="$sandbox/out1"
    err1="$sandbox/err1"
    out2="$sandbox/out2"
    err2="$sandbox/err2"

    printf '{"session_id":"%s","hook_event_name":"PostToolUse","tool_name":"Skill","tool_input":{"skill":"versioning"}}' "$sid" |
      env -u CLAUDE_PROJECT_DIR BOOTSTRAP_GATE_STATE_DIR="$state_dir" PATH="$run_path" \
        bash "$POST_HOOK" >"$out1" 2>"$err1" &
    pid1=$!

    printf '{"session_id":"%s","hook_event_name":"PostToolUse","tool_name":"Skill","tool_input":{"skill":"story-to-ship:writing-skills"}}' "$sid" |
      env -u CLAUDE_PROJECT_DIR BOOTSTRAP_GATE_STATE_DIR="$state_dir" PATH="$run_path" \
        bash "$POST_HOOK" >"$out2" 2>"$err2" &
    pid2=$!

    wait "$pid1"
    rc1=$?
    wait "$pid2"
    rc2=$?

    if [[ "$rc1" -ne 0 || "$rc2" -ne 0 ]]; then
      ok=0
      reasons+=("iter $i: nonzero exit ($rc1, $rc2)")
      break
    fi
    if [[ -s "$out1" || -s "$err1" || -s "$out2" || -s "$err2" ]]; then
      ok=0
      reasons+=("iter $i: unexpected output (out1=$(cat "$out1") err1=$(cat "$err1") out2=$(cat "$out2") err2=$(cat "$err2"))")
      break
    fi
    if [[ ! -f "$state_dir/.reload-lock-$sid" ]]; then
      ok=0
      reasons+=("iter $i: expected lockfile .reload-lock-$sid to persist")
      break
    fi

    if [[ "$i" -le 10 ]]; then
      if [[ ! -f "$state_dir/.reload-pending-$sid" ]]; then
        ok=0
        reasons+=("iter $i: .reload-pending-$sid unexpectedly missing")
        break
      fi
      pending_actual="$(cat "$state_dir/.reload-pending-$sid")"
      if [[ "$pending_actual" != "using-git-worktrees" ]]; then
        ok=0
        reasons+=("iter $i: pending mismatch: expected [using-git-worktrees] got [$pending_actual]")
        break
      fi
      if [[ ! -f "$state_dir/.reload-fresh-$sid" ]]; then
        ok=0
        reasons+=("iter $i: .reload-fresh-$sid unexpectedly missing while pending non-empty")
        break
      fi
    else
      if [[ -e "$state_dir/.reload-pending-$sid" ]]; then
        pending_actual="$(cat "$state_dir/.reload-pending-$sid")"
        ok=0
        reasons+=("iter $i: expected .reload-pending-$sid to be deleted, still exists with [$pending_actual]")
        break
      fi
      if [[ -e "$state_dir/.reload-fresh-$sid" ]]; then
        ok=0
        reasons+=("iter $i: expected .reload-fresh-$sid to be deleted when pending emptied")
        break
      fi
    fi

    loaded_sorted="$(LC_ALL=C sort "$state_dir/.skills-loaded-$sid" | tr '\n' ',')"
    if [[ "$loaded_sorted" != "session-bootstrap,versioning,writing-skills," ]]; then
      ok=0
      reasons+=("iter $i: loaded skills mismatch: got [$loaded_sorted]")
      break
    fi
  done

  rm -rf "$sandbox"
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

# Creates a sandboxed bin dir containing symlinks to required tools except flock.
# Sets NOFLOCK_SANDBOX and NOFLOCK_BIN_DIR on success; on failure cleans up,
# prints a FAIL diagnostic for $case_name, increments fail, and returns 1.
setup_noflock_bin_sandbox() {
  local case_name="$1"
  NOFLOCK_SANDBOX=""
  NOFLOCK_BIN_DIR=""

  local sandbox
  sandbox="$(mktemp -d "${TMPDIR:-/tmp}/bootstrap-gate-noflock.XXXXXX")" || {
    echo "FAIL: $case_name"
    echo "  - mktemp failed"
    fail=$((fail + 1))
    return 1
  }

  local bin_dir="$sandbox/bin"
  if ! mkdir -p "$bin_dir"; then
    rm -rf "$sandbox"
    echo "FAIL: $case_name"
    echo "  - mkdir failed for $bin_dir"
    fail=$((fail + 1))
    return 1
  fi

  local cmd cmd_path
  for cmd in bash timeout cat jq rm grep mv python3 sort tr; do
    cmd_path="$(command -v "$cmd" 2>/dev/null)"
    if [[ -z "$cmd_path" ]]; then
      rm -rf "$sandbox"
      echo "FAIL: $case_name"
      echo "  - required command missing from PATH: $cmd"
      fail=$((fail + 1))
      return 1
    fi
    if ! ln -s "$cmd_path" "$bin_dir/$cmd"; then
      rm -rf "$sandbox"
      echo "FAIL: $case_name"
      echo "  - failed to symlink $cmd into $bin_dir"
      fail=$((fail + 1))
      return 1
    fi
  done

  if PATH="$bin_dir" command -v flock &>/dev/null; then
    rm -rf "$sandbox"
    echo "FAIL: $case_name"
    echo "  - flock unexpectedly visible in $bin_dir"
    fail=$((fail + 1))
    return 1
  fi

  NOFLOCK_SANDBOX="$sandbox"
  NOFLOCK_BIN_DIR="$bin_dir"
}

cleanup_noflock_bin_sandbox() {
  local sandbox="${1:-$NOFLOCK_SANDBOX}"
  if [[ -n "$sandbox" ]]; then
    rm -rf "$sandbox"
  fi
  NOFLOCK_SANDBOX=""
  NOFLOCK_BIN_DIR=""
}

run_post_concurrent_noflock_case() {
  local fallback_name="post_concurrent_reload_pending_flock_hidden_python_fallback"
  setup_noflock_bin_sandbox "$fallback_name" || return
  run_concurrent_post_helper "$fallback_name" "$NOFLOCK_BIN_DIR"
  cleanup_noflock_bin_sandbox "$NOFLOCK_SANDBOX"
}

# Also verify fail-open on missing/unwritable state dir under both default and
# flock-hidden paths (exit 0, empty stdout, empty stderr).
run_post_missing_and_unwritable_state_dir_fail_open_case() {
  local failopen_name="post_missing_and_unwritable_state_dir_fail_open"
  setup_noflock_bin_sandbox "$failopen_name" || return

  local fo_ok=1 fo_reasons=() fo_out fo_err fo_rc fo_ro
  local missing_dir="$NOFLOCK_SANDBOX/does-not-exist"
  fo_ro="$NOFLOCK_SANDBOX/ro-state"
  if ! mkdir -p "$fo_ro" || ! chmod 555 "$fo_ro"; then
    chmod 755 "$fo_ro" 2>/dev/null || true
    cleanup_noflock_bin_sandbox "$NOFLOCK_SANDBOX"
    echo "FAIL: $failopen_name"
    echo "  - failed to prepare readonly state dir $fo_ro"
    fail=$((fail + 1))
    return
  fi

  local path_label test_path dir_label test_dir
  for path_label in default noflock; do
    test_path="$PATH"
    [[ "$path_label" == "noflock" ]] && test_path="$NOFLOCK_BIN_DIR"
    for dir_label in missing readonly; do
      test_dir="$missing_dir"
      [[ "$dir_label" == "readonly" ]] && test_dir="$fo_ro"
      fo_out="$NOFLOCK_SANDBOX/fo.out"
      fo_err="$NOFLOCK_SANDBOX/fo.err"
      printf '{"session_id":"fo-1","hook_event_name":"PostToolUse","tool_name":"Skill","tool_input":{"skill":"versioning"}}' |
        env -u CLAUDE_PROJECT_DIR BOOTSTRAP_GATE_STATE_DIR="$test_dir" PATH="$test_path" \
          bash "$POST_HOOK" >"$fo_out" 2>"$fo_err"
      fo_rc=$?
      if [[ "$fo_rc" -ne 0 ]] || [[ -s "$fo_out" ]] || [[ -s "$fo_err" ]]; then
        fo_ok=0
        fo_reasons+=("$path_label/$dir_label: rc=$fo_rc out=$(cat "$fo_out") err=$(cat "$fo_err")")
      fi
    done
  done

  chmod 755 "$fo_ro" 2>/dev/null || true
  cleanup_noflock_bin_sandbox "$NOFLOCK_SANDBOX"
  if [[ "$fo_ok" -eq 1 ]]; then
    echo "PASS: $failopen_name"
    pass=$((pass + 1))
  else
    echo "FAIL: $failopen_name"
    for reason in "${fo_reasons[@]}"; do
      echo "  - $reason"
    done
    fail=$((fail + 1))
  fi
}

run_concurrent_post_cases() {
  local only="${1:-}"

  if [[ -z "$only" || "$only" == "post_concurrent_reload_pending_preserves_all_removals" ]]; then
    run_concurrent_post_helper "post_concurrent_reload_pending_preserves_all_removals" ""
  fi

  if [[ -z "$only" || "$only" == "post_concurrent_reload_pending_flock_hidden_python_fallback" ]]; then
    run_post_concurrent_noflock_case
  fi

  if [[ -z "$only" || "$only" == "post_missing_and_unwritable_state_dir_fail_open" ]]; then
    run_post_missing_and_unwritable_state_dir_fail_open_case
  fi
}

run_non_object_tool_input_case() {
  local name="non_object_or_null_tool_input_preserves_session_and_tool"
  local sandbox state_dir
  sandbox="$(mktemp -d "${TMPDIR:-/tmp}/bootstrap-gate-toolinput.XXXXXX")" || {
    echo "FAIL: $name"
    echo "  - mktemp failed"
    fail=$((fail + 1))
    return
  }
  state_dir="$sandbox/state"
  mkdir -p "$state_dir"

  local ok=1 reasons=()
  local ti_val payload out err rc
  for ti_val in 'null' '"not-an-object"' '123' '[]'; do
    : >"$state_dir/.bootstrap-pending-ti1"
    out="$sandbox/pre.out"
    err="$sandbox/pre.err"
    payload=$(printf '{"session_id":"ti1","hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":%s}' "$ti_val")
    BOOTSTRAP_GATE_STATE_DIR="$state_dir" BOOTSTRAP_GATE_MODE="deny" bash "$PRE_HOOK" <<<"$payload" >"$out" 2>"$err"
    rc=$?
    if [[ "$rc" -ne 0 ]] || [[ -s "$err" ]] || ! grep -qF '"permissionDecision":"deny"' "$out"; then
      ok=0
      reasons+=("pre tool_input=$ti_val: rc=$rc out=$(cat "$out") err=$(cat "$err")")
    fi

    printf '2\n' >"$state_dir/.prompt-count-ti1"
    out="$sandbox/post.out"
    err="$sandbox/post.err"
    payload=$(printf '{"session_id":"ti1","hook_event_name":"PostToolUse","tool_name":"Skill","tool_input":%s}' "$ti_val")
    BOOTSTRAP_GATE_STATE_DIR="$state_dir" bash "$POST_HOOK" <<<"$payload" >"$out" 2>"$err"
    rc=$?
    if [[ "$rc" -ne 0 ]] || [[ -s "$out" ]] || [[ -s "$err" ]] || [[ -e "$state_dir/.prompt-count-ti1" ]]; then
      ok=0
      reasons+=("post tool_input=$ti_val: rc=$rc out=$(cat "$out") err=$(cat "$err") count_exists=$([[ -e "$state_dir/.prompt-count-ti1" ]] && echo yes || echo no)")
    fi
  done

  rm -rf "$sandbox"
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

# Mutation case: copies the hooks, drops sprint-close-out from the copy's
# RELOAD_ROLE_NAMES array (one line or several), runs the two-roles case (a)
# against the copy through the hook-path overrides, and passes only when that
# case FAILS on an assertion. A mutation that changes no byte fails the case
# with "mutation matched nothing". A copy that still passes means the case does
# not catch the dropped second role: a harness failure.
run_mutant_case() {
  local name="two_roles_mutant_second_role_removed_fails"
  local mutant_root mutant_out mutant_exit
  mutant_root="$(mktemp -d "${TMPDIR:-/tmp}/bootstrap-gate-mutant.XXXXXX")" || {
    echo "FAIL: $name"
    echo "  - mktemp failed"
    fail=$((fail + 1))
    return
  }
  trap 'rm -rf "$mutant_root"; exit 130' INT TERM
  if ! cp -R "$SCRIPT_DIR/.." "$mutant_root/hooks"; then
    echo "FAIL: $name"
    echo "  - cp of the hooks into the mutant copy failed"
    trap - INT TERM
    rm -rf "$mutant_root"
    fail=$((fail + 1))
    return
  fi
  if ! {
    cp -- "$mutant_root/hooks/session-start.sh" "$mutant_root/session-start.sh.orig" &&
      sed -e '/^RELOAD_ROLE_NAMES=(/{:a' -e '/)/!{N;ba' -e '}' -e 's/ *sprint-close-out//' -e '}' \
        "$mutant_root/session-start.sh.orig" >"$mutant_root/hooks/session-start.sh.new" &&
      mv -f -- "$mutant_root/hooks/session-start.sh.new" "$mutant_root/hooks/session-start.sh"
  }; then
    echo "FAIL: $name"
    echo "  - writing the mutant copy of session-start.sh failed"
    trap - INT TERM
    rm -rf "$mutant_root"
    fail=$((fail + 1))
    return
  fi
  if cmp -s "$mutant_root/session-start.sh.orig" "$mutant_root/hooks/session-start.sh"; then
    echo "FAIL: $name"
    echo "  - mutation matched nothing"
    trap - INT TERM
    rm -rf "$mutant_root"
    fail=$((fail + 1))
    return
  fi

  mutant_out="$(
    PRE_HOOK="$mutant_root/hooks/bootstrap-gate-pre.sh" \
      POST_HOOK="$mutant_root/hooks/bootstrap-gate-post.sh" \
      SESSION_START_HOOK="$mutant_root/hooks/session-start.sh" \
      RUN_ONLY=two_roles_loaded_compact_holds_both \
      bash "$SCRIPT_DIR/run-bootstrap-gate.sh" 2>&1
  )"
  mutant_exit=$?
  trap - INT TERM
  rm -rf "$mutant_root"

  if [[ "$mutant_exit" -ne 0 ]] && grep -q '^FAIL: two_roles_loaded_compact_holds_both$' <<<"$mutant_out" &&
    grep -qF 'line 2: expected [sprint-close-out]' <<<"$mutant_out"; then
    echo "PASS: $name"
    pass=$((pass + 1))
  else
    echo "FAIL: $name"
    echo "  - case two_roles_loaded_compact_holds_both did not fail on the second-role assertion (line 2: expected [sprint-close-out]) against the mutant copy (exit $mutant_exit)"
    echo "  - mutant run output: $mutant_out"
    fail=$((fail + 1))
  fi
}

for case_dir in "$FIXTURES_DIR"/*/; do
  if [[ -n "$RUN_ONLY" && "$(basename "${case_dir%/}")" != "$RUN_ONLY" ]]; then
    continue
  fi
  run_case "${case_dir%/}"
done

if [[ -z "$RUN_ONLY" ]]; then
  run_concurrent_post_cases
  run_non_object_tool_input_case
  run_mutant_case
else
  run_concurrent_post_cases "$RUN_ONLY"
fi

# A RUN_ONLY value that matches no fixture or standalone case is a typo or a
# stray variable, not a pass.
if [[ -n "$RUN_ONLY" && $((pass + fail)) -eq 0 ]]; then
  echo "FAIL: RUN_ONLY matched no case: $RUN_ONLY"
  fail=$((fail + 1))
fi

echo ""
echo "Total: $((pass + fail))  Pass: $pass  Fail: $fail"

if [[ "$fail" -gt 0 ]]; then
  exit 1
fi
exit 0
