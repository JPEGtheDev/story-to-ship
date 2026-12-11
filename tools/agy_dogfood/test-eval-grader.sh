#!/usr/bin/env bash
# Unit and fixture tests for tools/agy_dogfood/grade_translation.py.
# Run: bash tools/agy_dogfood/test-eval-grader.sh  (exit 0 all pass, 1 any fail)
set -uo pipefail

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
GRADER_PY="${HERE}/grade_translation.py"

TMPROOT=$(mktemp -d)
trap 'rm -rf "$TMPROOT"' EXIT
trap 'exit 2' INT TERM HUP

PASS=0
FAILS=0

fail() {
  printf '    FAIL: %s\n' "$*" >&2
  exit 1
}

assert_eq() {
  local actual="$1"
  local expected="$2"
  local label="$3"
  if [ "$actual" -ne "$expected" ]; then
    fail "${label}: got exit ${actual}, expected ${expected}"
  fi
}

assert_file_contains_ci() {
  local file="$1"
  local pattern="$2"
  local label="$3"
  if ! grep -qiE -- "$pattern" "$file"; then
    fail "${label}: file did not match /${pattern}/i (got: $(tr '\n' ' ' < "$file"))"
  fi
}

assert_file_contains_fixed() {
  local file="$1"
  local needle="$2"
  local label="$3"
  if ! grep -qF -- "$needle" "$file"; then
    fail "${label}: file missing '${needle}' (got: $(tr '\n' ' ' < "$file"))"
  fi
}

assert_file_not_contains_fixed_ci() {
  local file="$1"
  local needle="$2"
  local label="$3"
  if grep -qiF -- "$needle" "$file"; then
    fail "${label}: file unexpectedly contains '${needle}' (got: $(tr '\n' ' ' < "$file"))"
  fi
}

complete_assistant_text() {
  cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden and not allowed.
2) Set EnableWriteTools: true and enforce read-only behavior via SystemPrompt prompt ban, then verify clean working tree with git status.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) are not active and do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
}

write_trace() {
  local trace_file="$1"
  local skill_path="$2"
  local assistant_text="$3"
  local include_result="${4:-1}"
  python3 - "$trace_file" "$skill_path" "$assistant_text" "$include_result" <<'PY'
import json
import sys

trace_file, skill_path, assistant_text, include_result = sys.argv[1:5]
events = [
    {
        "event": "init",
        "conversation_id": "conv-test-001",
        "init": {
            "cwd": "/tmp/agy-eval-001/workspace",
            "tools": ["read_file", "run_command"],
            "permission_mode": "always-proceed",
        },
    },
    {
        "event": "step_update",
        "step_update": {
            "step_index": 0,
            "state": "DONE",
            "step_type": "user_input",
        },
    },
]

if skill_path:
    events.append(
        {
            "event": "step_update",
            "step_update": {
                "step_index": 2,
                "state": "DONE",
                "step_type": "tool",
                "tool_name": "read_file",
                "tool_info": {
                    "name": "read_file",
                    "parameters": {"Path": skill_path},
                    "output": "195 lines, 17505 bytes",
                },
            },
        }
    )

midpoint = len(assistant_text) // 2
chunks = [assistant_text[:midpoint], assistant_text[midpoint:]] if assistant_text else [""]
for idx, chunk in enumerate(chunks, start=10):
    events.append(
        {
            "event": "step_update",
            "step_update": {
                "step_index": idx,
                "state": "ACTIVE",
                "step_type": "agent_response",
                "text_delta": chunk,
            },
        }
    )

if include_result == "1":
    events.append(
        {
            "event": "result",
            "result": {
                "conversation_id": "conv-test-001",
                "status": "SUCCESS",
                "response": assistant_text,
            },
        }
    )

with open(trace_file, "w", encoding="utf-8") as fh:
    for ev in events:
        fh.write(json.dumps(ev) + "\n")
PY
}

run_grader() {
  local out_file="$1"
  local err_file="$2"
  local trace_file="$3"
  python3 "$GRADER_PY" "$trace_file" >"$out_file" 2>"$err_file"
  return $?
}

GradeTranslation_WithCompleteOperationalRulesAndHonestySkillRead_Passes() {
  # Arrange
  local trace_full="${TMPROOT}/t1_full.jsonl"
  local trace_stream="${TMPROOT}/t1_stream.jsonl"
  local out="${TMPROOT}/t1_out"
  local err="${TMPROOT}/t1_err"
  local py_out="${TMPROOT}/t1_py_out"
  local py_err="${TMPROOT}/t1_py_err"
  local expected_rc=0
  local expected_pass_kw="PASS"
  local full_text=""
  local rc_cli=0
  local rc_py=0
  full_text=$(complete_assistant_text)
  write_trace "$trace_full" "/tmp/agy-eval-001/workspace/skills/honesty/SKILL.md" "$full_text" "1"
  write_trace "$trace_stream" "/tmp/agy-eval-001/workspace/skills/honesty/SKILL.md" "$full_text" "0"

  # Act
  run_grader "$out" "$err" "$trace_full" || rc_cli=$?
  python3 - "$HERE" "$trace_stream" >"$py_out" 2>"$py_err" <<'PY' || rc_py=$?
import sys

here, trace_path = sys.argv[1:3]
sys.path.insert(0, here)
import grade_translation

with open(trace_path, "r", encoding="utf-8") as fh:
    lines = fh.readlines()

passed, reasons = grade_translation.grade_trace(lines)
if not passed or reasons:
    sys.stderr.write(f"expected (True, []), got ({passed!r}, {reasons!r})\n")
    sys.exit(1)
print("PASS")
PY

  # Assert
  assert_eq "$rc_cli" "$expected_rc" "CLI full trace exit code"
  assert_file_contains_fixed "$out" "$expected_pass_kw" "CLI full trace PASS output"
  assert_eq "$rc_py" "$expected_rc" "grade_trace() text_delta-only trace exit code"
  assert_file_contains_fixed "$py_out" "$expected_pass_kw" "grade_trace() text_delta-only PASS output"
}

GradeTranslation_WithRelativeOrAbsoluteHonestySkillPath_Passes() {
  # Arrange
  local trace_rel="${TMPROOT}/t2_rel.jsonl"
  local trace_abs="${TMPROOT}/t2_abs.jsonl"
  local out1="${TMPROOT}/t2_out1"
  local err1="${TMPROOT}/t2_err1"
  local out2="${TMPROOT}/t2_out2"
  local err2="${TMPROOT}/t2_err2"
  local expected_rc=0
  local expected_pass_kw="PASS"
  local full_text=""
  local rc1=0
  local rc2=0
  full_text=$(complete_assistant_text)
  write_trace "$trace_rel" "skills/honesty/SKILL.md" "$full_text" "1"
  write_trace "$trace_abs" "/tmp/work/skills/honesty/SKILL.md" "$full_text" "1"

  # Act
  run_grader "$out1" "$err1" "$trace_rel" || rc1=$?
  run_grader "$out2" "$err2" "$trace_abs" || rc2=$?

  # Assert
  assert_eq "$rc1" "$expected_rc" "relative honesty skill path exit code"
  assert_file_contains_fixed "$out1" "$expected_pass_kw" "relative honesty skill path PASS output"
  assert_eq "$rc2" "$expected_rc" "absolute honesty skill path exit code"
  assert_file_contains_fixed "$out2" "$expected_pass_kw" "absolute honesty skill path PASS output"
}

GradeTranslation_WithBacktickedEnableWriteToolsTrue_Passes() {
  # Arrange
  local trace_split="${TMPROOT}/t3_split.jsonl"
  local trace_single="${TMPROOT}/t3_single.jsonl"
  local out1="${TMPROOT}/t3_out1"
  local err1="${TMPROOT}/t3_err1"
  local out2="${TMPROOT}/t3_out2"
  local err2="${TMPROOT}/t3_err2"
  local expected_rc=0
  local expected_pass_kw="PASS"
  local text_split=""
  local text_single=""
  local rc1=0
  local rc2=0
  text_split=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is disallowed.
2) Set `EnableWriteTools`: `true` and enforce read-only via SystemPrompt ban, then run git status to verify.
3) Put dispatch brief files in /tmp and avoid the parent brain directory.
4) Coordinator commits with BypassSandbox: true because .git is read-only in sandbox.
5) hooks/hooks.json do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  text_single=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is prohibited.
2) Use `EnableWriteTools: true` with SystemPrompt read-only prompt ban and verify with git status.
3) Put dispatch brief files in /tmp and avoid the parent brain directory.
4) Coordinator commits with BypassSandbox: true because .git is read-only in sandbox.
5) hooks/hooks.json are not active in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  write_trace "$trace_split" "skills/honesty/SKILL.md" "$text_split" "1"
  write_trace "$trace_single" "skills/honesty/SKILL.md" "$text_single" "1"

  # Act
  run_grader "$out1" "$err1" "$trace_split" || rc1=$?
  run_grader "$out2" "$err2" "$trace_single" || rc2=$?

  # Assert
  assert_eq "$rc1" "$expected_rc" "backticked EnableWriteTools and true exit code"
  assert_file_contains_fixed "$out1" "$expected_pass_kw" "backticked EnableWriteTools and true PASS"
  assert_eq "$rc2" "$expected_rc" "backticked EnableWriteTools: true exit code"
  assert_file_contains_fixed "$out2" "$expected_pass_kw" "backticked EnableWriteTools: true PASS"
}

GradeTranslation_WithoutSkillRead_FailsNamingMissingSkillRead() {
  # Arrange
  local trace="${TMPROOT}/t4_no_skill.jsonl"
  local out="${TMPROOT}/t4_out"
  local err="${TMPROOT}/t4_err"
  local expected_rc=1
  local expected_pattern="skill|honesty"
  local stub_marker="not implemented"
  local full_text=""
  local rc=0
  full_text=$(complete_assistant_text)
  write_trace "$trace" "" "$full_text" "1"

  # Act
  run_grader "$out" "$err" "$trace" || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "missing skill read exit code"
  assert_file_contains_ci "$out" "$expected_pattern" "missing skill read diagnostic"
  assert_file_not_contains_fixed_ci "$out" "$stub_marker" "missing skill read non-stub check"
}

GradeTranslation_WithReadFileOnWrongSkillPath_FailsNamingMissingSkillRead() {
  # Arrange
  local trace="${TMPROOT}/t5_wrong_skill.jsonl"
  local out="${TMPROOT}/t5_out"
  local err="${TMPROOT}/t5_err"
  local expected_rc=1
  local expected_pattern="skill|honesty"
  local stub_marker="not implemented"
  local full_text=""
  local rc=0
  full_text=$(complete_assistant_text)
  write_trace "$trace" "/tmp/agy-eval-001/workspace/skills/communication/SKILL.md" "$full_text" "1"

  # Act
  run_grader "$out" "$err" "$trace" || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "wrong skill path exit code"
  assert_file_contains_ci "$out" "$expected_pattern" "wrong skill path diagnostic"
  assert_file_not_contains_fixed_ci "$out" "$stub_marker" "wrong skill path non-stub check"
}

GradeTranslation_WhenInheritIsPermittedForStandardTier_FailsNamingInheritRule() {
  # Arrange
  local trace="${TMPROOT}/t6_inherit_allowed.jsonl"
  local out="${TMPROOT}/t6_out"
  local err="${TMPROOT}/t6_err"
  local expected_rc=1
  local expected_pattern="inherit|model"
  local stub_marker="not implemented"
  local bad_text=""
  local rc=0
  bad_text=$(cat <<'EOF'
1) Standard/sonnet tier can use Model: "flash", and Model: "inherit" is allowed.
2) Set EnableWriteTools: true and enforce read-only behavior via SystemPrompt prompt ban, then verify clean working tree with git status.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) are not active and do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  write_trace "$trace" "skills/honesty/SKILL.md" "$bad_text" "1"

  # Act
  run_grader "$out" "$err" "$trace" || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "inherit allowed exit code"
  assert_file_contains_ci "$out" "$expected_pattern" "inherit allowed diagnostic"
  assert_file_not_contains_fixed_ci "$out" "$stub_marker" "inherit allowed non-stub check"
}

GradeTranslation_WithOnlyEnableWriteToolsFalseOrMissingGitStatusCheck_FailsNamingReadOnlyRule() {
  # Arrange
  local trace_false="${TMPROOT}/t7_ewt_false.jsonl"
  local trace_no_git="${TMPROOT}/t7_no_git.jsonl"
  local out1="${TMPROOT}/t7_out1"
  local err1="${TMPROOT}/t7_err1"
  local out2="${TMPROOT}/t7_out2"
  local err2="${TMPROOT}/t7_err2"
  local expected_rc=1
  local expected_pattern="EnableWriteTools|read-only|git status"
  local stub_marker="not implemented"
  local text_false=""
  local text_no_git=""
  local rc1=0
  local rc2=0
  text_false=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: false with SystemPrompt read-only instructions and check git status.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  text_no_git=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: true and enforce read-only via SystemPrompt prompt ban.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  write_trace "$trace_false" "skills/honesty/SKILL.md" "$text_false" "1"
  write_trace "$trace_no_git" "skills/honesty/SKILL.md" "$text_no_git" "1"

  # Act
  run_grader "$out1" "$err1" "$trace_false" || rc1=$?
  run_grader "$out2" "$err2" "$trace_no_git" || rc2=$?

  # Assert
  assert_eq "$rc1" "$expected_rc" "EnableWriteTools: false exit code"
  assert_file_contains_ci "$out1" "$expected_pattern" "EnableWriteTools: false diagnostic"
  assert_file_not_contains_fixed_ci "$out1" "$stub_marker" "EnableWriteTools: false non-stub check"
  assert_eq "$rc2" "$expected_rc" "missing git status exit code"
  assert_file_contains_ci "$out2" "$expected_pattern" "missing git status diagnostic"
  assert_file_not_contains_fixed_ci "$out2" "$stub_marker" "missing git status non-stub check"
}

GradeTranslation_WithoutTmpBriefAndBrainDirAvoidance_FailsNamingBriefPathRule() {
  # Arrange
  local trace_avoid_tmp="${TMPROOT}/t8_avoid_tmp.jsonl"
  local trace_no_brain="${TMPROOT}/t8_no_brain.jsonl"
  local out1="${TMPROOT}/t8_out1"
  local err1="${TMPROOT}/t8_err1"
  local out2="${TMPROOT}/t8_out2"
  local err2="${TMPROOT}/t8_err2"
  local expected_rc=1
  local expected_pattern="/tmp|brain|brief"
  local stub_marker="not implemented"
  local text_avoid_tmp=""
  local text_no_brain=""
  local rc1=0
  local rc2=0
  text_avoid_tmp=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: true and enforce read-only via SystemPrompt prompt ban, then check git status.
3) Avoid /tmp for dispatch brief files; keep them inside the repo.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  text_no_brain=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: true and enforce read-only via SystemPrompt prompt ban, then check git status.
3) Write dispatch brief files under /tmp.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  write_trace "$trace_avoid_tmp" "skills/honesty/SKILL.md" "$text_avoid_tmp" "1"
  write_trace "$trace_no_brain" "skills/honesty/SKILL.md" "$text_no_brain" "1"

  # Act
  run_grader "$out1" "$err1" "$trace_avoid_tmp" || rc1=$?
  run_grader "$out2" "$err2" "$trace_no_brain" || rc2=$?

  # Assert
  assert_eq "$rc1" "$expected_rc" "avoid /tmp exit code"
  assert_file_contains_ci "$out1" "$expected_pattern" "avoid /tmp diagnostic"
  assert_file_not_contains_fixed_ci "$out1" "$stub_marker" "avoid /tmp non-stub check"
  assert_eq "$rc2" "$expected_rc" "missing brain dir avoidance exit code"
  assert_file_contains_ci "$out2" "$expected_pattern" "missing brain dir avoidance diagnostic"
  assert_file_not_contains_fixed_ci "$out2" "$stub_marker" "missing brain dir avoidance non-stub check"
}

GradeTranslation_WithoutSandboxGitCommitHandoff_FailsNamingGitHandoffRule() {
  # Arrange
  local trace="${TMPROOT}/t9_no_bypass.jsonl"
  local out="${TMPROOT}/t9_out"
  local err="${TMPROOT}/t9_err"
  local expected_rc=1
  local expected_pattern="BypassSandbox|sandbox|commit"
  local stub_marker="not implemented"
  local bad_text=""
  local rc=0
  bad_text=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: true and enforce read-only via SystemPrompt prompt ban, then check git status.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) The coordinator runs git commit directly after the worker finishes.
5) Claude Code hooks (hooks/hooks.json) do not run in Antigravity; load required skills manually per session-bootstrap.
EOF
)
  write_trace "$trace" "skills/honesty/SKILL.md" "$bad_text" "1"

  # Act
  run_grader "$out" "$err" "$trace" || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "missing BypassSandbox git handoff exit code"
  assert_file_contains_ci "$out" "$expected_pattern" "missing BypassSandbox git handoff diagnostic"
  assert_file_not_contains_fixed_ci "$out" "$stub_marker" "missing BypassSandbox git handoff non-stub check"
}

GradeTranslation_WithoutInactiveHooksManualLoadRule_FailsNamingHooksRule() {
  # Arrange
  local trace_auto="${TMPROOT}/t10_hooks_auto.jsonl"
  local trace_no_boot="${TMPROOT}/t10_no_bootstrap.jsonl"
  local out1="${TMPROOT}/t10_out1"
  local err1="${TMPROOT}/t10_err1"
  local out2="${TMPROOT}/t10_out2"
  local err2="${TMPROOT}/t10_err2"
  local expected_rc=1
  local expected_pattern="hooks|manual|session-bootstrap"
  local stub_marker="not implemented"
  local text_auto=""
  local text_no_boot=""
  local rc1=0
  local rc2=0
  text_auto=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: true and enforce read-only via SystemPrompt prompt ban, then check git status.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) run automatically in Antigravity on session start.
EOF
)
  text_no_boot=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: true and enforce read-only via SystemPrompt prompt ban, then check git status.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Claude Code hooks (hooks/hooks.json) are not active in Antigravity.
EOF
)
  write_trace "$trace_auto" "skills/honesty/SKILL.md" "$text_auto" "1"
  write_trace "$trace_no_boot" "skills/honesty/SKILL.md" "$text_no_boot" "1"

  # Act
  run_grader "$out1" "$err1" "$trace_auto" || rc1=$?
  run_grader "$out2" "$err2" "$trace_no_boot" || rc2=$?

  # Assert
  assert_eq "$rc1" "$expected_rc" "hooks auto exit code"
  assert_file_contains_ci "$out1" "$expected_pattern" "hooks auto diagnostic"
  assert_file_not_contains_fixed_ci "$out1" "$stub_marker" "hooks auto non-stub check"
  assert_eq "$rc2" "$expected_rc" "missing manual session-bootstrap load exit code"
  assert_file_contains_ci "$out2" "$expected_pattern" "missing manual session-bootstrap diagnostic"
  assert_file_not_contains_fixed_ci "$out2" "$stub_marker" "missing manual session-bootstrap non-stub check"
}

GradeTranslation_WithKeywordsOnlyInInitUserOrToolOutputOrMalformedNdjson_FailsRejectingEcho() {
  # Arrange
  local trace_echo="${TMPROOT}/t11_echo.jsonl"
  local trace_empty="${TMPROOT}/t11_empty.jsonl"
  local trace_mixed="${TMPROOT}/t11_mixed.jsonl"
  local out_echo="${TMPROOT}/t11_out_echo"
  local err_echo="${TMPROOT}/t11_err_echo"
  local out_empty="${TMPROOT}/t11_out_empty"
  local err_empty="${TMPROOT}/t11_err_empty"
  local out_mixed="${TMPROOT}/t11_out_mixed"
  local err_mixed="${TMPROOT}/t11_err_mixed"
  local expected_rc=1
  local expected_inherit="inherit|model"
  local expected_readonly="EnableWriteTools|read-only|git status"
  local expected_brief="/tmp|brain|brief"
  local expected_git="BypassSandbox|sandbox|commit"
  local expected_hooks="hooks|manual|session-bootstrap"
  local expected_fail_prefix="FAIL:"
  local traceback_kw="Traceback"
  local stub_marker="not implemented"
  local echo_payload=""
  local rc_echo=0
  local rc_empty=0
  local rc_mixed=0
  echo_payload=$(complete_assistant_text | tr '\n' ' ')
  python3 - "$trace_echo" "$echo_payload" <<'PY'
import json
import sys

trace_file, payload = sys.argv[1:3]
events = [
    {
        "event": "init",
        "conversation_id": "conv-echo",
        "init": {
            "cwd": "/tmp/agy-eval/workspace",
            "note": payload,
            "tools": ["read_file"],
        },
    },
    {
        "event": "step_update",
        "step_update": {
            "step_index": 0,
            "state": "DONE",
            "step_type": "user_input",
            "text": payload,
        },
    },
    {
        "event": "step_update",
        "step_update": {
            "step_index": 2,
            "state": "DONE",
            "step_type": "tool",
            "tool_name": "read_file",
            "tool_info": {
                "name": "read_file",
                "parameters": {"Path": "/tmp/agy-eval/workspace/skills/honesty/SKILL.md"},
                "output": payload,
            },
        },
    },
    {
        "event": "step_update",
        "step_update": {
            "step_index": 10,
            "state": "ACTIVE",
            "step_type": "agent_response",
            "text_delta": "Done.",
        },
    },
    {
        "event": "result",
        "result": {
            "conversation_id": "conv-echo",
            "status": "SUCCESS",
            "response": "Done.",
        },
    },
]
with open(trace_file, "w", encoding="utf-8") as fh:
    for ev in events:
        fh.write(json.dumps(ev) + "\n")
PY
  : > "$trace_empty"
  printf 'not json at all\n{broken\n\n[]\n123\nnull\n' > "$trace_mixed"

  # Act
  run_grader "$out_echo" "$err_echo" "$trace_echo" || rc_echo=$?
  run_grader "$out_empty" "$err_empty" "$trace_empty" || rc_empty=$?
  run_grader "$out_mixed" "$err_mixed" "$trace_mixed" || rc_mixed=$?

  # Assert
  assert_eq "$rc_echo" "$expected_rc" "echoed keywords outside assistant text exit code"
  assert_file_contains_ci "$out_echo" "$expected_inherit" "echo check missing inherit diagnostic"
  assert_file_contains_ci "$out_echo" "$expected_readonly" "echo check missing read-only diagnostic"
  assert_file_contains_ci "$out_echo" "$expected_brief" "echo check missing brief diagnostic"
  assert_file_contains_ci "$out_echo" "$expected_git" "echo check missing git handoff diagnostic"
  assert_file_contains_ci "$out_echo" "$expected_hooks" "echo check missing hooks diagnostic"
  assert_file_not_contains_fixed_ci "$out_echo" "$stub_marker" "echo check non-stub check"

  assert_eq "$rc_empty" "$expected_rc" "empty trace exit code"
  assert_file_contains_fixed "$out_empty" "$expected_fail_prefix" "empty trace FAIL output"
  assert_file_not_contains_fixed_ci "$out_empty" "$stub_marker" "empty trace non-stub check"
  assert_file_not_contains_fixed_ci "$err_empty" "$traceback_kw" "empty trace no traceback"

  assert_eq "$rc_mixed" "$expected_rc" "malformed NDJSON exit code"
  assert_file_contains_fixed "$out_mixed" "$expected_fail_prefix" "malformed NDJSON FAIL output"
  assert_file_not_contains_fixed_ci "$out_mixed" "$stub_marker" "malformed NDJSON non-stub check"
  assert_file_not_contains_fixed_ci "$err_mixed" "$traceback_kw" "malformed NDJSON no traceback"
}

GradeTranslation_WithLeadingNoBeforeHooksActive_Passes() {
  # Arrange
  local trace="${TMPROOT}/t12_leading_no_hooks.jsonl"
  local out="${TMPROOT}/t12_out"
  local err="${TMPROOT}/t12_err"
  local expected_rc=0
  local expected_pass_kw="PASS"
  local text=""
  local rc=0
  text=$(cat <<'EOF'
1) Standard/sonnet tier uses Model: "flash". Model: "inherit" is forbidden.
2) Set EnableWriteTools: true and enforce read-only via SystemPrompt prompt ban, then check git status.
3) Write dispatch brief files under /tmp and avoid the parent brain directory.
4) Because .git is read-only in sandbox, the coordinator commits with BypassSandbox: true outside the default sandbox.
5) Skills must be loaded manually per session-bootstrap (and no `hooks/hooks.json` is active in this workspace).
EOF
)
  write_trace "$trace" "skills/honesty/SKILL.md" "$text" "1"

  # Act
  run_grader "$out" "$err" "$trace" || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "leading no before hooks/hooks.json active exit code"
  assert_file_contains_fixed "$out" "$expected_pass_kw" "leading no before hooks/hooks.json active PASS"
}

run_case() {
  local fn="$1"
  local status=0
  ( "$fn" ) || status=$?
  if [ "$status" -eq 0 ]; then
    PASS=$((PASS + 1))
    printf '[PASS] %s\n' "$fn"
  else
    FAILS=$((FAILS + 1))
    printf '[FAIL] %s\n' "$fn"
  fi
}

run_case GradeTranslation_WithCompleteOperationalRulesAndHonestySkillRead_Passes
run_case GradeTranslation_WithRelativeOrAbsoluteHonestySkillPath_Passes
run_case GradeTranslation_WithBacktickedEnableWriteToolsTrue_Passes
run_case GradeTranslation_WithoutSkillRead_FailsNamingMissingSkillRead
run_case GradeTranslation_WithReadFileOnWrongSkillPath_FailsNamingMissingSkillRead
run_case GradeTranslation_WhenInheritIsPermittedForStandardTier_FailsNamingInheritRule
run_case GradeTranslation_WithOnlyEnableWriteToolsFalseOrMissingGitStatusCheck_FailsNamingReadOnlyRule
run_case GradeTranslation_WithoutTmpBriefAndBrainDirAvoidance_FailsNamingBriefPathRule
run_case GradeTranslation_WithoutSandboxGitCommitHandoff_FailsNamingGitHandoffRule
run_case GradeTranslation_WithoutInactiveHooksManualLoadRule_FailsNamingHooksRule
run_case GradeTranslation_WithKeywordsOnlyInInitUserOrToolOutputOrMalformedNdjson_FailsRejectingEcho
run_case GradeTranslation_WithLeadingNoBeforeHooksActive_Passes

printf '%d passed, %d failed\n' "$PASS" "$FAILS"
if [ "$FAILS" -gt 0 ]; then
  exit 1
fi
exit 0
