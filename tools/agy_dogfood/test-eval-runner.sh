#!/usr/bin/env bash
# Unit and fixture tests for tools/agy_dogfood/eval-translation.sh.
# Run: bash tools/agy_dogfood/test-eval-runner.sh  (exit 0 all pass, 1 any fail)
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
  )
  local stem=""
  local token=""
  local rc=0
  create_fake_repo "$repo"
  cat > "$fake_agy" <<EOF
#!/usr/bin/env bash
for a in "\$@"; do
  case "\$a" in
    -p=*)
      printf '%s\n' "\${a#-p=}" > "${prompt_file}"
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

printf '%d passed, %d failed\n' "$PASS" "$FAILS"
if [ "$FAILS" -gt 0 ]; then
  exit 1
fi
exit 0
