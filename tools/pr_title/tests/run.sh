#!/bin/sh
# shellcheck disable=SC2016  # injection titles are single-quoted on purpose
# Hermetic test suite for tools/pr_title/check.sh and .github/workflows/pr-title.yml.
# Runs from any working directory. Every case works in scratch directories
# under mktemp -d, removed on exit. POSIX sh only; tools: sh, jq, grep, sed,
# awk and coreutils.
unset CDPATH

ROOT=$(cd "$(dirname "$0")/../../.." && pwd) || exit 1
CHECK="$ROOT/tools/pr_title/check.sh"
WF="$ROOT/.github/workflows/pr-title.yml"
FORMAT_TEXT='<type>[(scope)][!]: <description>'

SCRATCH=$(mktemp -d) || exit 1
trap 'rm -rf "$SCRATCH"' EXIT HUP INT TERM

PASSED=0
FAILED=0
OUT="$SCRATCH/out.txt"
RC=0
RUNDIR=""

# record NAME STATUS DETAIL: STATUS 0 passes; anything else fails and prints a line.
record() {
  if [ "$2" -eq 0 ]; then
    PASSED=$((PASSED + 1))
  else
    FAILED=$((FAILED + 1))
    printf 'FAIL: %s: %s\n' "$1" "$3"
  fi
}

# payload_for TITLE: writes a pull request payload with TITLE; prints its path.
payload_for() {
  P=$(mktemp "$SCRATCH/payload.XXXXXX") || return 1
  jq -n --arg t "$1" '{pull_request:{title:$t}}' >"$P" || return 1
  printf '%s\n' "$P"
}

# run_check ARG...: runs check.sh with ARG... from a fresh directory.
# Sets RC (exit status), OUT (combined output) and RUNDIR (the directory it ran in).
run_check() {
  RUNDIR=$(mktemp -d "$SCRATCH/run.XXXXXX") || return 1
  (cd "$RUNDIR" && sh "$CHECK" "$@") >"$OUT" 2>&1
  RC=$?
}

# expect_rc NAME WANT ARG...: check.sh with ARG... must exit WANT.
expect_rc() {
  name=$1
  want=$2
  shift 2
  run_check "$@"
  if [ "$RC" -eq "$want" ]; then
    record "$name" 0 ""
  else
    record "$name" 1 "exit $RC, want $want"
  fi
}

# expect_title_fail NAME TITLE: exit 1, output holds the title and the format text.
expect_title_fail() {
  name=$1
  t=$2
  P=$(payload_for "$t") || {
    record "$name" 1 "could not build payload"
    return 0
  }
  run_check "$P"
  if [ "$RC" -ne 1 ]; then
    record "$name" 1 "exit $RC, want 1"
  elif ! grep -F -- "$FORMAT_TEXT" "$OUT" >/dev/null 2>&1; then
    record "$name" 1 "output lacks format text $FORMAT_TEXT"
  elif ! grep -F -- "$t" "$OUT" >/dev/null 2>&1; then
    record "$name" 1 "output lacks the title"
  else
    record "$name" 0 ""
  fi
}

# expect_injection NAME WANT TITLE: exit WANT and no file named pwned in the run directory.
expect_injection() {
  name=$1
  want=$2
  t=$3
  P=$(payload_for "$t") || {
    record "$name" 1 "could not build payload"
    return 0
  }
  run_check "$P"
  if [ "$RC" -ne "$want" ]; then
    record "$name" 1 "exit $RC, want $want"
  elif [ -e "$RUNDIR/pwned" ]; then
    record "$name" 1 "a file named pwned was created"
  else
    record "$name" 0 ""
  fi
}

# run_wf_line PAYLOAD: runs the workflow run line from the repository root.
# Sets RC and OUT.
run_wf_line() {
  (cd "$ROOT" && GITHUB_EVENT_PATH="$1" sh -e -c "$RUN_CMD") >"$OUT" 2>&1
  RC=$?
}

# Pass: conventional titles exit 0.
for t in "feat(writing-skills): rebuild a skill test-first" \
  "fix: resolve crash on startup" \
  "feat!: redesign public API" \
  "ci(eval): add case" \
  "feat(a)!: x"; do
  P=$(payload_for "$t") || P=""
  expect_rc "pass: $t" 0 "$P"
done

for ty in feat fix docs test chore refactor style perf ci build; do
  P=$(payload_for "$ty: x") || P=""
  expect_rc "pass: $ty: x" 0 "$P"
done

# Fail: titles that are not conventional exit 1 and print the title and format text.
for t in "Add CSV import support" \
  "revert: undo x" \
  "wip: x" \
  "feat: " \
  "feat:    " \
  "feat(): x" \
  "Feat: x" \
  "feat:x" \
  " feat: x" \
  "xfeat: y"; do
  expect_title_fail "fail: [$t]" "$t"
done

# Fail: a title with a second line exits 1.
NL_TITLE=$(printf 'feat: x\njunk')
P=$(payload_for "$NL_TITLE") || P=""
expect_rc "fail: title with a newline exits 1" 1 "$P"

# Injection: titles holding command substitution or backquotes are data, never executed.
# The titles are single-quoted on purpose so the shell does not expand them here.
expect_injection "injection: conventional title with command substitution" 0 'feat: $(touch pwned)'
expect_injection "injection: non-conventional title with command substitution" 1 'Add $(touch pwned)'
expect_injection "injection: conventional title with backquotes" 0 'feat: `touch pwned`'
expect_injection "injection: non-conventional title with backquotes" 1 'Add `touch pwned`'

# Push payload: an object with no pull_request key exits 0.
PUSH_PAYLOAD="$SCRATCH/push.json"
jq -n '{ref:"refs/heads/main"}' >"$PUSH_PAYLOAD"
expect_rc "push payload exits 0" 0 "$PUSH_PAYLOAD"

# Exit 2: unusable input.
expect_rc "no argument exits 2" 2
expect_rc "missing file exits 2" 2 "$SCRATCH/absent.json"

printf 'not json\n' >"$SCRATCH/bad.json"
expect_rc "invalid JSON exits 2" 2 "$SCRATCH/bad.json"

jq -n '{pull_request:{title:null}}' >"$SCRATCH/null.json"
expect_rc "title null exits 2" 2 "$SCRATCH/null.json"

jq -n '{pull_request:{title:42}}' >"$SCRATCH/number.json"
expect_rc "title number exits 2" 2 "$SCRATCH/number.json"

ln -s "$SCRATCH/none.json" "$SCRATCH/dangling.json"
expect_rc "dangling symlink payload exits 2" 2 "$SCRATCH/dangling.json"

# Exit 0: a symlink to a good payload, and a good payload under an odd directory name.
GOOD=$(payload_for "feat: link") || GOOD=""
ln -s "$GOOD" "$SCRATCH/link.json"
expect_rc "symlink to good payload exits 0" 0 "$SCRATCH/link.json"

ODD_DIR="$SCRATCH/sp $(printf '\303\251')"
mkdir -p "$ODD_DIR"
jq -n --arg t "fix: odd path" '{pull_request:{title:$t}}' >"$ODD_DIR/event.json"
expect_rc "payload under a directory with a space and non-ASCII exits 0" 0 "$ODD_DIR/event.json"

# Workflow file: .github/workflows/pr-title.yml.
# WF_TEXT is the file with full-line and trailing comments removed, so a commented-out
# line cannot satisfy a case.
# Read layouts: inline and block lists for types (an inline list may wrap over lines, read up
# to its closing bracket); for run a one-line plain value or a literal block (run: |). Any
# other run layout (folded, continued, quoted) fails the run cases.
WF_TEXT=""
if [ -f "$WF" ]; then
  WF_TEXT=$(sed -e 's/^[[:space:]]*#.*$//' -e 's/[[:space:]][[:space:]]*#.*$//' "$WF")
fi

# TYPES_TEXT: the inline value (through its closing bracket) and each block-list item of
# every types key, padded with spaces.
TYPES_TEXT=$(printf '%s\n' "$WF_TEXT" | awk '
flow { print " " $0 " "; if ($0 ~ /\]/) flow = 0; next }
/^[[:space:]]*types:/ { sub(/^[[:space:]]*types:/, ""); print " " $0 " "; intypes = 1; flow = ($0 ~ /\[/ && $0 !~ /\]/); next }
intypes && /^[[:space:]]*-[[:space:]]/ { print " " $0 " "; next }
intypes && /^[[:space:]]*$/ { next }
{ intypes = 0 }
')

TYPES_BAD=0
if [ -f "$WF" ] && printf '%s\n' "$WF_TEXT" | grep -Eq '^[[:space:]]*pull_request[[:space:]]*:'; then
  for w in opened edited synchronize reopened; do
    printf '%s\n' "$TYPES_TEXT" | grep -Eq "[^A-Za-z_-]${w}[^A-Za-z_-]" || TYPES_BAD=1
  done
else
  TYPES_BAD=1
fi
record "workflow: pull_request types hold opened, edited, synchronize, reopened" "$TYPES_BAD" "a types line lacks one of the four"

PUSH_BAD=1
if [ -f "$WF" ]; then
  PUSH_BAD=0
  sed -e 's/^[[:space:]]*#.*//' "$WF" | grep -Eq '^[[:space:]]*(-[[:space:]]+)?push[[:space:]]*(:|$)' && PUSH_BAD=1
  sed -e 's/^[[:space:]]*#.*//' "$WF" | grep -Eq '^on:.*[^A-Za-z_]push([^A-Za-z_]|$)' && PUSH_BAD=1
fi
record "workflow: no push trigger" "$PUSH_BAD" "a push trigger is present or the file is missing"

if [ -f "$WF" ] && ! grep -Fq 'github.event.pull_request.title' "$WF"; then
  record "workflow: no line reads github.event.pull_request.title" 0 ""
else
  record "workflow: no line reads github.event.pull_request.title" 1 "a line reads it or the file is missing"
fi

if [ -f "$WF" ] && ! grep -Fq 'continue-on-error' "$WF"; then
  record "workflow: no continue-on-error" 0 ""
else
  record "workflow: no continue-on-error" 1 "continue-on-error present or the file is missing"
fi

# key_present KEY...: succeeds when WF_TEXT holds one of the KEYs as a YAML key. A key sits at
# the start of a line, after "- ", after "{" or after ",", with an optional single or double
# quote around its name and optional spaces before the colon.
key_present() {
  alts=$(printf '%s|' "$@")
  alts=${alts%|}
  printf '%s\n' "$WF_TEXT" |
    grep -Eq "(^|[{,]|-[[:space:]])[[:space:]]*[\"']?($alts)[\"']?[[:space:]]*:"
}

if [ -f "$WF" ] && ! key_present if shell; then
  record "workflow: no if or shell key" 0 ""
else
  record "workflow: no if or shell key" 1 "an if or shell key is present or the file is missing"
fi

if [ -f "$WF" ] && ! key_present branches branches-ignore paths paths-ignore; then
  record "workflow: no branch or path filter" 0 ""
else
  record "workflow: no branch or path filter" 1 "a branch or path filter key is present or the file is missing"
fi

# RUN_CMD: the whole run body of the first step whose run calls pr_title/check.sh, every
# line in order. A plain run value is its text after run:; a block scalar (run: |)
# contributes its more-indented lines, dedented by the indent of its first line.
RUN_CMD=""
if [ -f "$WF" ]; then
  RUN_CMD=$(printf '%s\n' "$WF_TEXT" | awk '
function commit() {
  if (pending && !done && !bad && body ~ /pr_title\/check\.sh/) { printf "%s", body; done = 1 }
  pending = 0
  bad = 0
  body = ""
}
plain && !/^[[:space:]]*$/ {
  match($0, /^[[:space:]]*/)
  if (RLENGTH > plaincol) bad = 1
  plain = 0
}
$0 ~ /^[[:space:]]*(-[[:space:]]+)?run:/ {
  commit()
  match($0, /^[[:space:]]*(-[[:space:]]+)?run:/)
  col = RLENGTH - 4
  rest = substr($0, RLENGTH + 1)
  sub(/^[[:space:]]*/, "", rest)
  inblk = 0
  pending = 1
  if (rest ~ /^\|[-+0-9]*$/) { inblk = 1; blkcol = col; base = -1; next }
  plain = 1; plaincol = col
  body = rest "\n"
  next
}
inblk && /^[[:space:]]*$/ { next }
inblk {
  match($0, /^[[:space:]]*/)
  if (RLENGTH > blkcol) {
    if (base < 0) base = RLENGTH
    line = substr($0, (RLENGTH >= base ? base : RLENGTH) + 1)
    body = body line "\n"
    next
  }
  inblk = 0
  commit()
}
END { commit() }
')
fi
if [ -z "$RUN_CMD" ]; then
  record "workflow: run line exits 0 for conventional title" 1 "no run line calls pr_title/check.sh in a supported layout"
  record "workflow: run line exits 1 for Add CSV import support" 1 "no run line calls pr_title/check.sh in a supported layout"
else
  GOOD_EVENT=$(payload_for "feat(writing-skills): rebuild a skill test-first") || GOOD_EVENT=""
  run_wf_line "$GOOD_EVENT"
  if [ "$RC" -eq 0 ]; then
    record "workflow: run line exits 0 for conventional title" 0 ""
  else
    record "workflow: run line exits 0 for conventional title" 1 "exit $RC, want 0"
  fi

  BAD_EVENT=$(payload_for "Add CSV import support") || BAD_EVENT=""
  run_wf_line "$BAD_EVENT"
  if [ "$RC" -eq 1 ]; then
    record "workflow: run line exits 1 for Add CSV import support" 0 ""
  else
    record "workflow: run line exits 1 for Add CSV import support" 1 "exit $RC, want 1"
  fi
fi

TOTAL=$((PASSED + FAILED))
printf '%s passed, %s failed\n' "$PASSED" "$FAILED"
if [ "$FAILED" -ne 0 ] || [ "$TOTAL" -eq 0 ]; then
  exit 1
fi
exit 0
