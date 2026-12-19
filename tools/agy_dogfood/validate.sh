#!/usr/bin/env bash
# Validate Antigravity workspace configuration and protected-path diff invariants.
set -euo pipefail
# An exported CDPATH makes cd print the resolved directory and corrupts captured paths.
unset CDPATH

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat >&2 <<'EOF'
Usage: validate.sh [--workspace <dir>] [--base-ref <ref>] [--skip-diff] [--expected-skills <N>]
  --expected-skills <N>  overrides the derived expected skill count with a positive integer
EOF
}

# Prints the value without leading zeros when it is a positive decimal integer; otherwise fails silently.
normalize_expected_count() {
  local raw="$1"
  local LC_ALL=C
  [[ "$raw" =~ ^[0-9]*[1-9][0-9]*$ ]] || return 1
  printf '%s\n' "${raw#"${raw%%[!0]*}"}"
}

is_protected_path() {
  local p="$1"
  case "$p" in
    skills/*|agents/*|hooks/*|.claude/*|.claude-plugin/*) return 0 ;;
    skills|agents|hooks|.claude|.claude-plugin) return 0 ;;
    AGENTS.md|package.json|.github/workflows/validate.yml) return 0 ;;
    *) return 1 ;;
  esac
}

git_in() {
  local repo="$1"
  shift
  env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE git -C "$repo" "$@"
}

# Succeeds when <ref> resolves to a commit in the repository at <repo>.
is_commit_ref() {
  local repo="$1"
  local ref="$2"
  git_in "$repo" rev-parse --verify --quiet "${ref}^{commit}" >/dev/null 2>&1
}

repo_root() {
  (cd "${SCRIPT_DIR}/../.." && pwd)
}

resolve_default_workspace() {
  if git_in "$SCRIPT_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
    git_in "$SCRIPT_DIR" rev-parse --show-toplevel
  else
    repo_root
  fi
}

# Prints the number of unique canonical <dir>/*/SKILL.md files across the given directories.
count_unique_skills() {
  local dir skill_md
  for dir in "$@"; do
    for skill_md in "${dir}"/*/SKILL.md; do
      if [ -f "$skill_md" ]; then
        readlink -f "$skill_md"
      fi
    done
  done | sort -u | wc -l | tr -d '[:space:]'
}

# Prints the expected skill count: <ws>/skills when it holds a skill, else <repo>/skills.
resolve_expected_count() {
  local ws="$1"
  local ws_count
  ws_count=$(count_unique_skills "${ws}/skills")
  if [ "$ws_count" -gt 0 ]; then
    printf '%s\n' "$ws_count"
    return 0
  fi
  count_unique_skills "$(repo_root)/skills"
}

# Fails unless <skills_json> exists, jq is available, and the file is valid JSON with the required schema.
check_skills_json() {
  local skills_json="$1"

  if [ ! -f "$skills_json" ]; then
    fail "missing skills.json at ${skills_json}"
  fi

  if ! command -v jq >/dev/null 2>&1; then
    fail "jq is required to validate ${skills_json}"
  fi

  if ! jq empty "$skills_json" >/dev/null 2>&1; then
    fail "invalid JSON in ${skills_json}"
  fi

  if ! jq -e 'type == "object" and (.entries | type == "array" and length > 0 and all(.[]; type == "object" and (.path | type == "string" and length > 0)))' "$skills_json" >/dev/null 2>&1; then
    fail "invalid schema in ${skills_json}: .entries must be a non-empty array of objects with non-empty string .path"
  fi
}

check_skills_config() {
  local ws="$1"
  local expected_override="$2"
  local skills_json="${ws}/.agents/skills.json"

  check_skills_json "$skills_json"

  local entries_raw entry_path target_dir
  local -a target_dirs=()
  entries_raw=$(jq -r '.entries[].path' "$skills_json")

  while IFS= read -r entry_path; do
    [ -z "$entry_path" ] && continue
    if [[ "$entry_path" == /* ]]; then
      target_dir="$entry_path"
    else
      target_dir="${ws}/${entry_path}"
    fi
    if [ ! -d "$target_dir" ]; then
      fail "missing target directory: ${target_dir}"
    fi
    target_dirs+=("$target_dir")
  done <<< "$entries_raw"

  local expected_count unique_count
  if [ -n "$expected_override" ]; then
    expected_count="$expected_override"
  else
    expected_count=$(resolve_expected_count "$ws")
    if [ "$expected_count" -eq 0 ]; then
      fail "expected skill count resolved to 0 (no <skill>/SKILL.md found)"
    fi
  fi

  unique_count=$(count_unique_skills "${target_dirs[@]}")

  # String comparison: an override can be wider than any shell integer.
  if [ "$unique_count" != "$expected_count" ]; then
    fail "expected ${expected_count} unique skills (<skill>/SKILL.md), found ${unique_count}"
  fi
}

check_no_symlinks() {
  local ws="$1"
  local dot_agents="${ws}/.agents"

  if [ -L "$dot_agents" ]; then
    fail "symlink not allowed at ${dot_agents}"
  fi

  if [ -d "$dot_agents" ]; then
    local symlinks
    symlinks=$(find "$dot_agents" -type l 2>/dev/null || true)
    if [ -n "$symlinks" ]; then
      fail "symlink found under .agents/: $(printf '%s' "$symlinks" | tr '\n' ' ')"
    fi
  fi
}

check_rules_file() {
  local ws="$1"
  local rules_file="${ws}/.agents/rules/AGENTS.md"

  if [ ! -e "$rules_file" ]; then
    return 0
  fi

  local byte_size
  byte_size=$(wc -c < "$rules_file" | tr -d '[:space:]')
  if [ "$byte_size" -gt 24000 ]; then
    fail "${rules_file} exceeds 24000 bytes limit (size: ${byte_size} bytes)"
  fi

  if LC_ALL=C grep -qa '[^[:print:][:space:]]' "$rules_file"; then
    fail "${rules_file} contains non-ASCII or non-printable characters"
  fi
}

check_protected_diff() {
  local ws="$1"
  local base_ref="$2"

  if ! git_in "$ws" rev-parse --git-dir >/dev/null 2>&1; then
    fail "workspace is not a git repository (use --skip-diff to bypass): ${ws}"
  fi

  local resolved_ref=""
  if [ -n "$base_ref" ]; then
    if ! is_commit_ref "$ws" "$base_ref"; then
      fail "base-ref not found: ${base_ref}"
    fi
    resolved_ref="$base_ref"
  else
    if is_commit_ref "$ws" "main"; then
      resolved_ref="main"
    elif is_commit_ref "$ws" "origin/main"; then
      resolved_ref="origin/main"
    else
      printf 'notice: neither main nor origin/main exists; skipping committed diff check\n' >&2
    fi
  fi

  local -a offending=()
  local diff_out status_out path line status_code path_part old_path new_path

  if [ -n "$resolved_ref" ] && is_commit_ref "$ws" "HEAD"; then
    diff_out=$(git_in "$ws" -c core.quotepath=false diff --no-renames --name-only "${resolved_ref}...HEAD")
    while IFS= read -r path; do
      [ -z "$path" ] && continue
      if is_protected_path "$path"; then
        offending+=("$path")
      fi
    done <<< "$diff_out"
  fi

  status_out=$(git_in "$ws" -c core.quotepath=false status --porcelain -uall)
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    status_code="${line:0:2}"
    path_part="${line:3}"
    if [[ "$status_code" == *R* || "$status_code" == *C* ]] && [[ "$path_part" == *" -> "* ]]; then
      old_path="${path_part%% -> *}"
      new_path="${path_part#* -> }"
      is_protected_path "$old_path" && offending+=("$old_path")
      is_protected_path "$new_path" && offending+=("$new_path")
    else
      is_protected_path "$path_part" && offending+=("$path_part")
    fi
  done <<< "$status_out"

  if [ "${#offending[@]}" -gt 0 ]; then
    local unique_offending
    unique_offending=$(printf '%s\n' "${offending[@]}" | sort -u | tr '\n' ' ')
    fail "protected path(s) modified or untracked: ${unique_offending}"
  fi
}

main() {
  local workspace=""
  local base_ref=""
  local skip_diff=0
  local expected_given=0
  local expected_raw=""
  local expected_override=""

  while [ "$#" -gt 0 ]; do
    case "$1" in
      --workspace)
        [ "$#" -ge 2 ] || { usage; fail "--workspace requires an argument"; }
        workspace="$2"
        shift 2
        ;;
      --base-ref)
        [ "$#" -ge 2 ] || { usage; fail "--base-ref requires an argument"; }
        base_ref="$2"
        shift 2
        ;;
      --expected-skills)
        [ "$#" -ge 2 ] || { usage; fail "--expected-skills requires an argument"; }
        expected_given=1
        expected_raw="$2"
        shift 2
        ;;
      --skip-diff)
        skip_diff=1
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        usage
        fail "unknown argument: $1"
        ;;
    esac
  done

  if [ "$expected_given" -eq 1 ]; then
    expected_override=$(normalize_expected_count "$expected_raw") ||
      fail "invalid expected skill count: $(printf '%s' "$expected_raw" | LC_ALL=C tr -c '[:print:]' '?') (must be a positive integer)"
  fi

  if [ -z "$workspace" ]; then
    workspace=$(resolve_default_workspace)
  elif [ -d "$workspace" ]; then
    workspace=$(cd "$workspace" && pwd)
  fi

  check_no_symlinks "$workspace"
  check_skills_config "$workspace" "$expected_override"
  check_rules_file "$workspace"

  if [ "$skip_diff" -eq 0 ]; then
    check_protected_diff "$workspace" "$base_ref"
  fi

  exit 0
}

main "$@"
