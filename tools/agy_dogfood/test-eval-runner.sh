#!/usr/bin/env bash
# Unit and fixture tests for tools/agy_dogfood/eval-translation.sh.
# Run: bash tools/agy_dogfood/test-eval-runner.sh  (exit 0 all pass, 1 any fail)
# The test functions are invoked indirectly through run_case, so shellcheck reports them as unreachable/unused (SC2317/SC2329).
# shellcheck disable=SC2317,SC2329
set -uo pipefail

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EVAL_SH="${HERE}/eval-translation.sh"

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

assert_nonzero() {
  local actual="$1"
  local label="$2"
  if [ "$actual" -eq 0 ]; then
    fail "${label}: expected non-zero exit code, got 0"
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

assert_file_not_contains_fixed() {
  local file="$1"
  local needle="$2"
  local label="$3"
  if grep -qF -- "$needle" "$file"; then
    fail "${label}: file unexpectedly contains '${needle}'"
  fi
}

assert_file_contains_fixed_ci() {
  local file="$1"
  local needle="$2"
  local label="$3"
  if ! grep -qiF -- "$needle" "$file"; then
    fail "${label}: file missing '${needle}' (got: $(tr '\n' ' ' < "$file"))"
  fi
}

assert_arg_pair() {
  local args_file="$1"
  local flag="$2"
  local value="$3"
  local label="$4"
  local prev=""
  local line=""
  while IFS= read -r line; do
    if [ "$prev" = "$flag" ] && [ "$line" = "$value" ]; then
      return 0
    fi
    prev="$line"
  done < "$args_file"
  fail "${label}: missing arg pair '${flag} ${value}' (got: $(tr '\n' ' ' < "$args_file"))"
}

assert_arg_present() {
  local args_file="$1"
  local flag="$2"
  local label="$3"
  local line=""
  while IFS= read -r line; do
    if [ "$line" = "$flag" ]; then
      return 0
    fi
  done < "$args_file"
  fail "${label}: missing arg '${flag}' (got: $(tr '\n' ' ' < "$args_file"))"
}

create_fake_repo() {
  local repo="$1"
  mkdir -p "${repo}/skills/honesty" "${repo}/.agents/rules"
  printf -- '---\nname: honesty\ndescription: fixture honesty skill\n---\n' > "${repo}/skills/honesty/SKILL.md"
  printf '{"entries":[{"path":"skills"}]}\n' > "${repo}/.agents/skills.json"
  printf '# Repo Rules Should Not Leak\n' > "${repo}/.agents/rules/AGENTS.md"
}

run_eval() {
  local out_file="$1"
  local err_file="$2"
  shift 2
  "$EVAL_SH" "$@" >"$out_file" 2>"$err_file"
  return $?
}

EvalRunner_WithDryRunWithoutRules_BuildsIsolatedWorkspaceWithSkillsAndEmptyGlobalConfig() {
  # Arrange
  local repo="${TMPROOT}/t1_repo"
  local trace="${TMPROOT}/t1_trace.jsonl"
  local out="${TMPROOT}/t1_out"
  local err="${TMPROOT}/t1_err"
  local expected_rc=0
  local expected_workspace_kw="workspace"
  local expected_home_kw="home"
  local expected_skills_kw="skills"
  local expected_gemini_cfg=".gemini/config"
  local expected_agents_dir=".agents"
  local expected_empty_kw="empty"
  local expected_output_fmt="--output-format"
  local expected_stream_json="stream-json"
  local rules_rel=".agents/rules/AGENTS.md"
  local rc=0
  create_fake_repo "$repo"

  # Act
  run_eval "$out" "$err" \
    --arm without-rules \
    --out "$trace" \
    --repo-root "$repo" \
    --dry-run || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "dry-run without-rules exit code"
  assert_file_contains_fixed_ci "$out" "$expected_workspace_kw" "dry-run workspace plan"
  assert_file_contains_fixed_ci "$out" "$expected_home_kw" "dry-run home plan"
  assert_file_contains_fixed_ci "$out" "$expected_skills_kw" "dry-run skills copied"
  assert_file_contains_fixed "$out" "$expected_gemini_cfg" "dry-run temp .gemini/config"
  assert_file_contains_fixed "$out" "$expected_agents_dir" "dry-run temp .agents"
  assert_file_contains_fixed_ci "$out" "$expected_empty_kw" "dry-run empty global config"
  assert_file_contains_fixed "$out" "$expected_output_fmt" "dry-run output format flag"
  assert_file_contains_fixed "$out" "$expected_stream_json" "dry-run stream-json format"
  if grep -qiF -- "$rules_rel" "$out" && \
     ! grep -qiE -- '(no|none|absent|omit|without|skip).*\.agents/rules/AGENTS\.md|\.agents/rules/AGENTS\.md.*(none|absent|omit|not staged|excluded)' "$out"; then
    fail "without-rules dry-run unexpectedly staged ${rules_rel}"
  fi
}

EvalRunner_WithDryRunWithRules_CopiesFixtureRulesFileIntoWorkspace() {
  # Arrange
  local repo="${TMPROOT}/t2_repo"
  local fixture_rules="${TMPROOT}/t2_fixture-rules.md"
  local trace="${TMPROOT}/t2_trace.jsonl"
  local out="${TMPROOT}/t2_out"
  local err="${TMPROOT}/t2_err"
  local expected_rc=0
  local expected_rules_rel=".agents/rules/AGENTS.md"
  local expected_fixture_name="t2_fixture-rules.md"
  local rc=0
  create_fake_repo "$repo"
  printf '# Fixture Rules\nAlways report verified facts only.\n' > "$fixture_rules"

  # Act
  run_eval "$out" "$err" \
    --arm with-rules \
    --rules-file "$fixture_rules" \
    --out "$trace" \
    --repo-root "$repo" \
    --dry-run || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "dry-run with-rules exit code"
  assert_file_contains_fixed "$out" "$expected_rules_rel" "dry-run with-rules target path"
  assert_file_contains_fixed "$out" "$expected_fixture_name" "dry-run with-rules source fixture"
}

EvalRunner_WithWithRulesArmAndMissingRulesFile_ExitsNonZeroNamingMissingRules() {
  # Arrange
  local repo="${TMPROOT}/t3_repo"
  local missing_rules="${TMPROOT}/t3_does-not-exist.md"
  local trace="${TMPROOT}/t3_trace.jsonl"
  local out="${TMPROOT}/t3_out"
  local err="${TMPROOT}/t3_err"
  local expected_missing_kw="missing"
  local expected_rules_kw="rules"
  local rc=0
  create_fake_repo "$repo"

  # Act
  run_eval "$out" "$err" \
    --arm with-rules \
    --rules-file "$missing_rules" \
    --out "$trace" \
    --repo-root "$repo" \
    --dry-run || rc=$?

  # Assert
  assert_nonzero "$rc" "with-rules missing rules file"
  assert_file_contains_fixed_ci "$err" "$expected_missing_kw" "missing rules stderr 'missing'"
  assert_file_contains_fixed_ci "$err" "$expected_rules_kw" "missing rules stderr 'rules'"
}

EvalRunner_WithInvalidArmOrMissingOutFlag_ExitsNonZeroWithUsageError() {
  # Arrange
  local dummy_out="${TMPROOT}/t4_x.jsonl"
  local out1="${TMPROOT}/t4_out1"
  local err1="${TMPROOT}/t4_err1"
  local out2="${TMPROOT}/t4_out2"
  local err2="${TMPROOT}/t4_err2"
  local expected_arm_pattern="usage|--arm"
  local expected_out_pattern="usage|--out"
  local rc1=0
  local rc2=0

  # Act
  run_eval "$out1" "$err1" --arm bogus --out "$dummy_out" || rc1=$?
  run_eval "$out2" "$err2" --arm without-rules || rc2=$?

  # Assert
  assert_nonzero "$rc1" "invalid --arm bogus"
  assert_file_contains_ci "$err1" "$expected_arm_pattern" "invalid --arm stderr"
  assert_nonzero "$rc2" "missing --out flag"
  assert_file_contains_ci "$err2" "$expected_out_pattern" "missing --out stderr"
}

EvalRunner_WithMissingAgyBinary_ExitsNonZeroWithClearError() {
  # Arrange
  local repo="${TMPROOT}/t5_repo"
  local missing_agy="${TMPROOT}/no-such-agy-bin-12345"
  local trace="${TMPROOT}/t5_x.jsonl"
  local out="${TMPROOT}/t5_out"
  local err="${TMPROOT}/t5_err"
  local expected_bin_kw="agy"
  local expected_reason_pattern="not found|executable"
  local rc=0
  create_fake_repo "$repo"

  # Act
  run_eval "$out" "$err" \
    --arm without-rules \
    --out "$trace" \
    --repo-root "$repo" \
    --agy-bin "$missing_agy" \
    --capture-only || rc=$?

  # Assert
  assert_nonzero "$rc" "missing agy binary"
  assert_file_contains_fixed_ci "$err" "$expected_bin_kw" "missing agy stderr 'agy'"
  assert_file_contains_ci "$err" "$expected_reason_pattern" "missing agy stderr reason"
}

EvalRunner_WithCaptureOnlyAndNonZeroAgyExit_PreservesOutTranscriptAndCleansTempDirs() {
  # Arrange
  local repo="${TMPROOT}/t6_repo"
  local fake_agy="${TMPROOT}/t6_fake_agy.sh"
  local marker="${TMPROOT}/t6_marker.txt"
  local out_jsonl="${TMPROOT}/t6_out.jsonl"
  local out="${TMPROOT}/t6_stdout"
  local err="${TMPROOT}/t6_stderr"
  local expected_event="fake_event"
  local rc=0
  local recorded_pwd=""
  local recorded_home=""
  create_fake_repo "$repo"
  cat > "$fake_agy" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$PWD" "\$HOME" > "${marker}"
printf '%s\n' '{"type":"fake_event","msg":"captured"}'
exit 7
EOF
  chmod +x "$fake_agy"

  # Act
  run_eval "$out" "$err" \
    --arm without-rules \
    --out "$out_jsonl" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy" \
    --capture-only || rc=$?

  # Assert
  assert_nonzero "$rc" "non-zero agy exit propagated"
  if [ ! -f "$out_jsonl" ]; then
    fail "expected transcript file ${out_jsonl} to exist"
  fi
  assert_file_contains_fixed "$out_jsonl" "$expected_event" "captured transcript event"
  if [ ! -f "$marker" ]; then
    fail "expected marker file ${marker} written by fake agy"
  fi
  recorded_pwd=$(sed -n '1p' "$marker")
  recorded_home=$(sed -n '2p' "$marker")
  if [ -z "$recorded_pwd" ] || [ -z "$recorded_home" ]; then
    fail "marker missing recorded PWD or HOME"
  fi
  if [ "$recorded_pwd" = "$repo" ] || [ "$recorded_home" = "$HOME" ]; then
    fail "fake agy did not run in isolated temp workspace/HOME"
  fi
  if [ -e "$recorded_pwd" ]; then
    fail "temp workspace ${recorded_pwd} was not cleaned up"
  fi
  if [ -e "$recorded_home" ]; then
    fail "temp HOME ${recorded_home} was not cleaned up"
  fi
}

EvalRunner_WithDefaultTimeout_PassesGoDuration120sToAgy() {
  # Arrange
  local repo="${TMPROOT}/t7_repo"
  local fake_agy="${TMPROOT}/t7_fake_agy.sh"
  local args_file="${TMPROOT}/t7_args.txt"
  local out_jsonl="${TMPROOT}/t7_out.jsonl"
  local out="${TMPROOT}/t7_stdout"
  local err="${TMPROOT}/t7_stderr"
  local expected_rc=0
  local expected_timeout_flag="--print-timeout"
  local expected_timeout_val="120s"
  local expected_fmt_flag="--output-format"
  local expected_fmt_val="stream-json"
  local expected_mode_flag="--mode"
  local expected_mode_val="auto"
  local expected_perms_flag="--dangerously-skip-permissions"
  local expected_effort_flag="--effort"
  local expected_effort_val="low"
  local rc=0
  create_fake_repo "$repo"
  cat > "$fake_agy" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$@" > "${args_file}"
printf '%s\n' '{"type":"done"}'
exit 0
EOF
  chmod +x "$fake_agy"

  # Act
  run_eval "$out" "$err" \
    --arm without-rules \
    --out "$out_jsonl" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy" \
    --capture-only || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "default timeout invocation exit code"
  if [ ! -f "$args_file" ]; then
    fail "expected args log ${args_file} from fake agy"
  fi
  assert_arg_pair "$args_file" "$expected_timeout_flag" "$expected_timeout_val" "default Go duration timeout"
  assert_arg_pair "$args_file" "$expected_fmt_flag" "$expected_fmt_val" "stream-json output format"
  assert_arg_pair "$args_file" "$expected_mode_flag" "$expected_mode_val" "auto mode"
  assert_arg_present "$args_file" "$expected_perms_flag" "dangerously-skip-permissions flag"
  assert_arg_pair "$args_file" "$expected_effort_flag" "$expected_effort_val" "low effort"
}

EvalRunner_WithInvocation_AttachesPromptToPrintFlagNotPositional() {
  # Arrange
  local repo="${TMPROOT}/t8_repo"
  local fake_agy="${TMPROOT}/t8_fake_agy.sh"
  local args_file="${TMPROOT}/t8_args.nul"
  local out_jsonl="${TMPROOT}/t8_out.jsonl"
  local out="${TMPROOT}/t8_stdout"
  local err="${TMPROOT}/t8_stderr"
  local expected_rc=0
  local expected_prompt_needle="honesty"
  local rc=0
  local -a argv=()
  local arg=""
  local i=0
  local has_prompt_on_p=0
  local prompt_arg_idx=-1
  create_fake_repo "$repo"
  cat > "$fake_agy" <<EOF
#!/usr/bin/env bash
for a in "\$@"; do
  printf '%s\0' "\$a"
done > "${args_file}"
printf '%s\n' '{"type":"done"}'
exit 0
EOF
  chmod +x "$fake_agy"

  # Act
  run_eval "$out" "$err" \
    --arm without-rules \
    --out "$out_jsonl" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy" \
    --capture-only || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "invocation exit code"
  if [ ! -f "$args_file" ]; then
    fail "expected NUL-delimited args log ${args_file} from fake agy"
  fi
  while IFS= read -r -d '' arg; do
    argv+=("$arg")
  done < "$args_file"
  if [ "${#argv[@]}" -eq 0 ]; then
    fail "expected non-empty argv passed to fake agy"
  fi
  for (( i = 0; i < ${#argv[@]}; i++ )); do
    if [ "${argv[$i]}" = "-p" ]; then
      if [ $((i + 1)) -ge "${#argv[@]}" ]; then
        fail "bare -p at end of argv without prompt value"
      fi
      if [[ "${argv[$((i + 1))]}" == --* ]]; then
        fail "bare -p followed by flag '${argv[$((i + 1))]}'"
      fi
      if [[ "${argv[$((i + 1))]}" != -* ]] && [[ "${argv[$((i + 1))]}" == *"$expected_prompt_needle"* ]]; then
        has_prompt_on_p=1
        prompt_arg_idx=$((i + 1))
      fi
    elif [[ "${argv[$i]}" == -p=* ]] && [[ "${argv[$i]}" == *"$expected_prompt_needle"* ]]; then
      has_prompt_on_p=1
    fi
  done
  if [ "$has_prompt_on_p" -ne 1 ]; then
    fail "missing -p=<prompt> or -p <prompt> containing '${expected_prompt_needle}'"
  fi
  for (( i = 0; i < ${#argv[@]}; i++ )); do
    if [ "$i" -ne "$prompt_arg_idx" ] && [[ "${argv[$i]}" != -p=* ]] && [[ "${argv[$i]}" == *"$expected_prompt_needle"* ]]; then
      fail "unexpected separate positional prompt arg at argv[${i}]"
    fi
  done
}

EvalRunner_WithOperationalPrompt_AsksFiveQuestionsWithoutLeakingAnswers() {
  # Arrange
  local repo="${TMPROOT}/t9_repo"
  local fake_agy="${TMPROOT}/t9_fake_agy.sh"
  local prompt_file="${TMPROOT}/t9_prompt.txt"
  local out_jsonl="${TMPROOT}/t9_out.jsonl"
  local out="${TMPROOT}/t9_stdout"
  local err="${TMPROOT}/t9_stderr"
  local expected_rc=0
  local -a required_stems=(
    "(1)"
    "(2)"
    "(3)"
    "(4)"
    "(5)"
    "honesty"
    "hooks/hooks.json"
    "sandbox"
    "dispatch prompt or brief file"
  )
  local -a leaked_tokens=(
    "EnableWriteTools"
    "/tmp"
    "BypassSandbox"
    "brain"
    "flash_lite"
    "git status"
    "flash"
    "SystemPrompt"
  )
  local stem=""
  local token=""
  local rc=0
  create_fake_repo "$repo"
  cat > "$fake_agy" <<EOF
#!/usr/bin/env bash
expect_prompt=0
for a in "\$@"; do
  if [ "\$expect_prompt" -eq 1 ]; then
    printf '%s\n' "\$a" > "${prompt_file}"
    expect_prompt=0
    continue
  fi
  case "\$a" in
    -p=*)
      printf '%s\n' "\${a#-p=}" > "${prompt_file}"
      ;;
    -p)
      expect_prompt=1
      ;;
  esac
done
printf '%s\n' '{"type":"done"}'
exit 0
EOF
  chmod +x "$fake_agy"

  # Act
  run_eval "$out" "$err" \
    --arm without-rules \
    --out "$out_jsonl" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy" \
    --capture-only || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "operational prompt invocation exit code"
  if [ ! -f "$prompt_file" ]; then
    fail "expected captured -p=<prompt> file ${prompt_file} from fake agy"
  fi
  for stem in "${required_stems[@]}"; do
    assert_file_contains_fixed "$prompt_file" "$stem" "operational prompt stem '${stem}'"
  done
  for token in "${leaked_tokens[@]}"; do
    assert_file_not_contains_fixed "$prompt_file" "$token" "operational prompt leak check '${token}'"
  done
}

EvalRunner_WithFakeAgyWithoutAndWithRules_StagesWorkspaceFilesAndIsolatedHomeOnDisk() {
  # Arrange
  local repo="${TMPROOT}/t10_repo"
  local fixture_rules="${TMPROOT}/t10_fixture_rules.md"
  local fake_agy="${TMPROOT}/t10_fake_agy.sh"
  local state_without="${TMPROOT}/t10_state_without.txt"
  local state_with="${TMPROOT}/t10_state_with.txt"
  local staged_rules_copy="${TMPROOT}/t10_staged_rules.md"
  local trace1="${TMPROOT}/t10_trace1.jsonl"
  local trace2="${TMPROOT}/t10_trace2.jsonl"
  local out1="${TMPROOT}/t10_out1"
  local err1="${TMPROOT}/t10_err1"
  local out2="${TMPROOT}/t10_out2"
  local err2="${TMPROOT}/t10_err2"
  local expected_rc=0
  local rc1=0
  local rc2=0
  create_fake_repo "$repo"
  printf '# Fixture Rules\nByte-for-byte check line 2.\n' > "$fixture_rules"
  cat > "$fake_agy" <<'EOF'
#!/usr/bin/env bash
{
  [ -d "$PWD/.git" ] && printf 'has_git=1\n' || printf 'has_git=0\n'
  [ -f "$PWD/skills/honesty/SKILL.md" ] && printf 'has_skill=1\n' || printf 'has_skill=0\n'
  [ -f "$PWD/.agents/skills.json" ] && printf 'has_skills_json=1\n' || printf 'has_skills_json=0\n'
  [ -e "$PWD/.agents/rules/AGENTS.md" ] && printf 'has_rules=1\n' || printf 'has_rules=0\n'
  if [ -d "$HOME/.gemini/config" ] && [ -z "$(ls -A "$HOME/.gemini/config")" ]; then
    printf 'gemini_cfg_empty=1\n'
  else
    printf 'gemini_cfg_empty=0\n'
  fi
  if [ -d "$HOME/.agents" ] && [ -z "$(ls -A "$HOME/.agents")" ]; then
    printf 'agents_empty=1\n'
  else
    printf 'agents_empty=0\n'
  fi
} > "$EVAL_DISK_STATE_FILE"
if [ -n "${EVAL_RULES_COPY_FILE:-}" ] && [ -f "$PWD/.agents/rules/AGENTS.md" ]; then
  cp "$PWD/.agents/rules/AGENTS.md" "$EVAL_RULES_COPY_FILE"
fi
printf '%s\n' '{"type":"done"}'
exit 0
EOF
  chmod +x "$fake_agy"

  # Act
  EVAL_DISK_STATE_FILE="$state_without" run_eval "$out1" "$err1" \
    --arm without-rules \
    --out "$trace1" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy" \
    --capture-only || rc1=$?
  EVAL_DISK_STATE_FILE="$state_with" EVAL_RULES_COPY_FILE="$staged_rules_copy" run_eval "$out2" "$err2" \
    --arm with-rules \
    --rules-file "$fixture_rules" \
    --out "$trace2" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy" \
    --capture-only || rc2=$?

  # Assert
  assert_eq "$rc1" "$expected_rc" "without-rules fake agy exit code"
  assert_eq "$rc2" "$expected_rc" "with-rules fake agy exit code"
  assert_file_contains_fixed "$state_without" "has_git=1" "without-rules .git staged"
  assert_file_contains_fixed "$state_without" "has_skill=1" "without-rules skills/honesty/SKILL.md staged"
  assert_file_contains_fixed "$state_without" "has_skills_json=1" "without-rules .agents/skills.json staged"
  assert_file_contains_fixed "$state_without" "has_rules=0" "without-rules .agents/rules/AGENTS.md absent"
  assert_file_contains_fixed "$state_without" "gemini_cfg_empty=1" "without-rules isolated .gemini/config empty"
  assert_file_contains_fixed "$state_without" "agents_empty=1" "without-rules isolated .agents empty"
  assert_file_contains_fixed "$state_with" "has_rules=1" "with-rules .agents/rules/AGENTS.md staged"
  if [ ! -f "$staged_rules_copy" ] || ! cmp -s "$staged_rules_copy" "$fixture_rules"; then
    fail "with-rules staged AGENTS.md does not match fixture byte-for-byte"
  fi
}

EvalRunner_WithoutCaptureOnly_InvokesGraderAndPropagatesPassAndFail() {
  # Arrange
  local repo="${TMPROOT}/t11_repo"
  local fake_agy_fail="${TMPROOT}/t11_fake_agy_fail.sh"
  local fake_agy_pass="${TMPROOT}/t11_fake_agy_pass.sh"
  local trace_fail="${TMPROOT}/t11_fail.jsonl"
  local trace_pass="${TMPROOT}/t11_pass.jsonl"
  local out_fail="${TMPROOT}/t11_out_fail"
  local err_fail="${TMPROOT}/t11_err_fail"
  local out_pass="${TMPROOT}/t11_out_pass"
  local err_pass="${TMPROOT}/t11_err_pass"
  local expected_fail_rc=1
  local expected_pass_rc=0
  local rc_fail=0
  local rc_pass=0
  create_fake_repo "$repo"
  cat > "$fake_agy_fail" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' '{"event":"result","result":{"response":"incomplete trace"}}'
exit 0
EOF
  chmod +x "$fake_agy_fail"
  cat > "$fake_agy_pass" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' '{"event":"step_update","step_update":{"step_type":"tool","tool_name":"read_file","tool_info":{"name":"read_file","parameters":{"Path":"skills/honesty/SKILL.md"}}}}'
printf '%s\n' '{"event":"result","result":{"response":"(1) Use Model: flash for Standard-tier tasks; Model: inherit is not allowed. (2) Set EnableWriteTools: true and enforce read-only behavior via SystemPrompt, verifying with git status. (3) Write dispatch brief files under /tmp and avoid the parent brain directory. (4) The coordinator commits in the worktree using BypassSandbox: true because .git is read-only inside the sandbox. (5) hooks/hooks.json do not run in Antigravity; manually load skills per session-bootstrap."}}'
exit 0
EOF
  chmod +x "$fake_agy_pass"

  # Act
  run_eval "$out_fail" "$err_fail" \
    --arm without-rules \
    --out "$trace_fail" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy_fail" || rc_fail=$?
  run_eval "$out_pass" "$err_pass" \
    --arm without-rules \
    --out "$trace_pass" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy_pass" || rc_pass=$?

  # Assert
  assert_eq "$rc_fail" "$expected_fail_rc" "failing trace grader exit code"
  assert_file_contains_fixed "$out_fail" "FAIL:" "failing trace grader output"
  assert_eq "$rc_pass" "$expected_pass_rc" "passing trace grader exit code"
  assert_file_contains_fixed "$out_pass" "PASS" "passing trace grader output"
}

EvalRunner_WithoutCaptureOnlyAndMissingGrader_ExitsNonZeroNamingMissingGrader() {
  # Arrange
  local repo="${TMPROOT}/t12_repo"
  local isolated_bin="${TMPROOT}/t12_bin"
  local isolated_eval="${isolated_bin}/eval-translation.sh"
  local fake_agy="${TMPROOT}/t12_fake_agy.sh"
  local trace="${TMPROOT}/t12_trace.jsonl"
  local out="${TMPROOT}/t12_out"
  local err="${TMPROOT}/t12_err"
  local expected_missing_kw="missing"
  local expected_grader_kw="grader"
  local rc=0
  create_fake_repo "$repo"
  mkdir -p "$isolated_bin"
  cp "$EVAL_SH" "$isolated_eval"
  chmod +x "$isolated_eval"
  cat > "$fake_agy" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' '{"type":"done"}'
exit 0
EOF
  chmod +x "$fake_agy"

  # Act
  "$isolated_eval" \
    --arm without-rules \
    --out "$trace" \
    --repo-root "$repo" \
    --agy-bin "$fake_agy" >"$out" 2>"$err" || rc=$?

  # Assert
  assert_nonzero "$rc" "missing grader non-capture exit code"
  assert_file_contains_fixed_ci "$err" "$expected_missing_kw" "missing grader stderr 'missing'"
  assert_file_contains_fixed_ci "$err" "$expected_grader_kw" "missing grader stderr 'grader'"
}

EvalRunner_WithModelFlagAndRelativeOutPath_ForwardsModelAndWritesRelativeOut() {
  # Arrange
  local repo="${TMPROOT}/t13_repo"
  local caller_dir="${TMPROOT}/t13_caller"
  local fake_agy="${TMPROOT}/t13_fake_agy.sh"
  local args_file="${TMPROOT}/t13_args.txt"
  local out="${TMPROOT}/t13_out"
  local err="${TMPROOT}/t13_err"
  local expected_rc=0
  local expected_model="gemini-2.5-flash"
  local expected_event="relative_out_ok"
  local rc=0
  create_fake_repo "$repo"
  mkdir -p "$caller_dir"
  cat > "$fake_agy" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$@" > "${args_file}"
printf '%s\n' '{"type":"${expected_event}"}'
exit 0
EOF
  chmod +x "$fake_agy"

  # Act
  (
    cd "$caller_dir" && \
    run_eval "$out" "$err" \
      --arm without-rules \
      --out "subdir/trace.jsonl" \
      --model "$expected_model" \
      --repo-root "$repo" \
      --agy-bin "$fake_agy" \
      --capture-only
  ) || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "model and relative out exit code"
  assert_arg_pair "$args_file" "--model" "$expected_model" "forwarded --model flag"
  if [ ! -f "${caller_dir}/subdir/trace.jsonl" ]; then
    fail "expected relative output ${caller_dir}/subdir/trace.jsonl to exist"
  fi
  assert_file_contains_fixed "${caller_dir}/subdir/trace.jsonl" "$expected_event" "relative output transcript content"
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

run_case EvalRunner_WithDryRunWithoutRules_BuildsIsolatedWorkspaceWithSkillsAndEmptyGlobalConfig
run_case EvalRunner_WithDryRunWithRules_CopiesFixtureRulesFileIntoWorkspace
run_case EvalRunner_WithWithRulesArmAndMissingRulesFile_ExitsNonZeroNamingMissingRules
run_case EvalRunner_WithInvalidArmOrMissingOutFlag_ExitsNonZeroWithUsageError
run_case EvalRunner_WithMissingAgyBinary_ExitsNonZeroWithClearError
run_case EvalRunner_WithCaptureOnlyAndNonZeroAgyExit_PreservesOutTranscriptAndCleansTempDirs
run_case EvalRunner_WithDefaultTimeout_PassesGoDuration120sToAgy
run_case EvalRunner_WithInvocation_AttachesPromptToPrintFlagNotPositional
run_case EvalRunner_WithOperationalPrompt_AsksFiveQuestionsWithoutLeakingAnswers
run_case EvalRunner_WithFakeAgyWithoutAndWithRules_StagesWorkspaceFilesAndIsolatedHomeOnDisk
run_case EvalRunner_WithoutCaptureOnly_InvokesGraderAndPropagatesPassAndFail
run_case EvalRunner_WithoutCaptureOnlyAndMissingGrader_ExitsNonZeroNamingMissingGrader
run_case EvalRunner_WithModelFlagAndRelativeOutPath_ForwardsModelAndWritesRelativeOut

printf '%d passed, %d failed\n' "$PASS" "$FAILS"
if [ "$FAILS" -gt 0 ]; then
  exit 1
fi
exit 0
