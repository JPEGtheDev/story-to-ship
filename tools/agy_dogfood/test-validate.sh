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
  local ws="${TMPROOT}/ws1"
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

AgyWorkspaceExpectedCount_ResolvesFromIndependentSource_AndRejectsDrift() {
  # Row a: skills/ holds 5 skills; entries resolve to subset_skills holding 3.
  local ws_a="${TMPROOT}/ec_ws_a"
  local out="${TMPROOT}/ec_out_a"
  local err="${TMPROOT}/ec_err_a"
  local rc=0
  create_valid_workspace "$ws_a" "skills" 5
  populate_skills_dir "${ws_a}/subset_skills" 3
  printf '{"entries":[{"path":"subset_skills"}]}\n' > "${ws_a}/.agents/skills.json"

  run_validate "$out" "$err" --workspace "$ws_a" --skip-diff || rc=$?

  assert_nonzero "$rc" "subset entries with 5 skills in skills/"
  assert_stderr_contains_fixed "$err" "expected 5 unique skills" "subset expected count from skills/"
  assert_stderr_contains_fixed "$err" "found 3" "subset actual count"

  # Row b: duplicate entries for the same directory count each skill once.
  local ws_b="${TMPROOT}/ec_ws_b"
  out="${TMPROOT}/ec_out_b"
  err="${TMPROOT}/ec_err_b"
  rc=0
  create_valid_workspace "$ws_b" "skills" 5
  printf '{"entries":[{"path":"skills"},{"path":"skills"}]}\n' > "${ws_b}/.agents/skills.json"

  run_validate "$out" "$err" --workspace "$ws_b" --skip-diff || rc=$?

  assert_eq "$rc" "0" "duplicate entries pointing at 5 skills"

  # Row c: no skills/ in the workspace, so the count falls back to <repo>/skills.
  local tree_c="${TMPROOT}/ec_tree_c"
  local ws_c="${TMPROOT}/ec_ws_c"
  local ws_c_empty="${TMPROOT}/ec_ws_c_empty"
  out="${TMPROOT}/ec_out_c"
  err="${TMPROOT}/ec_err_c"
  rc=0
  mkdir -p "${tree_c}/tools/agy_dogfood"
  cp "$VALIDATE_SH" "${tree_c}/tools/agy_dogfood/validate.sh"
  chmod +x "${tree_c}/tools/agy_dogfood/validate.sh"
  populate_skills_dir "${tree_c}/skills" 5
  create_valid_workspace "$ws_c" "custom_skills" 5

  "${tree_c}/tools/agy_dogfood/validate.sh" --workspace "$ws_c" --skip-diff >"$out" 2>"$err" || rc=$?

  assert_eq "$rc" "0" "no skills/ in workspace, repo holds 5 skills"

  # Row c (cont.): skills/ exists but holds no SKILL.md, so the same fallback applies.
  out="${TMPROOT}/ec_out_c2"
  err="${TMPROOT}/ec_err_c2"
  rc=0
  create_valid_workspace "$ws_c_empty" "custom_skills" 5
  mkdir -p "${ws_c_empty}/skills"

  "${tree_c}/tools/agy_dogfood/validate.sh" --workspace "$ws_c_empty" --skip-diff >"$out" 2>"$err" || rc=$?

  assert_eq "$rc" "0" "empty skills/ in workspace, repo holds 5 skills"

  # Row d: repo holds zero skills, so the expected count is 0 and the run fails fast.
  local tree_d="${TMPROOT}/ec_tree_d"
  local ws_d="${TMPROOT}/ec_ws_d"
  out="${TMPROOT}/ec_out_d"
  err="${TMPROOT}/ec_err_d"
  rc=0
  mkdir -p "${tree_d}/tools/agy_dogfood" "${tree_d}/skills"
  cp "$VALIDATE_SH" "${tree_d}/tools/agy_dogfood/validate.sh"
  chmod +x "${tree_d}/tools/agy_dogfood/validate.sh"
  create_valid_workspace "$ws_d" "custom_skills" 5

  "${tree_d}/tools/agy_dogfood/validate.sh" --workspace "$ws_d" --skip-diff >"$out" 2>"$err" || rc=$?

  assert_nonzero "$rc" "repo with zero skills"
  assert_stderr_contains_fixed "$err" "expected skill count" "zero expected count phrase"
  assert_stderr_contains_ci "$err" "expected skill count.*(zero|0)" "zero expected count value"
}

AgyWorkspaceConfig_WithMissingSkillsJson_ExitsNonZeroNamingMissing() {
  # Arrange
  local ws="${TMPROOT}/ws2"
  local out="${TMPROOT}/t2_out"
  local err="${TMPROOT}/t2_err"
  local expected_diagnostic="missing skills.json"
  local rc=0
  mkdir -p "$ws"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "missing skills.json"
  assert_stderr_contains_fixed "$err" "$expected_diagnostic" "missing skills.json diagnostic"
}

AgyWorkspaceConfig_WithMalformedSkillsJson_ExitsNonZeroNamingInvalidJson() {
  # Arrange
  local ws="${TMPROOT}/ws3"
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
  assert_stderr_contains_fixed "$err" "$expected_diagnostic" "malformed skills.json diagnostic"
}

AgyWorkspaceConfig_WithEmptySchemaOrEmptyEntries_ExitsNonZeroNamingSchema() {
  # Arrange
  local ws_empty_obj="${TMPROOT}/ws4a"
  local ws_empty_entries="${TMPROOT}/ws4b"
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
  local ws="${TMPROOT}/ws5"
  local out="${TMPROOT}/t5_out"
  local err="${TMPROOT}/t5_err"
  local expected_diagnostic="missing target directory"
  local rc=0
  mkdir -p "${ws}/.agents"
  printf '{"entries":[{"path":"no_such_dir"}]}\n' > "${ws}/.agents/skills.json"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "missing target directory"
  assert_stderr_contains_fixed "$err" "$expected_diagnostic" "missing target directory diagnostic"
}

AgyWorkspaceConfig_WithSymlinkOrBrokenSymlinkInDotAgents_ExitsNonZeroNamingSymlink() {
  # Arrange
  local ws_valid_link="${TMPROOT}/ws6a"
  local ws_broken_link="${TMPROOT}/ws6b"
  local out1="${TMPROOT}/t6_out1"
  local err1="${TMPROOT}/t6_err1"
  local out2="${TMPROOT}/t6_out2"
  local err2="${TMPROOT}/t6_err2"
  local expected_diagnostic="symlink found under .agents/"
  local rc1=0
  local rc2=0
  create_valid_workspace "$ws_valid_link" "skills" 43
  ln -s "${ws_valid_link}/skills" "${ws_valid_link}/.agents/sub1"
  create_valid_workspace "$ws_broken_link" "skills" 43
  ln -s "${TMPROOT}/does_not_exist" "${ws_broken_link}/.agents/sub2"

  # Act
  run_validate "$out1" "$err1" --workspace "$ws_valid_link" --skip-diff || rc1=$?
  run_validate "$out2" "$err2" --workspace "$ws_broken_link" --skip-diff || rc2=$?

  # Assert
  assert_nonzero "$rc1" "valid symlink in .agents"
  assert_stderr_contains_fixed "$err1" "$expected_diagnostic" "valid symlink diagnostic"
  assert_nonzero "$rc2" "broken symlink in .agents"
  assert_stderr_contains_fixed "$err2" "$expected_diagnostic" "broken symlink diagnostic"
}

AgyWorkspaceConfig_WithDotAgentsItselfAsSymlink_ExitsNonZeroNamingSymlink() {
  # Arrange
  local ws="${TMPROOT}/ws6c"
  local ws_broken="${TMPROOT}/ws6d"
  local target_dir="${TMPROOT}/ws6e"
  local out="${TMPROOT}/t6b_out"
  local err="${TMPROOT}/t6b_err"
  local out_broken="${TMPROOT}/t6b_out2"
  local err_broken="${TMPROOT}/t6b_err2"
  local expected_diagnostic="symlink not allowed"
  local rc=0
  local rc_broken=0
  mkdir -p "$ws" "$target_dir" "$ws_broken"
  printf '{"entries":[{"path":"skills"}]}\n' > "${target_dir}/skills.json"
  populate_skills_dir "${ws}/skills" 43
  ln -s "$target_dir" "${ws}/.agents"
  ln -s "${ws_broken}/absent" "${ws_broken}/.agents"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?
  run_validate "$out_broken" "$err_broken" --workspace "$ws_broken" --skip-diff || rc_broken=$?

  # Assert
  assert_nonzero "$rc" ".agents itself as symlink"
  assert_stderr_contains_fixed "$err" "$expected_diagnostic" ".agents itself symlink diagnostic"
  assert_nonzero "$rc_broken" ".agents itself as broken symlink"
  assert_stderr_contains_fixed "$err_broken" "$expected_diagnostic" ".agents itself broken symlink diagnostic"
}

AgyWorkspaceConfig_WithOversizedRulesFile_ExitsNonZeroNamingSizeLimit() {
  # Arrange
  local ws="${TMPROOT}/ws7a"
  local out="${TMPROOT}/t7a_out"
  local err="${TMPROOT}/t7a_err"
  local expected_diagnostic="24000 bytes"
  local rc=0
  create_valid_workspace "$ws" "skills" 43
  mkdir -p "${ws}/.agents/rules"
  printf '%24001s\n' '' | tr ' ' 'a' > "${ws}/.agents/rules/AGENTS.md"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "oversized rules AGENTS.md"
  assert_stderr_contains_fixed "$err" "$expected_diagnostic" "oversized rules diagnostic"
}

AgyWorkspaceConfig_WithNonAsciiRulesFile_ExitsNonZeroNamingNonAscii() {
  # Arrange
  local ws="${TMPROOT}/ws7b"
  local out="${TMPROOT}/t7b_out"
  local err="${TMPROOT}/t7b_err"
  local expected_diagnostic="non-ASCII"
  local rc=0
  create_valid_workspace "$ws" "skills" 43
  mkdir -p "${ws}/.agents/rules"
  printf 'rule with non-ascii: \303\251\n' > "${ws}/.agents/rules/AGENTS.md"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "non-ASCII rules AGENTS.md"
  assert_stderr_contains_fixed "$err" "$expected_diagnostic" "non-ASCII rules diagnostic"
}

AgyWorkspaceDiff_WithUntrackedOrModifiedProtectedFile_ExitsNonZeroNamingProtectedPath() {
  # Arrange
  local repo_untracked="${TMPROOT}/repo8a"
  local repo_modified="${TMPROOT}/repo8b"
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
  local repo="${TMPROOT}/repo9"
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
  local repo="${TMPROOT}/repo10"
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
  local repo="${TMPROOT}/repo10b"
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
  local repo="${TMPROOT}/repo11"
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
  local repo="${TMPROOT}/repo12"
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
run_case AgyWorkspaceExpectedCount_ResolvesFromIndependentSource_AndRejectsDrift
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
