#!/bin/sh
# Local mirror of the fast CI checks. It runs, in order, the run blocks of named steps of
# .github/workflows/validate.yml. The workflow stays the single source of the commands; this
# script holds only the list of step names.
#
# Usage: sh scripts/ci-local.sh [--with-guard] [--help]
#   no argument   run the static group, then the tests group (the guard group is skipped)
#   --with-guard  also run the guard group after the tests group; it may fetch origin/main when that ref is missing
#   --help        print usage on standard output and exit 0
# Any other argument prints a usage line on standard error and exits 2.
# Exit: 0 every step passed; 1 a step failed (later steps do not run); 2 bad arguments or a
# step name that the workflow does not hold (checked for every name before any step runs).
#
# Read-only: temp files live only under a mktemp -d directory that an EXIT trap removes.
# Step bodies run as "bash -e" in the repository root, the GitHub default shell for run blocks.

PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
# An exported CDPATH makes cd print its target, which would corrupt the SCRIPT_DIR and ROOT captures.
unset CDPATH

usage_text='usage: sh scripts/ci-local.sh [--with-guard] [--help]'
WITH_GUARD=0
for arg in "$@"; do
  case $arg in
    --with-guard) WITH_GUARD=1 ;;
    --help)
      printf '%s\n' "$usage_text"
      printf '%s\n' "  --with-guard  also run the guard group after the tests group; it may fetch origin/main when that ref is missing"
      printf '%s\n' "  --help        print this usage and exit 0"
      exit 0
      ;;
    *)
      printf '%s\n' "$usage_text" >&2
      exit 2
      ;;
  esac
done

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$SCRIPT_DIR/.." && pwd)
WF=$ROOT/.github/workflows/validate.yml

TMP=$(mktemp -d) || exit 2
trap 'rm -rf "$TMP"' EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

# The step list: one "group|step name" data line per step, between the markers.
# group is static, tests or guard. Lines starting with # are skipped when the list is read.
PLAN=$TMP/plan
: > "$PLAN"
while IFS= read -r entry; do
  case $entry in
    '#'*) continue ;;
  esac
  printf '%s\n' "$entry" >> "$PLAN"
done <<'STEPS_EOF'
# BEGIN STEPS
static|Validate hooks.json
static|Validate .claude-plugin JSON files
static|Validate Antigravity plugin packaging
static|Shellcheck shell scripts
static|Validate SKILL.md frontmatter
static|Reject unquoted colon-space in agents/ and SKILL.md frontmatter values
static|Require one tools line in agents/ frontmatter
tests|Run all hook fixture suites
tests|Run first-action audit tests
tests|Stop turn-log wedge safety (empty stdin)
tests|Hook script smoke test
tests|SessionStart source-branch detector
tests|Run session-events converter unit tests
tests|Run context-measure unit tests
tests|Run phrase-evidence unit tests
tests|Run tier usage script unit tests
tests|Run eval grouping unit tests
tests|Run behavior-index unit tests
tests|Run review-check unit tests
tests|Run role-boundary detector and plan-marker fixtures
tests|Run verify-command check kept test
tests|Run running-a-sprint script tests
tests|Run Antigravity hook dispatcher unit tests
tests|Run eval runner unit tests
tests|Run plan report unit tests
tests|Run Antigravity dogfood script tests
tests|Run dispatch-preflight tests
tests|Run pre-PR check tests
tests|Run two-edit runner tests
tests|Run execution rule check tests
guard|Run validate workflow guard
guard|Run validate workflow guard tests
# END STEPS
STEPS_EOF

# extract_run STEP WORKFLOW OUT: write the run block of STEP to OUT and exit 0. A block scalar
# (run: |) gives its content lines with the ten-space indent removed; a single-line run gives
# its command. Exit 1 when the step has no run key.
# This is a copy of the extract_run function in tools/validate_workflow/run.sh; keep them in step.
extract_run() {
  VW_STEP=$1 awk -v out="$3" '
    BEGIN { state = 0 }
    state == 0 && $0 == "      - name: " ENVIRON["VW_STEP"] { state = 1; next }
    state == 1 && (/^      - / || /^  [A-Za-z]/) { exit }
    state == 1 && /^        run: [|>]/ { state = 2; found = 1; next }
    state == 1 && /^        run: / {
      line = $0
      sub(/^        run: /, "", line)
      print line > out
      found = 1
      exit
    }
    state == 2 && /^[[:space:]]*$/ { print "" > out; next }
    state == 2 && index($0, "          ") == 1 { print substr($0, 11) > out; next }
    state == 2 { exit }
    END { exit !found }
  ' "$2"
}

# Check every listed step before any runs: each name must have a run block in the workflow.
# Body N (the run block of the Nth listed step) goes to TMP/body.N.sh.
check_no=0
while IFS='|' read -r group name; do
  check_no=$((check_no + 1))
  : > "$TMP/body.$check_no.sh"
  if ! extract_run "$name" "$WF" "$TMP/body.$check_no.sh"; then
    printf 'ci-local: step not found: %s\n' "$name" >&2
    exit 2
  fi
done < "$PLAN"

# run_step N NAME: run body N in the root, print [+] NAME on success. On failure print [-] NAME
# and the captured output, then exit 1 so no later step runs.
run_step() {
  rs_no=$1
  rs_name=$2
  rs_out=$TMP/step.$rs_no.out
  if (cd "$ROOT" && bash -e "$TMP/body.$rs_no.sh") < /dev/null > "$rs_out" 2>&1; then
    printf '[+] %s\n' "$rs_name"
  else
    printf '[-] %s\n' "$rs_name"
    cat "$rs_out"
    exit 1
  fi
}

# run_group GROUP: run every listed step of GROUP, in list order.
run_group() {
  run_no=0
  while IFS='|' read -r group name; do
    run_no=$((run_no + 1))
    if [ "$group" = "$1" ]; then
      run_step "$run_no" "$name"
    fi
  done < "$PLAN"
}

run_group static
run_group tests
if [ "$WITH_GUARD" = 1 ]; then
  run_group guard
fi
exit 0
