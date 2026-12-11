#!/usr/bin/env bash
# Unit and fixture tests for tools/agy_dogfood/validate.sh.
# Run: bash tools/agy_dogfood/test-validate.sh  (exit 0 all pass, 1 any fail)
set -uo pipefail

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
VALIDATE_SH="${HERE}/validate.sh"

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

assert_stderr_contains_ci() {
  local err_file="$1"
  local pattern="$2"
  local label="$3"
  if ! grep -qiE -- "$pattern" "$err_file"; then
    fail "${label}: stderr did not match /${pattern}/i (got: $(tr '\n' ' ' < "$err_file"))"
  fi
}

assert_stderr_contains_fixed_ci() {
  local err_file="$1"
  local needle="$2"
  local label="$3"
  if ! grep -qiF -- "$needle" "$err_file"; then
    fail "${label}: stderr missing '${needle}' (got: $(tr '\n' ' ' < "$err_file"))"
  fi
}

assert_stderr_contains_fixed() {
  local err_file="$1"
  local needle="$2"
  local label="$3"
  if ! grep -qF -- "$needle" "$err_file"; then
    fail "${label}: stderr missing '${needle}' (got: $(tr '\n' ' ' < "$err_file"))"
  fi
}

populate_skills_dir() {
  local target_dir="$1"
  local count="$2"
  local i
  mkdir -p "$target_dir"
  for i in $(seq -w 1 "$count"); do
    mkdir -p "${target_dir}/skill${i}"
    printf -- '---\nname: skill%s\ndescription: fixture skill %s\n---\n' "$i" "$i" > "${target_dir}/skill${i}/SKILL.md"
  done
}

create_valid_workspace() {
  local ws="$1"
  local skills_rel="$2"
  local count="$3"
  mkdir -p "${ws}/.agents"
  printf '{"entries":[{"path":"%s"}]}\n' "$skills_rel" > "${ws}/.agents/skills.json"
  populate_skills_dir "${ws}/${skills_rel}" "$count"
}

init_git_workspace() {
  local repo="$1"
  create_valid_workspace "$repo" "skills" 43
  printf '# Repo Agents\n' > "${repo}/AGENTS.md"
  git -C "$repo" init -q
  git -C "$repo" symbolic-ref HEAD refs/heads/main
  git -C "$repo" config user.name "Fixture"
  git -C "$repo" config user.email "fixture@example.invalid"
  git -C "$repo" config commit.gpgsign false
  git -C "$repo" add -A
  git -C "$repo" commit -q -m "initial clean workspace"
}

run_validate() {
  local out_file="$1"
  local err_file="$2"
  shift 2
  "$VALIDATE_SH" "$@" >"$out_file" 2>"$err_file"
  return $?
}

AgyWorkspaceConfig_WithValidSkillsJsonAnd43Skills_ExitsZero() {
  # Arrange
  local ws="${TMPROOT}/t1_valid"
  local out="${TMPROOT}/t1_out"
  local err="${TMPROOT}/t1_err"
  local expected_rc=0
  local rc=0
  create_valid_workspace "$ws" "custom_skills" 43

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "valid 43-skill custom_skills workspace"
}

AgyWorkspaceConfig_WithWrongSkillCount_ExitsNonZeroNamingSkillCount() {
  # Arrange
  local ws="${TMPROOT}/t1b_wrong_count"
  local out="${TMPROOT}/t1b_out"
  local err="${TMPROOT}/t1b_err"
  local expected_expected="43"
  local expected_found="42"
  local rc=0
  create_valid_workspace "$ws" "skills" 42

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "42-skill workspace"
  assert_stderr_contains_fixed "$err" "$expected_expected" "42-skill workspace expected count"
  assert_stderr_contains_fixed "$err" "$expected_found" "42-skill workspace actual count"
}

AgyWorkspaceConfig_WithMissingSkillsJson_ExitsNonZeroNamingMissing() {
  # Arrange
  local ws="${TMPROOT}/t2_missing"
  local out="${TMPROOT}/t2_out"
  local err="${TMPROOT}/t2_err"
  local expected_missing="missing"
  local expected_file="skills.json"
  local rc=0
  mkdir -p "$ws"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "missing skills.json"
  assert_stderr_contains_fixed_ci "$err" "$expected_missing" "missing skills.json keyword"
  assert_stderr_contains_fixed_ci "$err" "$expected_file" "missing skills.json filename"
}

AgyWorkspaceConfig_WithMalformedSkillsJson_ExitsNonZeroNamingInvalidJson() {
  # Arrange
  local ws="${TMPROOT}/t3_malformed"
  local out="${TMPROOT}/t3_out"
  local err="${TMPROOT}/t3_err"
  local expected_diagnostic="invalid JSON"
  local rc=0
  mkdir -p "${ws}/.agents"
  printf '{bad\n' > "${ws}/.agents/skills.json"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "malformed skills.json"
  assert_stderr_contains_fixed_ci "$err" "$expected_diagnostic" "malformed skills.json diagnostic"
}

AgyWorkspaceConfig_WithEmptySchemaOrEmptyEntries_ExitsNonZeroNamingSchema() {
  # Arrange
  local ws_empty_obj="${TMPROOT}/t4_empty_obj"
  local ws_empty_entries="${TMPROOT}/t4_empty_entries"
  local out1="${TMPROOT}/t4_out1"
  local err1="${TMPROOT}/t4_err1"
  local out2="${TMPROOT}/t4_out2"
  local err2="${TMPROOT}/t4_err2"
  local expected_pattern="entries|schema"
  local rc1=0
  local rc2=0
  mkdir -p "${ws_empty_obj}/.agents" "${ws_empty_entries}/.agents"
  printf '{}\n' > "${ws_empty_obj}/.agents/skills.json"
  printf '{"entries":[]}\n' > "${ws_empty_entries}/.agents/skills.json"

  # Act
  run_validate "$out1" "$err1" --workspace "$ws_empty_obj" --skip-diff || rc1=$?
  run_validate "$out2" "$err2" --workspace "$ws_empty_entries" --skip-diff || rc2=$?

  # Assert
  assert_nonzero "$rc1" "empty object skills.json"
  assert_stderr_contains_ci "$err1" "$expected_pattern" "empty object skills.json diagnostic"
  assert_nonzero "$rc2" "empty entries skills.json"
  assert_stderr_contains_ci "$err2" "$expected_pattern" "empty entries skills.json diagnostic"
}

AgyWorkspaceConfig_WithMissingTargetDirectory_ExitsNonZeroNamingMissingTarget() {
  # Arrange
  local ws="${TMPROOT}/t5_missing_target"
  local out="${TMPROOT}/t5_out"
  local err="${TMPROOT}/t5_err"
  local expected_pattern="target|directory"
  local rc=0
  mkdir -p "${ws}/.agents"
  printf '{"entries":[{"path":"no_such_dir"}]}\n' > "${ws}/.agents/skills.json"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "missing target directory"
  assert_stderr_contains_ci "$err" "$expected_pattern" "missing target directory diagnostic"
}

AgyWorkspaceConfig_WithSymlinkOrBrokenSymlinkInDotAgents_ExitsNonZeroNamingSymlink() {
  # Arrange
  local ws_valid_link="${TMPROOT}/t6_valid_symlink"
  local ws_broken_link="${TMPROOT}/t6_broken_symlink"
  local out1="${TMPROOT}/t6_out1"
  local err1="${TMPROOT}/t6_err1"
  local out2="${TMPROOT}/t6_out2"
  local err2="${TMPROOT}/t6_err2"
  local expected_keyword="symlink"
  local rc1=0
  local rc2=0
  create_valid_workspace "$ws_valid_link" "skills" 43
  ln -s "${ws_valid_link}/skills" "${ws_valid_link}/.agents/linked_skills"
  create_valid_workspace "$ws_broken_link" "skills" 43
  ln -s "${TMPROOT}/does_not_exist" "${ws_broken_link}/.agents/broken_link"

  # Act
  run_validate "$out1" "$err1" --workspace "$ws_valid_link" --skip-diff || rc1=$?
  run_validate "$out2" "$err2" --workspace "$ws_broken_link" --skip-diff || rc2=$?

  # Assert
  assert_nonzero "$rc1" "valid symlink in .agents"
  assert_stderr_contains_fixed_ci "$err1" "$expected_keyword" "valid symlink diagnostic"
  assert_nonzero "$rc2" "broken symlink in .agents"
  assert_stderr_contains_fixed_ci "$err2" "$expected_keyword" "broken symlink diagnostic"
}

AgyWorkspaceConfig_WithDotAgentsItselfAsSymlink_ExitsNonZeroNamingSymlink() {
  # Arrange
  local ws="${TMPROOT}/t6b_dot_agents_symlink"
  local ws_broken="${TMPROOT}/t6b_dot_agents_broken_symlink"
  local target_dir="${TMPROOT}/t6b_dot_agents_target"
  local out="${TMPROOT}/t6b_out"
  local err="${TMPROOT}/t6b_err"
  local out_broken="${TMPROOT}/t6b_broken_out"
  local err_broken="${TMPROOT}/t6b_broken_err"
  local expected_keyword="symlink"
  local rc=0
  local rc_broken=0
  mkdir -p "$ws" "$target_dir" "$ws_broken"
  printf '{"entries":[{"path":"skills"}]}\n' > "${target_dir}/skills.json"
  populate_skills_dir "${ws}/skills" 43
  ln -s "$target_dir" "${ws}/.agents"
  ln -s "${ws_broken}/nonexistent-target" "${ws_broken}/.agents"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?
  run_validate "$out_broken" "$err_broken" --workspace "$ws_broken" --skip-diff || rc_broken=$?

  # Assert
  assert_nonzero "$rc" ".agents itself as symlink"
  assert_stderr_contains_fixed_ci "$err" "$expected_keyword" ".agents itself symlink diagnostic"
  assert_nonzero "$rc_broken" ".agents itself as broken symlink"
  assert_stderr_contains_fixed_ci "$err_broken" "$expected_keyword" ".agents itself broken symlink diagnostic"
}

AgyWorkspaceConfig_WithOversizedRulesFile_ExitsNonZeroNamingSizeLimit() {
  # Arrange
  local ws="${TMPROOT}/t7a_oversized_rules"
  local out="${TMPROOT}/t7a_out"
  local err="${TMPROOT}/t7a_err"
  local expected_size_pattern="24000|size|bytes"
  local rc=0
  create_valid_workspace "$ws" "skills" 43
  mkdir -p "${ws}/.agents/rules"
  printf '%24001s\n' '' | tr ' ' 'a' > "${ws}/.agents/rules/AGENTS.md"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "oversized rules AGENTS.md"
  assert_stderr_contains_ci "$err" "$expected_size_pattern" "oversized rules diagnostic"
}

AgyWorkspaceConfig_WithNonAsciiRulesFile_ExitsNonZeroNamingNonAscii() {
  # Arrange
  local ws="${TMPROOT}/t7b_nonascii_rules"
  local out="${TMPROOT}/t7b_out"
  local err="${TMPROOT}/t7b_err"
  local expected_ascii_keyword="ASCII"
  local rc=0
  create_valid_workspace "$ws" "skills" 43
  mkdir -p "${ws}/.agents/rules"
  printf 'rule with non-ascii: \303\251\n' > "${ws}/.agents/rules/AGENTS.md"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "non-ASCII rules AGENTS.md"
  assert_stderr_contains_fixed_ci "$err" "$expected_ascii_keyword" "non-ASCII rules diagnostic"
}

AgyWorkspaceDiff_WithUntrackedOrModifiedProtectedFile_ExitsNonZeroNamingProtectedPath() {
  # Arrange
  local repo_untracked="${TMPROOT}/t8_untracked"
  local repo_modified="${TMPROOT}/t8_modified"
  local out1="${TMPROOT}/t8_out1"
  local err1="${TMPROOT}/t8_err1"
  local out2="${TMPROOT}/t8_out2"
  local err2="${TMPROOT}/t8_err2"
  local expected_untracked_path="hooks/extra.sh"
  local expected_modified_path="AGENTS.md"
  local rc1=0
  local rc2=0
  init_git_workspace "$repo_untracked"
  mkdir -p "${repo_untracked}/hooks"
  printf '#!/usr/bin/env bash\n' > "${repo_untracked}/hooks/extra.sh"
  init_git_workspace "$repo_modified"
  printf 'modified line\n' >> "${repo_modified}/AGENTS.md"

  # Act
  run_validate "$out1" "$err1" --workspace "$repo_untracked" --base-ref main || rc1=$?
  run_validate "$out2" "$err2" --workspace "$repo_modified" --base-ref main || rc2=$?

  # Assert
  assert_nonzero "$rc1" "untracked protected file hooks/extra.sh"
  assert_stderr_contains_fixed "$err1" "$expected_untracked_path" "untracked protected path diagnostic"
  assert_nonzero "$rc2" "modified protected file AGENTS.md"
  assert_stderr_contains_fixed "$err2" "$expected_modified_path" "modified protected path diagnostic"
}

AgyWorkspaceDiff_WithCommittedProtectedFileChange_ExitsNonZeroNamingProtectedPath() {
  # Arrange
  local repo="${TMPROOT}/t9_committed_protected"
  local out="${TMPROOT}/t9_out"
  local err="${TMPROOT}/t9_err"
  local expected_path="AGENTS.md"
  local rc=0
  init_git_workspace "$repo"
  git -C "$repo" checkout -q -b feat
  printf 'committed protected change\n' >> "${repo}/AGENTS.md"
  git -C "$repo" add AGENTS.md
  git -C "$repo" commit -q -m "modify protected AGENTS.md"

  # Act
  run_validate "$out" "$err" --workspace "$repo" --base-ref main || rc=$?

  # Assert
  assert_nonzero "$rc" "committed protected file AGENTS.md"
  assert_stderr_contains_fixed "$err" "$expected_path" "committed protected path diagnostic"
}

AgyWorkspaceDiff_WithStagedRenameIntoProtectedPath_ExitsNonZeroNamingProtectedPath() {
  # Arrange
  local repo="${TMPROOT}/t10_staged_rename"
  local out="${TMPROOT}/t10_out"
  local err="${TMPROOT}/t10_err"
  local expected_path="skills/renamed.md"
  local rc=0
  init_git_workspace "$repo"
  printf 'unprotected note line 1\nunprotected note line 2\n' > "${repo}/notes.txt"
  git -C "$repo" add notes.txt
  git -C "$repo" commit -q -m "add unprotected notes.txt"
  git -C "$repo" mv notes.txt skills/renamed.md

  # Act
  run_validate "$out" "$err" --workspace "$repo" --base-ref main || rc=$?

  # Assert
  assert_nonzero "$rc" "staged rename into protected path skills/renamed.md"
  assert_stderr_contains_fixed "$err" "$expected_path" "staged rename protected path diagnostic"
}

AgyWorkspaceDiff_WithCommittedRenameOutOfProtectedPath_ExitsNonZeroNamingProtectedPath() {
  # Arrange
  local repo="${TMPROOT}/t10b_committed_rename_out"
  local out="${TMPROOT}/t10b_out"
  local err="${TMPROOT}/t10b_err"
  local expected_path="AGENTS.md"
  local expected_keyword="protected"
  local rc=0
  init_git_workspace "$repo"
  git -C "$repo" checkout -q -b feat
  git -C "$repo" mv AGENTS.md renamed_agents.md
  git -C "$repo" commit -q -m "rename protected AGENTS.md to unprotected path"

  # Act
  run_validate "$out" "$err" --workspace "$repo" --base-ref main || rc=$?

  # Assert
  assert_nonzero "$rc" "committed rename out of protected path AGENTS.md"
  assert_stderr_contains_fixed "$err" "$expected_path" "committed rename out of protected path name"
  assert_stderr_contains_fixed_ci "$err" "$expected_keyword" "committed rename out of protected path keyword"
}

AgyWorkspaceDiff_WithCleanGitRepoAndNoSkipDiff_ExitsZero() {
  # Arrange
  local repo="${TMPROOT}/t11_clean_repo"
  local out="${TMPROOT}/t11_out"
  local err="${TMPROOT}/t11_err"
  local expected_rc=0
  local rc=0
  init_git_workspace "$repo"
  git -C "$repo" checkout -q -b feat
  printf 'unprotected note\n' > "${repo}/README.md"
  git -C "$repo" add README.md
  git -C "$repo" commit -q -m "add unprotected README.md"

  # Act
  run_validate "$out" "$err" --workspace "$repo" --base-ref main || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "clean git repo with unprotected commit"
}

AgyWorkspaceDiff_WithInheritedGitEnvVars_ExitsZero() {
  # Arrange
  local repo="${TMPROOT}/t12_inherited_git_env"
  local out="${TMPROOT}/t12_out"
  local err="${TMPROOT}/t12_err"
  local expected_rc=0
  local rc=0
  init_git_workspace "$repo"

  # Act
  env GIT_DIR=/nonexistent GIT_WORK_TREE=/nonexistent GIT_INDEX_FILE=/nonexistent \
    "$VALIDATE_SH" --workspace "$repo" --base-ref main >"$out" 2>"$err" || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "clean git repo with poisoned GIT_DIR/GIT_WORK_TREE/GIT_INDEX_FILE"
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

run_case AgyWorkspaceConfig_WithValidSkillsJsonAnd43Skills_ExitsZero
run_case AgyWorkspaceConfig_WithWrongSkillCount_ExitsNonZeroNamingSkillCount
run_case AgyWorkspaceConfig_WithMissingSkillsJson_ExitsNonZeroNamingMissing
run_case AgyWorkspaceConfig_WithMalformedSkillsJson_ExitsNonZeroNamingInvalidJson
run_case AgyWorkspaceConfig_WithEmptySchemaOrEmptyEntries_ExitsNonZeroNamingSchema
run_case AgyWorkspaceConfig_WithMissingTargetDirectory_ExitsNonZeroNamingMissingTarget
run_case AgyWorkspaceConfig_WithSymlinkOrBrokenSymlinkInDotAgents_ExitsNonZeroNamingSymlink
run_case AgyWorkspaceConfig_WithDotAgentsItselfAsSymlink_ExitsNonZeroNamingSymlink
run_case AgyWorkspaceConfig_WithOversizedRulesFile_ExitsNonZeroNamingSizeLimit
run_case AgyWorkspaceConfig_WithNonAsciiRulesFile_ExitsNonZeroNamingNonAscii
run_case AgyWorkspaceDiff_WithUntrackedOrModifiedProtectedFile_ExitsNonZeroNamingProtectedPath
run_case AgyWorkspaceDiff_WithCommittedProtectedFileChange_ExitsNonZeroNamingProtectedPath
run_case AgyWorkspaceDiff_WithStagedRenameIntoProtectedPath_ExitsNonZeroNamingProtectedPath
run_case AgyWorkspaceDiff_WithCommittedRenameOutOfProtectedPath_ExitsNonZeroNamingProtectedPath
run_case AgyWorkspaceDiff_WithCleanGitRepoAndNoSkipDiff_ExitsZero
run_case AgyWorkspaceDiff_WithInheritedGitEnvVars_ExitsZero

printf '%d passed, %d failed\n' "$PASS" "$FAILS"
if [ "$FAILS" -gt 0 ]; then
  exit 1
fi
exit 0
