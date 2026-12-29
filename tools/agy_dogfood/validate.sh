#!/usr/bin/env bash
# Validate Antigravity workspace configuration and protected-path diff invariants.
set -euo pipefail
# An exported CDPATH makes cd print the resolved directory and corrupts captured paths.
unset CDPATH

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
readonly MAX_RULES_BYTES=24000
readonly -a PLUGIN_ARTIFACT_RELS=(
  ".antigravity-plugin"
  ".antigravity-plugin/plugin.json"
  "rules"
  "rules/AGENTS.md"
  "hooks.json"
)

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

usage() {
  cat >&2 <<'EOF'
Usage: validate.sh [--workspace <dir>] [--base-ref <ref>] [--skip-diff] [--expected-skills <N>] [--check-plugin]
  --expected-skills <N>  overrides the derived expected skill count with a positive integer
  --check-plugin         validates native Antigravity plugin manifest, rules parity, and root hooks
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

require_jq() {
  local context="$1"
  if ! command -v jq >/dev/null 2>&1; then
    fail "jq is required to validate ${context}"
  fi
}

require_json_file() {
  local file="$1"
  local label="$2"

  if [ ! -f "$file" ]; then
    fail "missing ${label} at ${file}"
  fi

  require_jq "$file"

  if ! jq empty "$file" >/dev/null 2>&1; then
    fail "invalid JSON in ${file}"
  fi
}

# Fails unless <skills_json> exists, jq is available, and the file is valid JSON with the required schema.
check_skills_json() {
  local skills_json="$1"

  require_json_file "$skills_json" "skills.json"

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

reject_symlink_paths() {
  local ws="$1"
  shift
  local rel path

  for rel in "$@"; do
    path="${ws}/${rel}"
    if [ -L "$path" ]; then
      fail "symlink not allowed at ${path}"
    fi
  done
}

reject_symlinks_under() {
  local ws="$1"
  shift
  local rel dir symlinks

  for rel in "$@"; do
    dir="${ws}/${rel}"
    if [ -d "$dir" ]; then
      symlinks=$(find "$dir" -type l 2>/dev/null || true)
      if [ -n "$symlinks" ]; then
        fail "symlink found under ${rel}/: $(printf '%s' "$symlinks" | tr '\n' ' ')"
      fi
    fi
  done
}

check_no_symlinks() {
  local ws="$1"
  reject_symlink_paths "$ws" ".agents"
  reject_symlinks_under "$ws" ".agents"
}

validate_rules_content() {
  local rules_file="$1"

  local byte_size
  byte_size=$(wc -c < "$rules_file" | tr -d '[:space:]')
  if [ "$byte_size" -gt "$MAX_RULES_BYTES" ]; then
    fail "${rules_file} exceeds ${MAX_RULES_BYTES} bytes limit (size: ${byte_size} bytes)"
  fi

  if LC_ALL=C grep -qa '[^[:print:][:space:]]' "$rules_file"; then
    fail "${rules_file} contains non-ASCII or non-printable characters"
  fi
}

check_rules_file() {
  local ws="$1"
  local rules_file="${ws}/.agents/rules/AGENTS.md"

  if [ ! -e "$rules_file" ]; then
    return 0
  fi

  validate_rules_content "$rules_file"
}

normalize_lexical_path() {
  local raw="$1"
  local part
  local -a raw_parts=()
  local -a parts=()
  local IFS='/'
  read -r -a raw_parts <<< "$raw"
  for part in "${raw_parts[@]}"; do
    case "$part" in
      ""|".") continue ;;
      "..")
        if [ "${#parts[@]}" -gt 0 ]; then
          parts=("${parts[@]:0:${#parts[@]}-1}")
        fi
        ;;
      *)
        parts+=("$part")
        ;;
    esac
  done
  if [ "${#parts[@]}" -eq 0 ]; then
    printf '/\n'
  else
    printf '/%s\n' "${parts[*]}"
  fi
}

check_plugin_symlinks() {
  local ws="$1"
  reject_symlink_paths "$ws" "${PLUGIN_ARTIFACT_RELS[@]}"
  reject_symlinks_under "$ws" ".antigravity-plugin" "rules"
}

check_plugin_manifest() {
  local ws="$1"
  local manifest="${ws}/.antigravity-plugin/plugin.json"

  require_json_file "$manifest" "plugin manifest"

  if ! jq -e '
    type == "object" and
    (.name | type == "string" and length > 0) and
    (.version | type == "string" and length > 0) and
    (.description | type == "string" and length > 0)
  ' "$manifest" >/dev/null 2>&1; then
    fail "invalid schema in ${manifest}: expected object with non-empty string name, version, and description"
  fi
}

check_plugin_rules() {
  local ws="$1"
  local ws_rules="${ws}/.agents/rules/AGENTS.md"
  local plugin_rules="${ws}/rules/AGENTS.md"

  if [ ! -f "$ws_rules" ]; then
    fail "missing workspace rules at ${ws_rules}"
  fi

  if [ ! -f "$plugin_rules" ]; then
    fail "missing plugin rules at ${plugin_rules}"
  fi

  validate_rules_content "$ws_rules"
  validate_rules_content "$plugin_rules"

  if ! cmp -s "$ws_rules" "$plugin_rules"; then
    fail "rules drift detected: ${plugin_rules} differs from ${ws_rules}"
  fi
}

validate_hooks_schema() {
  local hooks_file="$1"

  require_json_file "$hooks_file" "hooks file"

  if ! jq -e '
    type == "object" and (keys | length > 0) and
    all(.[]; type == "object" and (keys | length > 0) and
      all(.[]; type == "array" and length > 0 and
        all(.[]; type == "object" and (
          if has("hooks") then
            (.hooks | type == "array" and length > 0 and
              all(.[]; type == "object" and (.command | type == "string" and length > 0)))
          else
            (.command | type == "string" and length > 0)
          end
        ))
      )
    )
  ' "$hooks_file" >/dev/null 2>&1; then
    fail "invalid schema in ${hooks_file}: expected non-empty hook groups, events, and hook commands"
  fi
}

extract_hook_script_path() {
  local cmd="$1"
  local rest="${cmd#"${cmd%%[![:space:]]*}"}"
  local first_tok="${rest%%[[:space:]]*}"

  case "$first_tok" in
    python3|bash|sh)
      rest="${rest#"$first_tok"}"
      rest="${rest#"${rest%%[![:space:]]*}"}"
      ;;
  esac

  printf '%s\n' "${rest%%[[:space:]]*}"
}

check_hooks_commands() {
  local ws_canon="$1"
  local base_canon="$2"
  local hooks_file="$3"
  local ws_prefix="${ws_canon%/}/"
  local cmd script_path candidate lexical resolved

  while IFS= read -r cmd; do
    script_path=$(extract_hook_script_path "$cmd")
    [ -n "$script_path" ] || fail "empty script path in hook command '${cmd}' in ${hooks_file}"

    if [[ "$script_path" == /* ]]; then
      candidate="$script_path"
    else
      candidate="${base_canon%/}/${script_path}"
    fi

    lexical=$(normalize_lexical_path "$candidate")
    [[ "$lexical" == "${ws_prefix}"* ]] ||
      fail "hook command path '${script_path}' in ${hooks_file} resolves outside workspace"
    [ -f "$lexical" ] ||
      fail "missing hook command path '${script_path}' in ${hooks_file} (resolved to ${lexical})"

    resolved=$(readlink -f "$lexical")
    [[ "$resolved" == "${ws_prefix}"* ]] ||
      fail "hook command path '${script_path}' in ${hooks_file} resolves outside workspace"
  done < <(jq -r '.[][] | .[] | if has("hooks") then .hooks[].command else .command end' "$hooks_file")
}

check_hooks_parity() {
  local ws_hooks="$1"
  local root_hooks="$2"
  local group event

  while IFS=$'\t' read -r group event; do
    [ -z "$group" ] && continue
    if ! jq -e --arg g "$group" --arg e "$event" '
      (.[$g] | type == "object") and
      (.[$g][$e] | type == "array" and length > 0)
    ' "$root_hooks" >/dev/null 2>&1; then
      fail "hooks parity error: event '${event}' in group '${group}' from ${ws_hooks} is missing or empty in ${root_hooks}"
    fi
  done < <(jq -r 'to_entries[] | .key as $g | .value | keys_unsorted[] | [$g, .] | @tsv' "$ws_hooks")
}

check_plugin_hooks() {
  local ws="$1"
  local root_hooks="${ws}/hooks.json"
  local ws_hooks="${ws}/.agents/hooks.json"

  validate_hooks_schema "$ws_hooks"
  validate_hooks_schema "$root_hooks"
  check_hooks_parity "$ws_hooks" "$root_hooks"

  local ws_canon agents_canon
  ws_canon=$(readlink -f "$ws")
  agents_canon=$(readlink -f "${ws}/.agents")
  check_hooks_commands "$ws_canon" "$agents_canon" "$ws_hooks"
  check_hooks_commands "$ws_canon" "$ws_canon" "$root_hooks"
}

has_any_plugin_artifact() {
  local ws="$1"
  local rel path

  for rel in "${PLUGIN_ARTIFACT_RELS[@]}"; do
    path="${ws}/${rel}"
    if [ -e "$path" ] || [ -L "$path" ]; then
      return 0
    fi
  done
  return 1
}

check_plugin_packaging() {
  local ws="$1"
  local require_plugin="$2"

  if [ "$require_plugin" -eq 0 ] && ! has_any_plugin_artifact "$ws"; then
    return 0
  fi

  require_jq "plugin packaging"

  check_plugin_symlinks "$ws"
  check_plugin_manifest "$ws"
  check_plugin_rules "$ws"
  check_plugin_hooks "$ws"
}

resolve_diff_base_ref() {
  local ws="$1"
  local base_ref="$2"

  if [ -n "$base_ref" ]; then
    is_commit_ref "$ws" "$base_ref" || fail "base-ref not found: ${base_ref}"
    printf '%s\n' "$base_ref"
    return 0
  fi

  if is_commit_ref "$ws" "main"; then
    printf 'main\n'
  elif is_commit_ref "$ws" "origin/main"; then
    printf 'origin/main\n'
  else
    printf 'notice: neither main nor origin/main exists; skipping committed diff check\n' >&2
  fi
}

check_protected_diff() {
  local ws="$1"
  local base_ref="$2"

  if ! git_in "$ws" rev-parse --git-dir >/dev/null 2>&1; then
    fail "workspace is not a git repository (use --skip-diff to bypass): ${ws}"
  fi

  local resolved_ref
  resolved_ref=$(resolve_diff_base_ref "$ws" "$base_ref") || exit 1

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
  local check_plugin=0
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
      --check-plugin)
        check_plugin=1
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
  check_plugin_packaging "$workspace" "$check_plugin"

  if [ "$skip_diff" -eq 0 ]; then
    check_protected_diff "$workspace" "$base_ref"
  fi

  exit 0
}

main "$@"
