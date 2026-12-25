#!/usr/bin/env bash
# Hermetic test harness for the inline-edit guard hook:
#   hooks/inline-edit-guard.sh  (PreToolUse, matcher Edit|Write)
#
# MISSING-HOOK DIAGNOSTIC: if hooks/inline-edit-guard.sh does not exist,
# every case in this suite fails with a distinct "hook script not found"
# failure reason (see below), deliberately distinct from a fixture/assertion
# failure so a reader can tell "hook not built" apart from "hook built
# wrong" at a glance.
#
# Sibling to hooks/tests/run-shell-write-guard.sh, following the same
# fixture-dir pattern, but this hook's verdict also depends on a per-session
# ledger of previously counted edits, so each case gets its OWN throwaway
# git repo, state dir, and outside-of-any-repo dir (built fresh per case,
# not once for the whole suite) plus an optional pre-seeded ledger.
#
# Case directory contract (all files optional except "input"):
#   input               - stdin JSON fed to the hook (required). May contain
#                          the literal tokens __REPO__ and __OUTSIDE__,
#                          substituted (via sed) with the case's live
#                          temp-repo / outside-dir realpaths before the
#                          hook runs.
#   repo/               - a directory tree copied into the temp repo before
#                          `git add -A && git commit` (so its files are
#                          tracked at commit time).
#   no_top_gitignore    - flag file (content ignored). The runner normally
#                          writes a top-level .gitignore ("scratch/") before
#                          copying repo/; with this flag it writes none, so a
#                          case can model a missing top-level .gitignore, or
#                          ship one via repo/ or symlinks (a symlink named
#                          .gitignore would otherwise collide with it).
#   symlinks            - one "<link-relative-path> <target-relative-path>"
#                          pair per line; each is created inside the temp
#                          repo with `ln -s <target> <link>` before the
#                          commit. A link's path must NOT already exist
#                          under repo/ (the runner copies repo/ before
#                          creating symlinks, so `ln -s` would collide); a
#                          case needing "a prose path that is really a
#                          symlink to code" ships the code file under repo/
#                          and lists the prose path only in symlinks, never
#                          as a repo/ file too.
#   pre_ledger          - JSONL lines (may contain __REPO__ / __OUTSIDE__
#                          tokens, substituted the same way as input)
#                          written to THIS session's ledger file before the
#                          hook runs, simulating prior counted edits in the
#                          same session.
#   pre_ledger_other    - JSONL lines, substituted exactly like pre_ledger,
#                          written to a DIFFERENT session's ledger file
#                          (session id "sess-other") in the same state dir
#                          -- simulates another session's history to prove
#                          the caps are per-session, not shared.
#   env                 - "KEY=VALUE" lines exported for this case's hook
#                          invocation only (e.g. cap overrides).
#   expect_exit         - exact exit code (default 0).
#   expect_stdout       - exact-match stdout. An empty (0-byte) file means
#                          "expect empty stdout" (allow).
#   expect_stdout_grep  - newline list; every line must appear in stdout
#                          (grep -F). Used for deny cases.
#   expect_ledger_lines - integer; expected line count of the session's
#                          ledger file after the run (0 when the file does
#                          not exist).
#   expect_ledger_sum   - integer; expected sum of the "lines" field over
#                          every entry in the session's ledger file after
#                          the run (0 when the file does not exist).
#   expect_ledger_files - integer; expected count of
#                          .inline-edit-ledger-* entries directly under the
#                          state dir, across every session (catches a hook
#                          that writes its ledger under a differently-named
#                          session id than the one the runner looked up).
#   notes               - free-text disclosure of what the case pins and
#                          why (not read by the runner; for reviewers).
#
# A failure while building a case's temp repo (copying repo/, creating a
# symlink, `git add`, or the commit) fails that case with the reason
# "case setup failed" and the hook is never invoked for it -- this is
# distinct from both the missing-hook diagnostic and a fixture/assertion
# failure.
#
# Session id: `jq -r '.session_id // "sess-1"'` run on the SUBSTITUTED
# input; falls back to "sess-1" when the input is not valid JSON (jq's
# stderr is discarded, its empty/failed output collapses to the fallback).
# The ledger path is $STATE/.inline-edit-ledger-<session_id>.jsonl, where
# $STATE is this case's fresh temp dir, exported as BOOTSTRAP_GATE_STATE_DIR
# for the hook run (CLAUDE_PROJECT_DIR is unset for the run so the hook
# cannot fall back to it).
#
# CLEANUP / INTERRUPT SAFETY: repo, outside, state, and sub_input are
# top-level (not `local`) variables holding the CURRENT case's temp paths.
# case_cleanup (top level, not nested in run_case) removes all four and
# resets the variables to empty; it is registered both as `trap
# case_cleanup EXIT` (so a SIGINT/SIGTERM mid-case -- or any other abnormal
# exit -- still removes that case's leftovers) and as `trap case_cleanup
# RETURN` inside run_case (so each case's temp paths are removed, and the
# variables reset, before the next case's mktemp calls run).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOOK="$SCRIPT_DIR/../inline-edit-guard.sh"
FIXTURES_DIR="$SCRIPT_DIR/fixtures-inline-edit-guard"

pass=0
fail=0

repo=""
outside=""
state=""
sub_input=""
CASE_TMP=""

# shellcheck disable=SC2317,SC2329 # invoked via `trap case_cleanup EXIT|RETURN` below
case_cleanup() {
  [[ -n "$repo" && -d "$repo" ]] && rm -rf "$repo"
  [[ -n "$outside" && -d "$outside" ]] && rm -rf "$outside"
  [[ -n "$state" && -d "$state" ]] && {
    find "$state" -type f -exec chmod 600 {} + 2>/dev/null || true
    rm -rf "$state"
  }
  [[ -n "$sub_input" && -f "$sub_input" ]] && rm -f "$sub_input"
  [[ -n "$CASE_TMP" && -d "$CASE_TMP" ]] && {
    find "$CASE_TMP" -type f -exec chmod 600 {} + 2>/dev/null || true
    rm -rf "$CASE_TMP"
  }
  repo=""
  outside=""
  state=""
  sub_input=""
  CASE_TMP=""
}
trap case_cleanup EXIT

# A plain `[[ a -ne b ]]` on a non-integer ("5", 5.0) errors with status 1,
# which reads as "equal"; this helper treats any non-integer as a mismatch.
int_equal() {
  [[ "$1" =~ ^[0-9]+$ && "$2" =~ ^[0-9]+$ ]] && ((10#$1 == 10#$2))
}

run_case() {
  local case_dir="$1"
  local name
  name="$(basename "$case_dir")"

  local input_file="$case_dir/input"
  if [[ ! -f "$input_file" ]]; then
    echo "FAIL: $name"
    echo "  - missing required 'input' file"
    fail=$((fail + 1))
    return
  fi

  # Fail loudly and specifically when the hook under test does not exist,
  # rather than letting `bash "$HOOK"` blow up with an opaque "No such file
  # or directory" per case.
  if [[ ! -f "$HOOK" ]]; then
    echo "FAIL: $name"
    echo "  - hook script not found at $HOOK"
    echo "  - hooks/inline-edit-guard.sh is missing -- distinct from a fixture assertion failure"
    fail=$((fail + 1))
    return
  fi

  trap case_cleanup RETURN

  repo="$(mktemp -d)"
  outside="$(mktemp -d)"
  state="$(mktemp -d)"

  local repo_real outside_real
  repo_real="$(cd "$repo" && pwd -P)"
  outside_real="$(cd "$outside" && pwd -P)"

  # Run as a plain statement (not directly as an `if`/`!` condition) so
  # `set -e` inside the subshell actually takes effect: bash suspends
  # errexit for a compound command that is itself the tested condition of
  # `if`/`while`/`!`, which would silently swallow a failing `ln`/`cp`/git
  # step here if this subshell were written as `if ! ( ... ); then`.
  (
    set -e
    cd "$repo"
    git init -q
    if [[ ! -f "$case_dir/no_top_gitignore" ]]; then
      printf 'scratch/\n' >.gitignore
    fi
    if [[ -d "$case_dir/repo" ]]; then
      cp -r "$case_dir/repo/." .
    fi
    if [[ -f "$case_dir/symlinks" ]]; then
      while IFS=' ' read -r link target || [[ -n "$link" ]]; do
        [[ -z "$link" ]] && continue
        mkdir -p "$(dirname "$link")"
        ln -s "$target" "$link"
      done <"$case_dir/symlinks"
    fi
    git add -A
    git -c user.name=t -c user.email=t@t commit -qm init
  )
  local setup_status=$?
  if [[ "$setup_status" -ne 0 ]]; then
    echo "FAIL: $name"
    echo "  - case setup failed"
    fail=$((fail + 1))
    return
  fi

  sub_input="$(mktemp)"
  sed "s|__REPO__|$repo_real|g; s|__OUTSIDE__|$outside_real|g" "$input_file" >"$sub_input"

  local sid
  sid="$(jq -r '.session_id // "sess-1"' "$sub_input" 2>/dev/null)"
  [[ -z "$sid" || "$sid" == "null" ]] && sid="sess-1"

  local ledger_file="$state/.inline-edit-ledger-$sid.jsonl"
  if [[ -f "$case_dir/pre_ledger" ]]; then
    sed "s|__REPO__|$repo_real|g; s|__OUTSIDE__|$outside_real|g" "$case_dir/pre_ledger" >"$ledger_file"
  fi

  if [[ -f "$case_dir/pre_ledger_other" ]]; then
    sed "s|__REPO__|$repo_real|g; s|__OUTSIDE__|$outside_real|g" "$case_dir/pre_ledger_other" \
      >"$state/.inline-edit-ledger-sess-other.jsonl"
  fi

  local -a env_kv=()
  if [[ -f "$case_dir/env" ]]; then
    while IFS= read -r line || [[ -n "$line" ]]; do
      [[ -z "$line" ]] && continue
      env_kv+=("$line")
    done <"$case_dir/env"
  fi

  local actual_stdout actual_exit
  actual_stdout="$(
    env -u CLAUDE_PROJECT_DIR -u INLINE_EDIT_SESSION_MAX \
      BOOTSTRAP_GATE_STATE_DIR="$state" "${env_kv[@]}" \
      bash "$HOOK" <"$sub_input"
  )"
  actual_exit=$?

  local expect_exit=0
  [[ -f "$case_dir/expect_exit" ]] && expect_exit="$(tr -d '[:space:]' <"$case_dir/expect_exit")"

  local ok=1
  local reasons=()

  if ! int_equal "$expect_exit" "$actual_exit"; then
    ok=0
    reasons+=("exit code mismatch: expected $expect_exit got $actual_exit")
  fi

  if [[ -f "$case_dir/expect_stdout" ]]; then
    local expected_stdout
    expected_stdout="$(cat "$case_dir/expect_stdout")"
    if [[ "$actual_stdout" != "$expected_stdout" ]]; then
      ok=0
      reasons+=("stdout mismatch: expected [$expected_stdout] got [$actual_stdout]")
    fi
  fi

  if [[ -f "$case_dir/expect_stdout_grep" ]]; then
    while IFS= read -r pattern || [[ -n "$pattern" ]]; do
      [[ -z "$pattern" ]] && continue
      if ! grep -qF "$pattern" <<<"$actual_stdout"; then
        ok=0
        reasons+=("stdout missing expected substring: $pattern (got [$actual_stdout])")
      fi
    done <"$case_dir/expect_stdout_grep"
  fi

  if [[ -f "$case_dir/expect_ledger_lines" ]]; then
    local expect_ledger_lines actual_ledger_lines
    expect_ledger_lines="$(tr -d '[:space:]' <"$case_dir/expect_ledger_lines")"
    if [[ -f "$ledger_file" ]]; then
      actual_ledger_lines="$(grep -c '' "$ledger_file")"
    else
      actual_ledger_lines=0
    fi
    if ! int_equal "$expect_ledger_lines" "$actual_ledger_lines"; then
      ok=0
      reasons+=("ledger line count mismatch: expected $expect_ledger_lines got $actual_ledger_lines")
    fi
  fi

  if [[ -f "$case_dir/expect_ledger_sum" ]]; then
    local expect_ledger_sum actual_ledger_sum
    expect_ledger_sum="$(tr -d '[:space:]' <"$case_dir/expect_ledger_sum")"
    if [[ -f "$ledger_file" ]]; then
      actual_ledger_sum="$(jq -s 'map(.lines) | add // 0' "$ledger_file")"
    else
      actual_ledger_sum=0
    fi
    if ! int_equal "$expect_ledger_sum" "$actual_ledger_sum"; then
      ok=0
      reasons+=("ledger lines sum mismatch: expected $expect_ledger_sum got $actual_ledger_sum")
    fi
  fi

  if [[ -f "$case_dir/expect_ledger_files" ]]; then
    local expect_ledger_files actual_ledger_files
    expect_ledger_files="$(tr -d '[:space:]' <"$case_dir/expect_ledger_files")"
    actual_ledger_files="$(find "$state" -mindepth 1 -maxdepth 1 -name '.inline-edit-ledger-*' | grep -c '')"
    if ! int_equal "$expect_ledger_files" "$actual_ledger_files"; then
      ok=0
      reasons+=("ledger file count mismatch: expected $expect_ledger_files got $actual_ledger_files")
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

setup_two_file_repo() {
  repo="$(mktemp -d)" || return 1
  outside="$(mktemp -d)" || return 1
  state="$(mktemp -d)" || return 1
  CASE_TMP="$(mktemp -d)" || return 1

  (
    cd "$repo" &&
      git init -q &&
      printf 'scratch/\n' >.gitignore &&
      printf 'line1\nline2\n' >a.md &&
      printf 'line1\nline2\n' >b.md &&
      git add -A &&
      git -c user.name=t -c user.email=t@t commit -qm init
  ) || return 1
}

check_state_dir_clean() {
  local state_dir="$1"
  local sid="$2"
  local unexpected_files
  unexpected_files="$(find "$state_dir" -mindepth 1 -maxdepth 1 \
    ! -name ".inline-edit-ledger-$sid.jsonl" \
    ! -name ".inline-edit-lock-$sid")"
  if [[ -n "$unexpected_files" ]]; then
    echo "$unexpected_files"
    return 1
  fi
  return 0
}

run_concurrent_pair() {
  local name="$1"
  local sid="$2"
  local new_a="$3"
  local new_b="$4"
  local session_max="$5"
  local expect_allow="$6"
  local expect_deny="$7"
  local expect_lines="$8"
  local expect_sum="$9"

  if [[ ! -f "$HOOK" ]]; then
    echo "FAIL: $name"
    echo "  - hook script not found at $HOOK"
    echo "  - hooks/inline-edit-guard.sh is missing -- distinct from a fixture assertion failure"
    fail=$((fail + 1))
    return
  fi

  trap case_cleanup RETURN

  local setup_status=0
  setup_two_file_repo
  setup_status=$?
  if [[ "$setup_status" -ne 0 ]]; then
    echo "FAIL: $name"
    echo "  - case setup failed"
    fail=$((fail + 1))
    return
  fi

  local repo_real
  repo_real="$(cd "$repo" && pwd -P)"

  local in1="$CASE_TMP/in1"
  local in2="$CASE_TMP/in2"
  local out1="$CASE_TMP/out1"
  local out2="$CASE_TMP/out2"

  jq -cn --arg sid "$sid" --arg p "$repo_real/a.md" --arg ns "$new_a" '{
    session_id: $sid,
    tool_name: "Edit",
    tool_input: {file_path: $p, old_string: "line1", new_string: $ns}
  }' >"$in1"

  jq -cn --arg sid "$sid" --arg p "$repo_real/b.md" --arg ns "$new_b" '{
    session_id: $sid,
    tool_name: "Edit",
    tool_input: {file_path: $p, old_string: "line1", new_string: $ns}
  }' >"$in2"

  local -a extra_env=()
  [[ -n "$session_max" ]] && extra_env=("INLINE_EDIT_SESSION_MAX=$session_max")

  local pid1 pid2 rc1=0 rc2=0
  env -u CLAUDE_PROJECT_DIR -u INLINE_EDIT_SESSION_MAX \
    BOOTSTRAP_GATE_STATE_DIR="$state" "${extra_env[@]}" \
    bash "$HOOK" <"$in1" >"$out1" &
  pid1=$!
  env -u CLAUDE_PROJECT_DIR -u INLINE_EDIT_SESSION_MAX \
    BOOTSTRAP_GATE_STATE_DIR="$state" "${extra_env[@]}" \
    bash "$HOOK" <"$in2" >"$out2" &
  pid2=$!

  wait "$pid1" || rc1=$?
  wait "$pid2" || rc2=$?

  local ok=1
  local reasons=()

  if [[ "$rc1" -ne 0 || "$rc2" -ne 0 ]]; then
    ok=0
    reasons+=("unexpected exit codes: rc1=$rc1 rc2=$rc2")
  fi

  local allow_count=0 deny_count=0 out_text
  for f in "$out1" "$out2"; do
    out_text="$(cat "$f")"
    if [[ -z "$out_text" ]]; then
      allow_count=$((allow_count + 1))
    elif jq -e '.hookSpecificOutput.permissionDecision == "deny"' <<<"$out_text" >/dev/null 2>&1; then
      deny_count=$((deny_count + 1))
    else
      ok=0
      reasons+=("unexpected hook stdout: [$out_text]")
    fi
  done

  if ! int_equal "$expect_allow" "$allow_count" || ! int_equal "$expect_deny" "$deny_count"; then
    ok=0
    reasons+=("allow/deny mismatch: expected $expect_allow/$expect_deny got $allow_count/$deny_count")
  fi

  local ledger_file="$state/.inline-edit-ledger-$sid.jsonl"
  if [[ ! -f "$ledger_file" ]]; then
    ok=0
    reasons+=("missing ledger file $ledger_file")
  else
    local line_count=0 valid_count=0 sum_lines=0 line
    while IFS= read -r line || [[ -n "$line" ]]; do
      line_count=$((line_count + 1))
      if jq -e 'type == "object" and (.path | type == "string") and (.lines | type == "number")' <<<"$line" >/dev/null 2>&1; then
        valid_count=$((valid_count + 1))
      else
        ok=0
        reasons+=("torn or invalid JSONL line $line_count: [$line]")
      fi
    done <"$ledger_file"

    if ! int_equal "$expect_lines" "$line_count" || ! int_equal "$expect_lines" "$valid_count"; then
      ok=0
      reasons+=("ledger valid line count mismatch: expected $expect_lines got lines=$line_count valid=$valid_count")
    fi

    sum_lines="$(jq -s 'map(.lines) | add // 0' "$ledger_file" 2>/dev/null || echo -1)"
    if ! int_equal "$expect_sum" "$sum_lines"; then
      ok=0
      reasons+=("ledger lines sum mismatch: expected $expect_sum got $sum_lines")
    fi

    if int_equal 2 "$expect_lines"; then
      local has_a has_b
      has_a="$(jq -s --arg p "$repo_real/a.md" '[.[] | select(.path == $p)] | length' "$ledger_file" 2>/dev/null || echo 0)"
      has_b="$(jq -s --arg p "$repo_real/b.md" '[.[] | select(.path == $p)] | length' "$ledger_file" 2>/dev/null || echo 0)"
      if ! int_equal 1 "$has_a" || ! int_equal 1 "$has_b"; then
        ok=0
        reasons+=("expected 1 entry for a.md and 1 for b.md, got a=$has_a b=$has_b")
      fi
    fi
  fi

  local unexpected_files
  if ! unexpected_files="$(check_state_dir_clean "$state" "$sid")"; then
    ok=0
    reasons+=("unexpected leftover files in state dir: $unexpected_files")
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

lock_contention_waits_for_flock() {
  local name="lock_contention_waits_for_flock"
  local sid="sess-lock-contention"

  if [[ ! -f "$HOOK" ]]; then
    echo "FAIL: $name"
    echo "  - hook script not found at $HOOK"
    echo "  - hooks/inline-edit-guard.sh is missing -- distinct from a fixture assertion failure"
    fail=$((fail + 1))
    return
  fi

  trap case_cleanup RETURN

  local setup_status=0
  setup_two_file_repo
  setup_status=$?
  if [[ "$setup_status" -ne 0 ]]; then
    echo "FAIL: $name"
    echo "  - case setup failed"
    fail=$((fail + 1))
    return
  fi

  local repo_real
  repo_real="$(cd "$repo" && pwd -P)"

  local in1="$CASE_TMP/in1"
  local out1="$CASE_TMP/out1"
  local ready_file="$CASE_TMP/ready"
  local ledger_file="$state/.inline-edit-ledger-$sid.jsonl"
  local lock_file="$state/.inline-edit-lock-$sid"

  jq -cn --arg sid "$sid" --arg p "$repo_real/a.md" --arg ns $'line1-edited\nextra1' '{
    session_id: $sid,
    tool_name: "Edit",
    tool_input: {file_path: $p, old_string: "line1", new_string: $ns}
  }' >"$in1"

  local hook_rc="" helper_rc=0
  hook_rc="$(
    python3 - "$lock_file" "$ledger_file" "$repo_real/b.md" "$ready_file" \
      "$HOOK" "$state" "$in1" "$out1" <<'PY'
import fcntl
import json
import os
import subprocess
import sys
import time

(
    lock_path,
    ledger_path,
    ledger_target,
    ready_path,
    hook_path,
    state_dir,
    in_path,
    out_path,
) = sys.argv[1:9]

lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
try:
    fcntl.flock(lock_fd, fcntl.LOCK_EX)
    with open(ready_path, "w", encoding="utf-8") as rf:
        rf.write("ready\n")

    with open(in_path, "rb") as fin, open(out_path, "wb") as fout:
        proc = subprocess.Popen(
            [
                "env",
                "-u",
                "CLAUDE_PROJECT_DIR",
                "-u",
                "INLINE_EDIT_SESSION_MAX",
                f"BOOTSTRAP_GATE_STATE_DIR={state_dir}",
                "INLINE_EDIT_SESSION_MAX=4",
                "bash",
                hook_path,
            ],
            stdin=fin,
            stdout=fout,
        )

    time.sleep(0.3)

    entry = {
        "path": ledger_target,
        "lines": 2,
        "ts": "2026-01-01T00:00:00Z",
    }
    with open(ledger_path, "w", encoding="utf-8") as lf:
        lf.write(json.dumps(entry) + "\n")
        lf.flush()
        os.fsync(lf.fileno())
finally:
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
    finally:
        os.close(lock_fd)

rc = proc.wait(timeout=10)
print(rc)
PY
  )" || helper_rc=$?

  local ok=1
  local reasons=()

  if [[ "$helper_rc" -ne 0 ]] || ! int_equal 0 "$hook_rc"; then
    ok=0
    reasons+=("unexpected exit codes: helper_rc=$helper_rc hook_rc=$hook_rc")
  fi

  if [[ ! -f "$ready_file" ]]; then
    ok=0
    reasons+=("helper did not signal readiness before spawning hook")
  fi

  local out_text
  out_text="$(cat "$out1" 2>/dev/null || true)"
  if ! jq -e '.hookSpecificOutput.permissionDecision == "deny"' <<<"$out_text" >/dev/null 2>&1; then
    ok=0
    reasons+=("expected deny after lock release (2+3 > 4), got stdout: [$out_text]")
  fi

  if [[ ! -f "$ledger_file" ]]; then
    ok=0
    reasons+=("missing ledger file $ledger_file")
  else
    local line_count sum_lines
    line_count="$(grep -c '' "$ledger_file" || true)"
    sum_lines="$(jq -s 'map(.lines) | add // 0' "$ledger_file" 2>/dev/null || echo -1)"
    if ! int_equal 1 "$line_count" || ! int_equal 2 "$sum_lines"; then
      ok=0
      reasons+=("expected ledger to keep only 2-line pre-write (lines=1 sum=2), got lines=$line_count sum=$sum_lines")
    fi
  fi

  local unexpected_files
  if ! unexpected_files="$(check_state_dir_clean "$state" "$sid")"; then
    ok=0
    reasons+=("unexpected leftover files in state dir: $unexpected_files")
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

unreadable_ledger_preserved() {
  local name="unreadable_ledger_preserved"
  local sid="sess-unreadable-ledger"

  if [[ ! -f "$HOOK" ]]; then
    echo "FAIL: $name"
    echo "  - hook script not found at $HOOK"
    echo "  - hooks/inline-edit-guard.sh is missing -- distinct from a fixture assertion failure"
    fail=$((fail + 1))
    return
  fi

  if [[ "$(id -u)" -eq 0 ]]; then
    echo "SKIP: $name (running as root; chmod 0000 is readable)"
    return
  fi

  trap case_cleanup RETURN

  local setup_status=0
  setup_two_file_repo
  setup_status=$?
  if [[ "$setup_status" -ne 0 ]]; then
    echo "FAIL: $name"
    echo "  - case setup failed"
    fail=$((fail + 1))
    return
  fi

  local repo_real
  repo_real="$(cd "$repo" && pwd -P)"

  local ledger_file="$state/.inline-edit-ledger-$sid.jsonl"
  jq -cn --arg p "$repo_real/a.md" '{path: $p, lines: 2, ts: "2026-01-01T00:00:00Z"}' >"$ledger_file"
  jq -cn --arg p "$repo_real/b.md" '{path: $p, lines: 3, ts: "2026-01-01T00:00:01Z"}' >>"$ledger_file"
  chmod 0000 "$ledger_file"

  local before_meta=""
  before_meta="$(python3 -c 'import os, stat, sys; st = os.stat(sys.argv[1]); print(f"{st.st_ino}:{stat.S_IMODE(st.st_mode):04o}:{st.st_size}")' "$ledger_file")"

  local in1="$CASE_TMP/in1"
  jq -cn --arg sid "$sid" --arg p "$repo_real/a.md" '{
    session_id: $sid,
    tool_name: "Edit",
    tool_input: {file_path: $p, old_string: "line1", new_string: "line1-edited"}
  }' >"$in1"

  local actual_stdout="" actual_exit=0
  actual_stdout="$(
    env -u CLAUDE_PROJECT_DIR -u INLINE_EDIT_SESSION_MAX \
      BOOTSTRAP_GATE_STATE_DIR="$state" \
      bash "$HOOK" <"$in1"
  )"
  actual_exit=$?

  local ok=1
  local reasons=()

  if ! int_equal 0 "$actual_exit"; then
    ok=0
    reasons+=("unexpected exit code: expected 0 got $actual_exit")
  fi

  if [[ -n "$actual_stdout" ]]; then
    ok=0
    reasons+=("expected empty stdout, got [$actual_stdout]")
  fi

  if [[ ! -e "$ledger_file" ]]; then
    ok=0
    reasons+=("ledger file disappeared: $ledger_file")
  else
    local after_meta=""
    after_meta="$(python3 -c 'import os, stat, sys; st = os.stat(sys.argv[1]); print(f"{st.st_ino}:{stat.S_IMODE(st.st_mode):04o}:{st.st_size}")' "$ledger_file")"
    if [[ "$before_meta" != "$after_meta" ]]; then
      ok=0
      reasons+=("unreadable ledger was modified/replaced: before=$before_meta after=$after_meta")
    fi
  fi

  chmod 600 "$ledger_file" 2>/dev/null || true

  local unexpected_files
  if ! unexpected_files="$(check_state_dir_clean "$state" "$sid")"; then
    ok=0
    reasons+=("unexpected leftover files in state dir: $unexpected_files")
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

run_concurrent_pair "concurrent_same_session_preserves_both_entries" \
  "sess-concurrent-allow" "line1-edited" $'line1-edited\nextra1' "" 2 0 2 5

run_concurrent_pair "concurrent_same_session_enforces_session_cap" \
  "sess-concurrent-cap" $'line1-edited\nextra1' $'line1-edited\nextra2' "4" 1 1 1 3

lock_contention_waits_for_flock
unreadable_ledger_preserved

echo ""
echo "Total: $((pass + fail))  Pass: $pass  Fail: $fail"

if [[ "$fail" -gt 0 ]]; then
  exit 1
fi
exit 0
