#!/usr/bin/env bash
# Unit and fixture tests for tools/agy_dogfood/validate.sh.
# Run: bash tools/agy_dogfood/test-validate.sh  (exit 0 all pass, 1 any fail)
# The test functions are invoked indirectly through run_case, so shellcheck reports them as unreachable/unused (SC2317/SC2329).
# shellcheck disable=SC2317,SC2329
set -uo pipefail

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
# An exported CDPATH makes cd print the resolved directory and corrupts captured paths.
unset CDPATH

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
VALIDATE_SH="${HERE}/validate.sh"

TMPROOT=$(mktemp -d)
trap 'rm -rf "$TMPROOT"' EXIT
trap 'exit 2' INT TERM HUP

PASS=0
FAILS=0
FIXTURE_SKILL_COUNT=5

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

assert_stderr_matches() {
  local grep_flags="$1"
  local err_file="$2"
  local pattern="$3"
  local label="$4"
  if ! grep "$grep_flags" -- "$pattern" "$err_file"; then
    fail "${label}: stderr did not match '${pattern}' (got: $(tr '\n' ' ' < "$err_file"))"
  fi
}

assert_stderr_contains_ci() {
  assert_stderr_matches "-qiE" "$1" "$2" "$3"
}

assert_stderr_contains_fixed_ci() {
  assert_stderr_matches "-qiF" "$1" "$2" "$3"
}

assert_stderr_contains_fixed() {
  assert_stderr_matches "-qF" "$1" "$2" "$3"
}

stage_repo_fixture() {
  local tree="$1"
  local count="$2"
  mkdir -p "${tree}/tools/agy_dogfood" "${tree}/skills"
  cp "$VALIDATE_SH" "${tree}/tools/agy_dogfood/validate.sh"
  chmod +x "${tree}/tools/agy_dogfood/validate.sh"
  if [ "$count" -gt 0 ]; then
    populate_skills_dir "${tree}/skills" "$count"
  fi
}

mutate_json() {
  local json_file="$1"
  local jq_expr="$2"
  jq "$jq_expr" "$json_file" > "${json_file}.tmp"
  mv "${json_file}.tmp" "$json_file"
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

write_fixture_hooks_json() {
  local target_file="$1"
  local cmd="$2"
  cat > "$target_file" <<EOF
{
  "story-to-ship": {
    "SessionStart": [
      {
        "type": "command",
        "command": "${cmd}",
        "timeout": 15
      }
    ],
    "PreInvocation": [
      {
        "type": "command",
        "command": "${cmd}",
        "timeout": 15
      }
    ],
    "PreToolUse": [
      {
        "matcher": "*",
        "hooks": [
          {
            "type": "command",
            "command": "${cmd}",
            "timeout": 15
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "read_file",
        "hooks": [
          {
            "type": "command",
            "command": "${cmd}",
            "timeout": 15
          }
        ]
      }
    ]
  }
}
EOF
}

create_valid_plugin_workspace() {
  local ws="$1"
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"
  mkdir -p "${ws}/.agents/rules" "${ws}/.antigravity-plugin" "${ws}/rules" "${ws}/hooks/agy"
  printf '# Fixture Antigravity Rules\n' > "${ws}/.agents/rules/AGENTS.md"
  cp "${ws}/.agents/rules/AGENTS.md" "${ws}/rules/AGENTS.md"
  printf '#!/usr/bin/env python3\nimport sys\nsys.exit(0)\n' > "${ws}/hooks/agy/dispatch.py"
  printf '{"name":"story-to-ship","version":"1.0.0","description":"Fixture plugin"}\n' > "${ws}/.antigravity-plugin/plugin.json"
  write_fixture_hooks_json "${ws}/.agents/hooks.json" "python3 ../hooks/agy/dispatch.py"
  write_fixture_hooks_json "${ws}/hooks.json" "python3 hooks/agy/dispatch.py"
}

init_git_workspace() {
  local repo="$1"
  create_valid_workspace "$repo" "skills" "$FIXTURE_SKILL_COUNT"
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

AgyWorkspaceConfig_WithCustomSkillsAndNoLocalSkillsDir_FallsBackToRepoSkillCount_ExitsZero() {
  # Arrange
  local ws="${TMPROOT}/ws1"
  local out="${TMPROOT}/t1_out"
  local err="${TMPROOT}/t1_err"
  local expected_rc=0
  local rc=0
  local repo_count=0
  local skill_md
  for skill_md in "${HERE}"/../../skills/*/SKILL.md; do
    if [ -f "$skill_md" ]; then
      repo_count=$((repo_count + 1))
    fi
  done
  [ "$repo_count" -gt 0 ] || fail "repo skills/ folder holds no <skill>/SKILL.md to fall back to"
  create_valid_workspace "$ws" "custom_skills" "$repo_count"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "custom_skills workspace with no local skills/ dir, repo count ${repo_count}"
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
  stage_repo_fixture "$tree_c" 5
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
  stage_repo_fixture "$tree_d" 0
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
  create_valid_workspace "$ws_valid_link" "skills" "$FIXTURE_SKILL_COUNT"
  ln -s "${ws_valid_link}/skills" "${ws_valid_link}/.agents/sub1"
  create_valid_workspace "$ws_broken_link" "skills" "$FIXTURE_SKILL_COUNT"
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
  populate_skills_dir "${ws}/skills" "$FIXTURE_SKILL_COUNT"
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
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"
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
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"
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

AgyWorkspaceExpectedSkillsFlag_AcceptsMatchingCount_AndRejectsMismatchOrInvalidValues() {
  # Fixture: valid workspace with 5 skills in skills/, entries -> skills.
  local ws="${TMPROOT}/ex_ws"
  local out=""
  local err=""
  local rc=0
  local value=""
  local idx=0
  local nonascii=""
  local huge="99999999999999999999"
  local grep_rc=0
  local tree_j="${TMPROOT}/ex_tree_j"
  local ws_j="${TMPROOT}/ex_ws_j"
  create_valid_workspace "$ws" "skills" 5

  # Row a: a matching override exits zero.
  out="${TMPROOT}/ex_out_a"
  err="${TMPROOT}/ex_err_a"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills 5 || rc=$?
  assert_eq "$rc" "0" "row a: --expected-skills 5 with 5 skills"

  # Row b: a mismatching override names the override value and the found count.
  out="${TMPROOT}/ex_out_b"
  err="${TMPROOT}/ex_err_b"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills 10 || rc=$?
  assert_nonzero "$rc" "row b: --expected-skills 10 with 5 skills"
  assert_stderr_contains_fixed "$err" "expected 10 unique skills" "row b: override expected count"
  assert_stderr_contains_fixed "$err" "found 5" "row b: found count"

  # Row c: invalid values are rejected with the invalid-count phrase.
  for value in 0 -1 abc 1.5 "+5" 000 ""; do
    idx=$((idx + 1))
    out="${TMPROOT}/ex_out_c${idx}"
    err="${TMPROOT}/ex_err_c${idx}"
    rc=0
    run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills "$value" || rc=$?
    assert_nonzero "$rc" "row c: invalid value [${value}]"
    assert_stderr_contains_fixed_ci "$err" "invalid expected skill count" "row c: invalid value [${value}] phrase"
  done

  # Row d: a missing value (flag is the last argument) is invalid.
  out="${TMPROOT}/ex_out_d"
  err="${TMPROOT}/ex_err_d"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills || rc=$?
  assert_nonzero "$rc" "row d: flag with no value"
  assert_stderr_contains_ci "$err" "invalid expected skill count|requires an argument" "row d: missing value diagnostic"

  # Row e: leading zeros are ignored, so 05 matches 5 skills.
  out="${TMPROOT}/ex_out_e"
  err="${TMPROOT}/ex_err_e"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills 05 || rc=$?
  assert_eq "$rc" "0" "row e: --expected-skills 05 with 5 skills"

  # Row f: a 20-digit value must not overflow or raise an arithmetic error.
  out="${TMPROOT}/ex_out_f"
  err="${TMPROOT}/ex_err_f"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills "$huge" || rc=$?
  assert_nonzero "$rc" "row f: 20-digit expected count"
  assert_stderr_contains_fixed "$err" "found 5" "row f: found count with 20-digit expected count"
  if grep -qiE -- 'integer expression|syntax|out of range' "$err"; then
    fail "row f: arithmetic error leaked to stderr (got: $(tr '\n' ' ' < "$err"))"
  fi

  # Row g: a repeated flag takes the last value.
  out="${TMPROOT}/ex_out_g1"
  err="${TMPROOT}/ex_err_g1"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills 10 --expected-skills 5 || rc=$?
  assert_eq "$rc" "0" "row g: repeated flag, last value 5 wins"
  out="${TMPROOT}/ex_out_g2"
  err="${TMPROOT}/ex_err_g2"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills 5 --expected-skills 10 || rc=$?
  assert_nonzero "$rc" "row g: repeated flag, last value 10 wins"

  # Row h: the next flag is taken verbatim as the value and rejected.
  out="${TMPROOT}/ex_out_h"
  err="${TMPROOT}/ex_err_h"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --expected-skills --skip-diff || rc=$?
  assert_nonzero "$rc" "row h: flag value is another flag"
  assert_stderr_contains_fixed_ci "$err" "invalid expected skill count" "row h: flag value is another flag phrase"

  # Row i: a non-ASCII value is rejected with ASCII-only stderr.
  nonascii="$(printf '\303\251')"
  out="${TMPROOT}/ex_out_i"
  err="${TMPROOT}/ex_err_i"
  rc=0
  run_validate "$out" "$err" --workspace "$ws" --skip-diff --expected-skills "$nonascii" || rc=$?
  assert_nonzero "$rc" "row i: non-ASCII expected count"
  assert_stderr_contains_fixed_ci "$err" "invalid expected skill count" "row i: non-ASCII value phrase"
  grep_rc=0
  LC_ALL=C grep -q '[^[:print:][:space:]]' "$err" || grep_rc=$?
  assert_eq "$grep_rc" "1" "row i: stderr holds a non-ASCII byte"

  # Row l: an Arabic-Indic digit that a UTF-8 locale collates as a digit is rejected with ASCII-only stderr.
  local utf8_locale=""
  utf8_locale="$(locale -a 2>/dev/null | grep -iE '^en_US\.utf-?8$' | head -1 || true)"
  if [ -z "$utf8_locale" ]; then
    printf 'SKIP: row l: en_US.UTF-8 locale is not installed\n'
  else
    nonascii="$(printf '\331\245')"
    out="${TMPROOT}/ex_out_l"
    err="${TMPROOT}/ex_err_l"
    rc=0
    LC_ALL="$utf8_locale" "$VALIDATE_SH" --workspace "$ws" --skip-diff --expected-skills "$nonascii" >"$out" 2>"$err" || rc=$?
    assert_nonzero "$rc" "row l: Arabic-Indic digit five under a UTF-8 locale"
    assert_stderr_contains_fixed_ci "$err" "invalid expected skill count" "row l: Arabic-Indic digit phrase"
    grep_rc=0
    LC_ALL=C grep -q '[^[:print:][:space:]]' "$err" || grep_rc=$?
    assert_eq "$grep_rc" "1" "row l: stderr holds a non-ASCII byte"
  fi

  # Row j: an override replaces derivation, so zero derived skills does not fail fast.
  stage_repo_fixture "$tree_j" 0
  create_valid_workspace "$ws_j" "custom_skills" 5
  out="${TMPROOT}/ex_out_j"
  err="${TMPROOT}/ex_err_j"
  rc=0
  "${tree_j}/tools/agy_dogfood/validate.sh" --workspace "$ws_j" --skip-diff --expected-skills 5 >"$out" 2>"$err" || rc=$?
  assert_eq "$rc" "0" "row j: override bypasses zero-expected fail-fast"

  # Row k: help lists the flag and exits zero.
  out="${TMPROOT}/ex_out_k"
  err="${TMPROOT}/ex_err_k"
  rc=0
  run_validate "$out" "$err" -h || rc=$?
  assert_eq "$rc" "0" "row k: -h exits zero"
  assert_stderr_contains_fixed "$err" "--expected-skills" "row k: usage mentions --expected-skills"
}

AgyWorkspaceValidation_WithExportedCdpath_ResolvesScriptAndWorkspaceNormally() {
  # Arrange
  local tree="${TMPROOT}/cdpath_tree"
  local decoy="${TMPROOT}/cdpath_decoy"
  local out1="${TMPROOT}/cdp_out1"
  local err1="${TMPROOT}/cdp_err1"
  local out2="${TMPROOT}/cdp_out2"
  local err2="${TMPROOT}/cdp_err2"
  local rc1=0
  local rc2=0
  mkdir -p "${decoy}/tools/agy_dogfood" "${decoy}/ws"
  stage_repo_fixture "$tree" 5
  create_valid_workspace "${tree}/ws" "skills" 5

  # Act
  export CDPATH="$decoy"
  ( cd "$tree" && bash tools/agy_dogfood/validate.sh --workspace ws --skip-diff >"$out1" 2>"$err1" ) || rc1=$?
  ( cd "$tree" && bash tools/agy_dogfood/validate.sh --workspace "${tree}/ws" --skip-diff >"$out2" 2>"$err2" ) || rc2=$?

  # Assert
  assert_eq "$rc1" "0" "relative workspace with exported CDPATH"
  assert_eq "$rc2" "0" "absolute workspace with exported CDPATH and relative script path"
}

AgyValidatorFiles_ContainNoHardcodedSkillCount_Literal() {
  # Arrange
  local pattern
  local scratch="${TMPROOT}/literal_probe"
  local file
  pattern=$(printf '%s%s' 4 3)
  printf 'probe %s\n' "$pattern" > "$scratch"

  # Assert: the check is not vacuous; it finds the pattern in a scratch file
  grep -qF -- "$pattern" "$scratch" || fail "probe: scratch file holding the pattern was not detected"

  # Assert: neither validator file holds the hardcoded skill count
  for file in "$VALIDATE_SH" "${HERE}/test-validate.sh"; do
    if grep -qF -- "$pattern" "$file"; then
      fail "${file} contains the hardcoded skill count"
    fi
  done
}

AgyWorkspaceConfig_WithMatchingFiveSkillWorkspace_ExitsZero() {
  # Arrange
  local ws="${TMPROOT}/five_ws"
  local out="${TMPROOT}/five_out"
  local err="${TMPROOT}/five_err"
  local rc=0
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "0" "workspace with 5 skills under skills/ and matching skills.json entries"
}

AgyWorkspaceExpectedCount_WithTwoSpellingsOfOneSkillsFolder_CountsEachSkillOnce_ExitsZero() {
  # Arrange: two entries that name the same skills folder with different spellings
  local ws="${TMPROOT}/dedupe_ws"
  local out="${TMPROOT}/dedupe_out"
  local err="${TMPROOT}/dedupe_err"
  local rc=0
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"
  printf '{"entries":[{"path":"skills"},{"path":"./skills"}]}\n' > "${ws}/.agents/skills.json"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "0" "two spellings of one skills folder count each skill once"
}

AgyWorkspaceExpectedCount_WithNoLocalSkillsFolderAndFewerEntries_RejectsAgainstRepoFallback() {
  # Arrange: no skills/ in the workspace, so the expected count falls back to the repo copy;
  # the workspace entries hold 3 skills, fewer than the repo's FIXTURE_SKILL_COUNT.
  local tree="${TMPROOT}/ec_tree_fb"
  local ws="${TMPROOT}/ec_ws_fb"
  local out="${TMPROOT}/ec_out_fb"
  local err="${TMPROOT}/ec_err_fb"
  local rc=0
  stage_repo_fixture "$tree" "$FIXTURE_SKILL_COUNT"
  create_valid_workspace "$ws" "custom_skills" 3

  # Act
  "${tree}/tools/agy_dogfood/validate.sh" --workspace "$ws" --skip-diff >"$out" 2>"$err" || rc=$?

  # Assert
  assert_nonzero "$rc" "no skills/ in workspace, entries hold 3 skills, repo holds ${FIXTURE_SKILL_COUNT}"
  assert_stderr_contains_fixed "$err" "expected ${FIXTURE_SKILL_COUNT} unique skills" "repo fallback expected count"
  assert_stderr_contains_fixed "$err" "found 3" "entries actual count"
}

AgyWorkspaceInvocation_FromDashLeadingScriptPath_ExitsZero() {
  # Arrange: the script lives under a relative path whose first character is a dash
  local tree="${TMPROOT}/dash_tree"
  local ws="${TMPROOT}/dash_ws"
  local out="${TMPROOT}/dash_out"
  local err="${TMPROOT}/dash_err"
  local rc=0
  mkdir -p "${tree}/-d/agy"
  cp "$VALIDATE_SH" "${tree}/-d/agy/validate.sh"
  populate_skills_dir "${tree}/skills" "$FIXTURE_SKILL_COUNT"
  create_valid_workspace "$ws" "custom_skills" "$FIXTURE_SKILL_COUNT"

  # Act: start it as bash -- -d/agy/validate.sh from the tree root
  ( cd "$tree" && bash -- -d/agy/validate.sh --workspace "$ws" --skip-diff >"$out" 2>"$err" ) || rc=$?

  # Assert
  assert_eq "$rc" "0" "dash-leading script path, repo-count fallback"
  if grep -qiE 'dirname|invalid option' "$err"; then
    fail "dash-leading script path: stderr names dirname or invalid option (got: $(tr '\n' ' ' < "$err"))"
  fi
}

AgyWorkspaceInvocation_WithSpacesInPaths_ExitsZero() {
  # Arrange
  local tree="${TMPROOT}/dir with space"
  local ws="${TMPROOT}/ws with space"
  local ws_fallback="${TMPROOT}/ws fallback space"
  local out="${TMPROOT}/sp_out"
  local err="${TMPROOT}/sp_err"
  local rc=0
  stage_repo_fixture "$tree" "$FIXTURE_SKILL_COUNT"
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"

  # Act: skills/ inside the workspace, with spaces in the script and workspace paths
  "${tree}/tools/agy_dogfood/validate.sh" --workspace "$ws" --skip-diff >"$out" 2>"$err" || rc=$?

  # Assert
  assert_eq "$rc" "0" "spaces in script and workspace paths, skills/ in workspace"

  # Arrange: no skills/ in the workspace, so the count falls back to <script dir>/../../skills
  rc=0
  create_valid_workspace "$ws_fallback" "custom_skills" "$FIXTURE_SKILL_COUNT"

  # Act
  "${tree}/tools/agy_dogfood/validate.sh" --workspace "$ws_fallback" --skip-diff >"$out" 2>"$err" || rc=$?

  # Assert
  assert_eq "$rc" "0" "spaces in script path, repo-count fallback"
}

AgyWorkspaceInvocation_FromSubfolder_ExitsZero() {
  # Arrange
  local ws="${TMPROOT}/sub_ws"
  local tree="${TMPROOT}/sub_parent/tree"
  local out="${TMPROOT}/sub_out"
  local err="${TMPROOT}/sub_err"
  local rc=0
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"
  mkdir -p "${ws}/sub"
  stage_repo_fixture "$tree" "$FIXTURE_SKILL_COUNT"

  # Act: run from a workspace subfolder with a relative --workspace
  ( cd "${ws}/sub" && "$VALIDATE_SH" --workspace .. --skip-diff >"$out" 2>"$err" ) || rc=$?

  # Assert
  assert_eq "$rc" "0" "run from workspace subfolder with --workspace .."

  # Act: relative script path, run from the tools tree's parent, with a relative --workspace
  rc=0
  ( cd "${TMPROOT}/sub_parent" && bash tree/tools/agy_dogfood/validate.sh --workspace ../sub_ws --skip-diff >"$out" 2>"$err" ) || rc=$?

  # Assert
  assert_eq "$rc" "0" "relative script path from tools tree parent with relative --workspace"
}

AgyWorkspaceInvocation_WithNonAsciiWorkspacePath_ExitsZero() {
  # Arrange
  local e_acute
  e_acute="$(printf '\303\251')"
  local ws="${TMPROOT}/ws_caf${e_acute}"
  local out="${TMPROOT}/na_out"
  local err="${TMPROOT}/na_err"
  local rc=0
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "0" "workspace path with a non-ASCII directory name"
}

AgyWorkspaceInvocation_WithSymlinkedWorkspace_ExitsZero() {
  # Arrange
  local ws="${TMPROOT}/ws_real"
  local ws_link="${TMPROOT}/ws_link"
  local out="${TMPROOT}/sl_out"
  local err="${TMPROOT}/sl_err"
  local rc=0
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"
  ln -s "$ws" "$ws_link"

  # Act
  run_validate "$out" "$err" --workspace "$ws_link" --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "0" "workspace passed as a symlink to a valid workspace"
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

AgyPluginPackaging_WithValidPluginLayoutAndFlag_ExitsZero() {
  # Arrange
  local ws="${TMPROOT}/pg_ws1"
  local out="${TMPROOT}/pg_out1"
  local err="${TMPROOT}/pg_err1"
  local expected_rc=0
  local rc=0
  create_valid_plugin_workspace "$ws"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "$expected_rc" "valid plugin workspace with --check-plugin"
}

AgyPluginPackaging_WithMissingManifest_ExitsNonZeroNamingManifest() {
  # Arrange
  local ws="${TMPROOT}/pg_ws2"
  local out="${TMPROOT}/pg_out2"
  local err="${TMPROOT}/pg_err2"
  local expected_pattern="plugin\.json|manifest"
  local rc=0
  create_valid_plugin_workspace "$ws"
  rm -f "${ws}/.antigravity-plugin/plugin.json"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "missing plugin.json with --check-plugin"
  assert_stderr_contains_ci "$err" "$expected_pattern" "missing manifest diagnostic"
}

AgyPluginPackaging_WithPartialFilesAndNoFlag_AutoTriggersAndExitsNonZero() {
  # Arrange
  local ws="${TMPROOT}/pg_ws3"
  local out="${TMPROOT}/pg_out3"
  local err="${TMPROOT}/pg_err3"
  local expected_pattern="plugin\.json|manifest"
  local rc=0
  create_valid_plugin_workspace "$ws"
  rm -f "${ws}/.antigravity-plugin/plugin.json"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "partial plugin files without --check-plugin"
  assert_stderr_contains_ci "$err" "$expected_pattern" "auto-triggered missing manifest diagnostic"
}

AgyPluginPackaging_WithInvalidJsonOrMissingManifestField_ExitsNonZeroNamingManifest() {
  # Arrange
  local ws_bad="${TMPROOT}/pg_ws4a"
  local ws_missing="${TMPROOT}/pg_ws4b"
  local out1="${TMPROOT}/pg_out4a"
  local err1="${TMPROOT}/pg_err4a"
  local out2="${TMPROOT}/pg_out4b"
  local err2="${TMPROOT}/pg_err4b"
  local expected_needle="plugin.json"
  local rc1=0
  local rc2=0
  create_valid_plugin_workspace "$ws_bad"
  printf '{bad\n' > "${ws_bad}/.antigravity-plugin/plugin.json"
  create_valid_plugin_workspace "$ws_missing"
  printf '{"name":"story-to-ship","description":"Fixture plugin"}\n' > "${ws_missing}/.antigravity-plugin/plugin.json"

  # Act
  run_validate "$out1" "$err1" --workspace "$ws_bad" --check-plugin --skip-diff || rc1=$?
  run_validate "$out2" "$err2" --workspace "$ws_missing" --check-plugin --skip-diff || rc2=$?

  # Assert
  assert_nonzero "$rc1" "malformed plugin.json"
  assert_stderr_contains_fixed "$err1" "$expected_needle" "malformed plugin.json diagnostic"
  assert_nonzero "$rc2" "plugin.json missing version field"
  assert_stderr_contains_fixed "$err2" "$expected_needle" "missing version plugin.json diagnostic"
}

AgyPluginPackaging_WithMissingPluginOrWorkspaceRules_ExitsNonZeroNamingRules() {
  # Arrange
  local ws_no_plugin_rules="${TMPROOT}/pg_ws5a"
  local ws_no_ws_rules="${TMPROOT}/pg_ws5b"
  local out1="${TMPROOT}/pg_out5a"
  local err1="${TMPROOT}/pg_err5a"
  local out2="${TMPROOT}/pg_out5b"
  local err2="${TMPROOT}/pg_err5b"
  local expected_needle="AGENTS.md"
  local rc1=0
  local rc2=0
  create_valid_plugin_workspace "$ws_no_plugin_rules"
  rm -f "${ws_no_plugin_rules}/rules/AGENTS.md"
  create_valid_plugin_workspace "$ws_no_ws_rules"
  rm -f "${ws_no_ws_rules}/.agents/rules/AGENTS.md"

  # Act
  run_validate "$out1" "$err1" --workspace "$ws_no_plugin_rules" --check-plugin --skip-diff || rc1=$?
  run_validate "$out2" "$err2" --workspace "$ws_no_ws_rules" --check-plugin --skip-diff || rc2=$?

  # Assert
  assert_nonzero "$rc1" "missing rules/AGENTS.md"
  assert_stderr_contains_fixed "$err1" "$expected_needle" "missing rules/AGENTS.md diagnostic"
  assert_nonzero "$rc2" "missing .agents/rules/AGENTS.md"
  assert_stderr_contains_fixed "$err2" "$expected_needle" "missing .agents/rules/AGENTS.md diagnostic"
}

AgyPluginPackaging_WithOneByteRuleDrift_ExitsNonZeroNamingDrift() {
  # Arrange
  local ws="${TMPROOT}/pg_ws6"
  local out="${TMPROOT}/pg_out6"
  local err="${TMPROOT}/pg_err6"
  local expected_pattern="drift|differ|rules/AGENTS\.md"
  local rc=0
  create_valid_plugin_workspace "$ws"
  printf '# Fixture Antigravity Rulez\n' > "${ws}/rules/AGENTS.md"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "1-byte drift in rules/AGENTS.md"
  assert_stderr_contains_ci "$err" "$expected_pattern" "rule drift diagnostic"
}

AgyPluginPackaging_WithSymlinkUnderDotAgents_ExitsNonZeroNamingSymlink() {
  # Arrange
  local ws="${TMPROOT}/pg_ws7"
  local out="${TMPROOT}/pg_out7"
  local err="${TMPROOT}/pg_err7"
  local expected_needle="symlink"
  local rc=0
  create_valid_plugin_workspace "$ws"
  ln -s "${ws}/skills" "${ws}/.agents/sub_link"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "symlink inside .agents/ in plugin workspace"
  assert_stderr_contains_fixed_ci "$err" "$expected_needle" "dot-agents symlink diagnostic"
}

AgyPluginPackaging_WithSymlinkedPluginFile_ExitsNonZeroNamingSymlink() {
  # Arrange
  local ws="${TMPROOT}/pg_ws8"
  local out="${TMPROOT}/pg_out8"
  local err="${TMPROOT}/pg_err8"
  local expected_needle="symlink"
  local rc=0
  create_valid_plugin_workspace "$ws"
  rm -f "${ws}/rules/AGENTS.md"
  ln -s "../.agents/rules/AGENTS.md" "${ws}/rules/AGENTS.md"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "symlinked rules/AGENTS.md"
  assert_stderr_contains_fixed_ci "$err" "$expected_needle" "symlinked plugin file diagnostic"
}

AgyPluginPackaging_WithInvalidOrMissingHooksJson_ExitsNonZeroNamingHookError() {
  # Arrange
  local ws_bad="${TMPROOT}/pg_ws9a"
  local ws_missing="${TMPROOT}/pg_ws9b"
  local out1="${TMPROOT}/pg_out9a"
  local err1="${TMPROOT}/pg_err9a"
  local out2="${TMPROOT}/pg_out9b"
  local err2="${TMPROOT}/pg_err9b"
  local expected_needle="hooks.json"
  local rc1=0
  local rc2=0
  create_valid_plugin_workspace "$ws_bad"
  printf '{bad\n' > "${ws_bad}/hooks.json"
  create_valid_plugin_workspace "$ws_missing"
  rm -f "${ws_missing}/hooks.json"

  # Act
  run_validate "$out1" "$err1" --workspace "$ws_bad" --check-plugin --skip-diff || rc1=$?
  run_validate "$out2" "$err2" --workspace "$ws_missing" --check-plugin --skip-diff || rc2=$?

  # Assert
  assert_nonzero "$rc1" "malformed hooks.json"
  assert_stderr_contains_fixed "$err1" "$expected_needle" "malformed hooks.json diagnostic"
  assert_nonzero "$rc2" "missing hooks.json"
  assert_stderr_contains_fixed "$err2" "$expected_needle" "missing hooks.json diagnostic"
}

AgyPluginPackaging_WithOmittedWorkspaceHookEvent_ExitsNonZeroNamingMissingEvent() {
  # Arrange
  local ws="${TMPROOT}/pg_ws10"
  local out="${TMPROOT}/pg_out10"
  local err="${TMPROOT}/pg_err10"
  local expected_pattern="PreInvocation|event"
  local rc=0
  create_valid_plugin_workspace "$ws"
  mutate_json "${ws}/hooks.json" 'del(."story-to-ship".PreInvocation)'

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "root hooks.json missing PreInvocation event"
  assert_stderr_contains_ci "$err" "$expected_pattern" "missing hook event diagnostic"
}

AgyPluginPackaging_WithEmptyMatcherHooksArray_ExitsNonZeroNamingHookError() {
  # Arrange
  local ws="${TMPROOT}/pg_ws11"
  local out="${TMPROOT}/pg_out11"
  local err="${TMPROOT}/pg_err11"
  local expected_needle="hooks.json"
  local rc=0
  create_valid_plugin_workspace "$ws"
  mutate_json "${ws}/hooks.json" '."story-to-ship".PreToolUse = [{"matcher":"*","hooks":[]}]'

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "empty matcher hooks array in hooks.json"
  assert_stderr_contains_fixed "$err" "$expected_needle" "empty matcher hooks diagnostic"
}

AgyPluginPackaging_WithMissingHookCommandPath_ExitsNonZeroNamingMissingPath() {
  # Arrange
  local ws="${TMPROOT}/pg_ws12"
  local out="${TMPROOT}/pg_out12"
  local err="${TMPROOT}/pg_err12"
  local expected_pattern="missing\.py|hooks/agy/missing\.py"
  local rc=0
  create_valid_plugin_workspace "$ws"
  mutate_json "${ws}/hooks.json" '."story-to-ship".SessionStart[0].command = "python3 hooks/agy/missing.py"'

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "missing SessionStart hook command path"
  assert_stderr_contains_ci "$err" "$expected_pattern" "missing hook command path diagnostic"
}

AgyPluginPackaging_WithNestedMatcherMissingCommandPath_ExitsNonZeroNamingMissingPath() {
  # Arrange
  local ws="${TMPROOT}/pg_ws13"
  local out="${TMPROOT}/pg_out13"
  local err="${TMPROOT}/pg_err13"
  local expected_pattern="missing\.py|hooks/agy/missing\.py"
  local rc=0
  create_valid_plugin_workspace "$ws"
  mutate_json "${ws}/hooks.json" '."story-to-ship".PostToolUse[0].hooks[0].command = "python3 hooks/agy/missing.py"'

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "missing nested PostToolUse hook command path"
  assert_stderr_contains_ci "$err" "$expected_pattern" "missing nested hook command path diagnostic"
}

AgyPluginPackaging_WithEscapingRelativeHookPathInRootHooks_ExitsNonZeroNamingHookError() {
  # Arrange
  local base="${TMPROOT}/pg_escape14"
  local ws="${base}/ws"
  local out="${TMPROOT}/pg_out14"
  local err="${TMPROOT}/pg_err14"
  local expected_needle="outside workspace"
  local rc=0
  create_valid_plugin_workspace "$ws"
  mkdir -p "${base}/hooks/agy"
  printf '#!/usr/bin/env python3\nimport sys\nsys.exit(0)\n' > "${base}/hooks/agy/dispatch.py"
  write_fixture_hooks_json "${ws}/hooks.json" "python3 ../hooks/agy/dispatch.py"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "escaping relative hook path in root hooks.json"
  assert_stderr_contains_fixed_ci "$err" "$expected_needle" "escaping relative hook path diagnostic"
}

AgyPluginPackaging_WithSymlinkedTopLevelArtifacts_ExitsNonZeroNamingSymlink() {
  # Arrange: symlinked hooks.json pointing to valid hooks json
  local ws_hooks="${TMPROOT}/pg_sym_hooks"
  local hooks_target="${TMPROOT}/pg_sym_hooks_target.json"
  local out1="${TMPROOT}/pg_sym_out1"
  local err1="${TMPROOT}/pg_sym_err1"
  local rc1=0
  create_valid_plugin_workspace "$ws_hooks"
  cp "${ws_hooks}/hooks.json" "$hooks_target"
  rm -f "${ws_hooks}/hooks.json"
  ln -s "$hooks_target" "${ws_hooks}/hooks.json"

  # Act
  run_validate "$out1" "$err1" --workspace "$ws_hooks" --check-plugin --skip-diff || rc1=$?

  # Assert
  assert_nonzero "$rc1" "symlinked top-level hooks.json"
  assert_stderr_contains_fixed_ci "$err1" "symlink" "symlinked hooks.json diagnostic"

  # Arrange: symlinked .antigravity-plugin dir pointing to valid manifest dir
  local ws_manifest="${TMPROOT}/pg_sym_manifest"
  local manifest_target="${TMPROOT}/pg_sym_manifest_target"
  local out2="${TMPROOT}/pg_sym_out2"
  local err2="${TMPROOT}/pg_sym_err2"
  local rc2=0
  create_valid_plugin_workspace "$ws_manifest"
  mkdir -p "$manifest_target"
  cp "${ws_manifest}/.antigravity-plugin/plugin.json" "${manifest_target}/plugin.json"
  rm -rf "${ws_manifest}/.antigravity-plugin"
  ln -s "$manifest_target" "${ws_manifest}/.antigravity-plugin"

  # Act
  run_validate "$out2" "$err2" --workspace "$ws_manifest" --check-plugin --skip-diff || rc2=$?

  # Assert
  assert_nonzero "$rc2" "symlinked top-level .antigravity-plugin dir"
  assert_stderr_contains_fixed_ci "$err2" "symlink" "symlinked .antigravity-plugin diagnostic"

  # Arrange: symlinked rules dir pointing to valid rules dir
  local ws_rules="${TMPROOT}/pg_sym_rules"
  local rules_target="${TMPROOT}/pg_sym_rules_target"
  local out3="${TMPROOT}/pg_sym_out3"
  local err3="${TMPROOT}/pg_sym_err3"
  local rc3=0
  create_valid_plugin_workspace "$ws_rules"
  mkdir -p "$rules_target"
  cp "${ws_rules}/rules/AGENTS.md" "${rules_target}/AGENTS.md"
  rm -rf "${ws_rules}/rules"
  ln -s "$rules_target" "${ws_rules}/rules"

  # Act
  run_validate "$out3" "$err3" --workspace "$ws_rules" --check-plugin --skip-diff || rc3=$?

  # Assert
  assert_nonzero "$rc3" "symlinked top-level rules dir"
  assert_stderr_contains_fixed_ci "$err3" "symlink" "symlinked rules dir diagnostic"
}

AgyPluginPackaging_WithSymlinkDirDotDotEscapeInHookCommand_ExitsNonZeroNamingOutside() {
  # Arrange
  local ws="${TMPROOT}/pg_sym_dir_esc"
  local out="${TMPROOT}/pg_sym_dir_esc_out"
  local err="${TMPROOT}/pg_sym_dir_esc_err"
  local rc=0
  create_valid_plugin_workspace "$ws"
  ln -s /etc "${ws}/hooks/esc"
  write_fixture_hooks_json "${ws}/hooks.json" "python3 hooks/esc/../agy/dispatch.py"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "symlink dir dot-dot escape in hook command"
  assert_stderr_contains_fixed_ci "$err" "outside workspace" "symlink dir dot-dot escape diagnostic"
}

AgyPluginPackaging_WithSymlinkHookFileEscapingWorkspace_ExitsNonZeroNamingOutside() {
  # Arrange
  local ws="${TMPROOT}/pg_sym_file_esc"
  local outside_target="${TMPROOT}/pg_outside_target.py"
  local out="${TMPROOT}/pg_sym_file_esc_out"
  local err="${TMPROOT}/pg_sym_file_esc_err"
  local rc=0
  create_valid_plugin_workspace "$ws"
  printf '#!/usr/bin/env python3\nimport sys\nsys.exit(0)\n' > "$outside_target"
  ln -s "$outside_target" "${ws}/hooks/agy/link.py"
  write_fixture_hooks_json "${ws}/hooks.json" "python3 hooks/agy/link.py"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "symlink hook file escaping workspace"
  assert_stderr_contains_fixed_ci "$err" "outside workspace" "symlink hook file escape diagnostic"
}

AgyPluginPackaging_WithEmptyHookScriptPath_ExitsNonZeroNamingEmptyScriptPath() {
  # Arrange
  local ws="${TMPROOT}/pg_empty_cmd"
  local out="${TMPROOT}/pg_empty_cmd_out"
  local err="${TMPROOT}/pg_empty_cmd_err"
  local rc=0
  create_valid_plugin_workspace "$ws"
  write_fixture_hooks_json "${ws}/hooks.json" "python3 "

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "empty hook script path"
  assert_stderr_contains_fixed_ci "$err" "empty script path" "empty hook script path diagnostic"
}

AgyPluginPackaging_WithExtraRootHookEvent_ExitsNonZeroNamingMissingEvent() {
  # Arrange
  local ws="${TMPROOT}/pg_extra_root_event"
  local out="${TMPROOT}/pg_extra_root_event_out"
  local err="${TMPROOT}/pg_extra_root_event_err"
  local rc=0
  create_valid_plugin_workspace "$ws"
  mutate_json "${ws}/hooks.json" '."story-to-ship".RootOnlyEvent = [{"type":"command","command":"python3 hooks/agy/dispatch.py","timeout":15}]'

  # Act
  run_validate "$out" "$err" --workspace "$ws" --check-plugin --skip-diff || rc=$?

  # Assert
  assert_nonzero "$rc" "extra event in root hooks.json missing from .agents/hooks.json"
  assert_stderr_contains_fixed "$err" "RootOnlyEvent" "extra root hook event diagnostic"
}

AgyWorkspaceConfig_WithUnrelatedRulesDirAndNoCheckPlugin_ExitsZero() {
  # Arrange
  local ws="${TMPROOT}/ws_unrelated_rules"
  local out="${TMPROOT}/ws_unrelated_rules_out"
  local err="${TMPROOT}/ws_unrelated_rules_err"
  local rc=0
  create_valid_workspace "$ws" "skills" "$FIXTURE_SKILL_COUNT"
  mkdir -p "${ws}/rules"
  printf 'unrelated notes\n' > "${ws}/rules/notes.txt"

  # Act
  run_validate "$out" "$err" --workspace "$ws" --skip-diff || rc=$?

  # Assert
  assert_eq "$rc" "0" "minimal workspace with unrelated rules/notes.txt and no --check-plugin"
}

run_case AgyWorkspaceConfig_WithCustomSkillsAndNoLocalSkillsDir_FallsBackToRepoSkillCount_ExitsZero
run_case AgyWorkspaceExpectedCount_ResolvesFromIndependentSource_AndRejectsDrift
run_case AgyWorkspaceExpectedSkillsFlag_AcceptsMatchingCount_AndRejectsMismatchOrInvalidValues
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
run_case AgyWorkspaceValidation_WithExportedCdpath_ResolvesScriptAndWorkspaceNormally
run_case AgyValidatorFiles_ContainNoHardcodedSkillCount_Literal
run_case AgyWorkspaceConfig_WithMatchingFiveSkillWorkspace_ExitsZero
run_case AgyWorkspaceExpectedCount_WithTwoSpellingsOfOneSkillsFolder_CountsEachSkillOnce_ExitsZero
run_case AgyWorkspaceExpectedCount_WithNoLocalSkillsFolderAndFewerEntries_RejectsAgainstRepoFallback
run_case AgyWorkspaceInvocation_FromDashLeadingScriptPath_ExitsZero
run_case AgyWorkspaceInvocation_WithSpacesInPaths_ExitsZero
run_case AgyWorkspaceInvocation_FromSubfolder_ExitsZero
run_case AgyWorkspaceInvocation_WithNonAsciiWorkspacePath_ExitsZero
run_case AgyWorkspaceInvocation_WithSymlinkedWorkspace_ExitsZero
run_case AgyPluginPackaging_WithValidPluginLayoutAndFlag_ExitsZero
run_case AgyPluginPackaging_WithMissingManifest_ExitsNonZeroNamingManifest
run_case AgyPluginPackaging_WithPartialFilesAndNoFlag_AutoTriggersAndExitsNonZero
run_case AgyPluginPackaging_WithInvalidJsonOrMissingManifestField_ExitsNonZeroNamingManifest
run_case AgyPluginPackaging_WithMissingPluginOrWorkspaceRules_ExitsNonZeroNamingRules
run_case AgyPluginPackaging_WithOneByteRuleDrift_ExitsNonZeroNamingDrift
run_case AgyPluginPackaging_WithSymlinkUnderDotAgents_ExitsNonZeroNamingSymlink
run_case AgyPluginPackaging_WithSymlinkedPluginFile_ExitsNonZeroNamingSymlink
run_case AgyPluginPackaging_WithInvalidOrMissingHooksJson_ExitsNonZeroNamingHookError
run_case AgyPluginPackaging_WithOmittedWorkspaceHookEvent_ExitsNonZeroNamingMissingEvent
run_case AgyPluginPackaging_WithEmptyMatcherHooksArray_ExitsNonZeroNamingHookError
run_case AgyPluginPackaging_WithMissingHookCommandPath_ExitsNonZeroNamingMissingPath
run_case AgyPluginPackaging_WithNestedMatcherMissingCommandPath_ExitsNonZeroNamingMissingPath
run_case AgyPluginPackaging_WithEscapingRelativeHookPathInRootHooks_ExitsNonZeroNamingHookError
run_case AgyPluginPackaging_WithSymlinkedTopLevelArtifacts_ExitsNonZeroNamingSymlink
run_case AgyPluginPackaging_WithSymlinkDirDotDotEscapeInHookCommand_ExitsNonZeroNamingOutside
run_case AgyPluginPackaging_WithSymlinkHookFileEscapingWorkspace_ExitsNonZeroNamingOutside
run_case AgyPluginPackaging_WithEmptyHookScriptPath_ExitsNonZeroNamingEmptyScriptPath
run_case AgyPluginPackaging_WithExtraRootHookEvent_ExitsNonZeroNamingMissingEvent
run_case AgyWorkspaceConfig_WithUnrelatedRulesDirAndNoCheckPlugin_ExitsZero

printf '%d passed, %d failed\n' "$PASS" "$FAILS"
if [ "$FAILS" -gt 0 ]; then
  exit 1
fi
exit 0
