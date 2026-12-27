#!/usr/bin/env bash
# Mechanical drift check between the core skill tags, the per-turn
# routing block, and skills/session-bootstrap/SKILL.md.
#
# skills/session-bootstrap/references/SKILL_DISPATCH_TABLE.md tags each
# row `core` or `domain` in a Tier column across two layouts: the
# Dispatch Rows tables tag `domain` in the trailing third column
# (`| Task type | Skill | Tier |`), while the Core Skill Tags table
# tags `core` in the second of three columns
# (`| Skill | Tier | Routing trigger (source) |`). Every skill
# tagged `core` there must be named both in the per-turn routing block
# injected by hooks/pre-message-gates.md and in skills/session-bootstrap/SKILL.md.
# This script asserts that contract mechanically: it extracts every
# core-tagged skill name from the dispatch table, then checks both target
# files for each skill with token-boundary matching.
#
# Sibling to hooks/tests/run.sh and hooks/tests/run-bootstrap-gate.sh:
# prints PASS/FAIL per skill and target file and a Total/Pass/Fail
# summary; exits nonzero if any skill is missing from either target.
#
# Optional environment overrides (for isolated testing):
#   DISPATCH_TABLE   default: $REPO_ROOT/skills/session-bootstrap/references/SKILL_DISPATCH_TABLE.md
#   GATES_FILE       default: $REPO_ROOT/hooks/pre-message-gates.md
#   BOOTSTRAP_SKILL  default: $REPO_ROOT/skills/session-bootstrap/SKILL.md

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DISPATCH_TABLE="${DISPATCH_TABLE:-$REPO_ROOT/skills/session-bootstrap/references/SKILL_DISPATCH_TABLE.md}"
GATES_FILE="${GATES_FILE:-$REPO_ROOT/hooks/pre-message-gates.md}"
BOOTSTRAP_SKILL="${BOOTSTRAP_SKILL:-$REPO_ROOT/skills/session-bootstrap/SKILL.md}"

pass=0
fail=0

require_file() {
  local label="$1"
  local path="$2"
  local reason=""
  if [[ ! -f "$path" ]]; then
    reason="not found"
  elif [[ ! -r "$path" ]]; then
    reason="not readable"
  fi
  if [[ -n "$reason" ]]; then
    echo "FAIL: $label $reason at $path"
    echo ""
    echo "Total: 1  Pass: 0  Fail: 1"
    exit 1
  fi
}

require_file "dispatch table" "$DISPATCH_TABLE"
require_file "gates file (hooks/pre-message-gates.md)" "$GATES_FILE"
require_file "bootstrap skill (skills/session-bootstrap/SKILL.md)" "$BOOTSTRAP_SKILL"

# Extract core-tagged skill names: a pipe-table row whose Tier cell (the
# second of three columns in the Core Skill Tags table) is the literal
# word "core" (matched across any non-first cell by `^\|.*\|[[:space:]]*core[[:space:]]*\|`),
# with the skill name as the first backtick-quoted token on that line.
# Dedup preserves first-seen order. A core-tagged row whose skill name
# cannot be extracted is a loud FAIL, not a silent skip -- an unextractable
# name is exactly the kind of malformed row the drift check exists to
# catch, so it must count against the summary.
core_skills=()
unextractable=0
while IFS= read -r row; do
  [[ -z "$row" ]] && continue
  # shellcheck disable=SC2016 # literal backtick chars in the regex, not expansion
  skill="$(grep -oE '`[A-Za-z0-9_-]+`' <<<"$row" | head -1 | tr -d '`')"
  if [[ -z "$skill" ]]; then
    echo "FAIL: core-tagged row with unextractable skill name: $row"
    unextractable=$((unextractable + 1))
    continue
  fi
  already=0
  for existing in "${core_skills[@]}"; do
    [[ "$existing" == "$skill" ]] && already=1 && break
  done
  [[ "$already" -eq 0 ]] && core_skills+=("$skill")
done < <(grep -E '^\|.*\|[[:space:]]*core[[:space:]]*\|' "$DISPATCH_TABLE")

if [[ "${#core_skills[@]}" -eq 0 && "$unextractable" -eq 0 ]]; then
  echo "FAIL: no core-tagged skills found in $DISPATCH_TABLE"
  echo ""
  echo "Total: 1  Pass: 0  Fail: 1"
  exit 1
fi

fail=$((fail + unextractable))

check_skill_in_target() {
  local skill="$1"
  local target_label="$2"
  local target_path="$3"
  if grep -qE -- "(^|[^A-Za-z0-9_-])${skill}([^A-Za-z0-9_-]|$)" "$target_path"; then
    echo "PASS: $skill in $target_label"
    pass=$((pass + 1))
  else
    echo "FAIL: $skill (core-tagged in SKILL_DISPATCH_TABLE.md) not found in $target_label ($target_path)"
    fail=$((fail + 1))
  fi
}

for skill in "${core_skills[@]}"; do
  check_skill_in_target "$skill" "hooks/pre-message-gates.md" "$GATES_FILE"
  check_skill_in_target "$skill" "skills/session-bootstrap/SKILL.md" "$BOOTSTRAP_SKILL"
done

echo ""
echo "Total: $((pass + fail))  Pass: $pass  Fail: $fail"

if [[ "$fail" -gt 0 ]]; then
  exit 1
fi
exit 0
