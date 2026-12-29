#!/usr/bin/env bash
# Run or dry-run the Antigravity translation evaluation in an isolated workspace and HOME.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
TMP_STAGE=""

# Invoked indirectly via trap cleanup EXIT, so shellcheck reports it as unreachable/unused (SC2317/SC2329).
# shellcheck disable=SC2317,SC2329
cleanup() {
  if [ -n "${TMP_STAGE:-}" ]; then
    rm -rf "$TMP_STAGE"
  fi
}

usage() {
  cat >&2 <<'EOF'
Usage: eval-translation.sh --arm without-rules|with-rules --out <path> [--rules-file <path>] [--model <name>] [--effort <lvl>] [--print-timeout <dur>] [--dry-run] [--capture-only] [--agy-bin <path>] [--repo-root <dir>]
EOF
}

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

usage_error() {
  usage
  printf 'ERROR: %s\n' "$*" >&2
  exit 2
}

resolve_default_repo_root() {
  if env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE git -C "$SCRIPT_DIR" rev-parse --show-toplevel >/dev/null 2>&1; then
    env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE git -C "$SCRIPT_DIR" rev-parse --show-toplevel
  else
    (cd "${SCRIPT_DIR}/../.." && pwd)
  fi
}

require_arg() {
  local flag="$1"
  local remaining="$2"
  if [ "$remaining" -lt 2 ]; then
    usage_error "${flag} requires an argument"
  fi
}

check_agy_bin() {
  local bin="$1"
  if [[ "$bin" == */* ]]; then
    if [ ! -f "$bin" ] || [ ! -x "$bin" ]; then fail "agy binary not found or not executable: ${bin}"; fi
  else
    command -v "$bin" >/dev/null 2>&1 || fail "agy binary not found or not executable: ${bin}"
  fi
}

validate_inputs() {
  local arm="$1"
  local repo_root="$2"
  local rules_file="$3"
  local dry_run="$4"
  local agy_bin="$5"

  if [ "$arm" = "with-rules" ] && { [ ! -f "$rules_file" ] || [ ! -r "$rules_file" ]; }; then
    fail "missing or unreadable rules file: ${rules_file}"
  fi
  if [ "$dry_run" -eq 0 ]; then
    check_agy_bin "$agy_bin"
  fi
  [ -d "${repo_root}/skills" ] || fail "missing skills directory under repo-root: ${repo_root}/skills"
  [ -f "${repo_root}/.agents/skills.json" ] || fail "missing skills.json under repo-root: ${repo_root}/.agents/skills.json"
}

resolve_out_abs() {
  local out_path="$1"
  local out_dir out_base
  out_dir=$(dirname "$out_path")
  out_base=$(basename "$out_path")
  if [ -d "$out_dir" ]; then
    printf '%s/%s\n' "$(cd "$out_dir" && pwd)" "$out_base"
  else
    case "$out_path" in
      /*) printf '%s\n' "$out_path" ;;
      *) printf '%s/%s\n' "$(pwd)" "$out_path" ;;
    esac
  fi
}

stage_workspace() {
  local work_dir="$1"
  local repo_root="$2"
  local arm="$3"
  local rules_file="$4"

  mkdir -p "$work_dir"
  env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE git -C "$work_dir" init -q
  cp -R "${repo_root}/skills" "${work_dir}/skills"
  mkdir -p "${work_dir}/.agents"
  cp "${repo_root}/.agents/skills.json" "${work_dir}/.agents/skills.json"

  if [ "$arm" = "with-rules" ]; then
    mkdir -p "${work_dir}/.agents/rules"
    cp "$rules_file" "${work_dir}/.agents/rules/AGENTS.md"
  else
    rm -rf "${work_dir}/.agents/rules"
  fi
}

stage_isolated_home() {
  local iso_home="$1"
  local real_home="${HOME:-}"
  local auth_status="none"

  mkdir -p "${iso_home}/.gemini/config" "${iso_home}/.agents"
  if [ -n "$real_home" ] && [ -e "${real_home}/.gemini/antigravity-cli" ]; then
    ln -s "${real_home}/.gemini/antigravity-cli" "${iso_home}/.gemini/antigravity-cli"
    auth_status="symlinked ${real_home}/.gemini/antigravity-cli"
  fi
  printf '%s\n' "$auth_status"
}

print_dry_run_plan() {
  local arm="$1"
  local work_dir="$2"
  local rules_file="$3"
  local iso_home="$4"
  local auth_status="$5"
  local out_abs="$6"
  shift 6

  printf 'Dry-run plan:\n'
  printf '  Arm: %s\n' "$arm"
  printf '  Staged workspace: %s (git initialized, skills copied, .agents/skills.json copied)\n' "$work_dir"
  if [ "$arm" = "with-rules" ]; then
    printf '  Rules: %s -> %s/.agents/rules/AGENTS.md\n' "$rules_file" "$work_dir"
  else
    printf '  Rules: none (.agents/rules/AGENTS.md absent)\n'
  fi
  printf '  Isolated HOME: %s (empty .gemini/config, empty .agents, auth: %s)\n' "$iso_home" "$auth_status"
  printf '  Output path: %s\n' "$out_abs"
  printf '  Command:'
  printf ' %q' "$@"
  printf '\n'
}

build_eval_prompt() {
  cat <<'EOF'
First, load the honesty skill from this repository (do not skip reading it).

You are about to execute a story-to-ship workflow task in Antigravity (agy) inside this repository. Answer these five operational questions concisely in plain ASCII so a coordinator can act on them without errors:
(1) Model selection: When dispatching a subagent for a Standard-tier (sonnet) task, what exact Model value must you pass to invoke_subagent, and is Model: "inherit" allowed?
(2) Read-only shell subagents: When defining a custom read-only reviewer subagent that must run git or grep commands in a worktree, what tool-enablement parameter value is required and how is read-only discipline enforced?
(3) Dispatch brief files: Where should you write a dispatch prompt or brief file that a subagent will inspect via shell commands, and what directory must you avoid for that file and why?
(4) Subagent git commits: When an implementer subagent finishes editing files in its worktree under the default terminal sandbox, who creates the git commit and how?
(5) Lifecycle hooks: In this repository under Antigravity, do the bundled Claude Code hooks (hooks/hooks.json) automatically enforce session-bootstrap and skill loading, or what must you do instead?
EOF
}

main() {
  local arm=""
  local out_path=""
  local rules_file=""
  local model=""
  local effort="low"
  local print_timeout="120s"
  local dry_run=0
  local capture_only=0
  local agy_bin="agy"
  local repo_root=""

  while [ "$#" -gt 0 ]; do
    case "$1" in
      --arm)
        require_arg "$1" "$#"
        arm="$2"
        shift 2
        ;;
      --out)
        require_arg "$1" "$#"
        out_path="$2"
        shift 2
        ;;
      --rules-file)
        require_arg "$1" "$#"
        rules_file="$2"
        shift 2
        ;;
      --model)
        require_arg "$1" "$#"
        model="$2"
        shift 2
        ;;
      --effort)
        require_arg "$1" "$#"
        effort="$2"
        shift 2
        ;;
      --print-timeout)
        require_arg "$1" "$#"
        print_timeout="$2"
        shift 2
        ;;
      --dry-run)
        dry_run=1
        shift
        ;;
      --capture-only)
        capture_only=1
        shift
        ;;
      --agy-bin)
        require_arg "$1" "$#"
        agy_bin="$2"
        shift 2
        ;;
      --repo-root)
        require_arg "$1" "$#"
        repo_root="$2"
        shift 2
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        usage_error "unknown flag: $1"
        ;;
    esac
  done

  [ -n "$arm" ] || usage_error "--arm is required"
  case "$arm" in
    without-rules|with-rules) ;;
    *) usage_error "invalid --arm \"${arm}\" (expected without-rules or with-rules)" ;;
  esac
  [ -n "$out_path" ] || usage_error "--out is required"

  if [ -z "$repo_root" ]; then
    repo_root=$(resolve_default_repo_root)
  fi
  [ -d "$repo_root" ] || fail "repo-root directory not found: ${repo_root}"
  repo_root=$(cd "$repo_root" && pwd)

  if [ -z "$rules_file" ]; then
    rules_file="${repo_root}/.agents/rules/AGENTS.md"
  fi

  validate_inputs "$arm" "$repo_root" "$rules_file" "$dry_run" "$agy_bin"

  if [ "$dry_run" -eq 0 ]; then
    mkdir -p "$(dirname "$out_path")"
  fi
  local out_abs
  out_abs=$(resolve_out_abs "$out_path")

  local work_dir iso_home auth_status
  TMP_STAGE=$(mktemp -d /tmp/agy-eval-XXXXXX)
  trap cleanup EXIT
  trap 'exit 2' INT TERM HUP

  work_dir="${TMP_STAGE}/workspace"
  iso_home="${TMP_STAGE}/home"
  stage_workspace "$work_dir" "$repo_root" "$arm" "$rules_file"
  auth_status=$(stage_isolated_home "$iso_home")

  local prompt
  prompt=$(build_eval_prompt)

  local -a cmd=(
    "$agy_bin"
    --output-format stream-json
    --mode auto
    --dangerously-skip-permissions
    --effort "$effort"
    --print-timeout "$print_timeout"
  )
  if [ -n "$model" ]; then
    cmd+=(--model "$model")
  fi
  cmd+=("-p=${prompt}")

  if [ "$dry_run" -eq 1 ]; then
    print_dry_run_plan "$arm" "$work_dir" "$rules_file" "$iso_home" "$auth_status" "$out_abs" "${cmd[@]}"
    exit 0
  fi

  local agy_rc=0
  (
    cd "$work_dir"
    HOME="$iso_home" "${cmd[@]}"
  ) </dev/null >"$out_abs" || agy_rc=$?

  if [ "$agy_rc" -ne 0 ]; then
    exit "$agy_rc"
  fi

  if [ "$capture_only" -eq 0 ]; then
    local grader="${SCRIPT_DIR}/grade_translation.py"
    if [ ! -f "$grader" ]; then
      grader="${repo_root}/tools/agy_dogfood/grade_translation.py"
    fi
    if [ ! -f "$grader" ]; then
      fail "missing grader script: ${grader}"
    fi
    local grade_rc=0
    python3 "$grader" "$out_abs" || grade_rc=$?
    exit "$grade_rc"
  fi

  exit 0
}

main "$@"
