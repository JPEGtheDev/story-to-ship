#!/bin/sh
# Test suite for tools/validate_workflow/run.sh.
# Each case builds a throwaway git repository: a commit on branch "base" holding
# the real validate.yml and checks.list (unless the case removes one), then a
# commit on branch "head" with one change. run.sh runs against that repository
# and the case checks the exit code and the FINDING id in its output.
# Run from anywhere: sh tools/validate_workflow/tests/run.sh
# Exit: 0 only when every case ran and passed; 1 on any failed case or a wrong
# case count; 2 when the temporary directory cannot be made or VALIDATE_WORKFLOW_TEST_PARTS is not a
# positive integer (00 and 000 are refused too). VALIDATE_WORKFLOW_TEST_PARTS (default 4) sets how
# many parts run at the same time; 1 runs the suite serially.

# An exported CDPATH makes cd print the directory, which corrupts the captures below.
unset CDPATH
# An inherited VW_PART_HERE or VW_PART_RESULT is overwritten here. A part gets its values from the
# part script (see the parallel parts below), so no suite run takes them from its environment.
VW_PART_HERE=
VW_PART_RESULT=
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -n "${VW_PART_HERE:-}" ]; then HERE=$VW_PART_HERE; fi
REPO=$(cd "$HERE/../../.." && pwd)
RUN="$REPO/tools/validate_workflow/run.sh"
# PROOF_RES: the name stem of a finished proof's result files, declared in run.sh. The proof-result
# shims below match TMPDIR/*/PROOF_RES*, so a rename there reaches them without an edit here.
# When run.sh declares no PROOF_RES, the stem falls back to one that matches no result file, so the
# cases still run and report FAIL themselves instead of the suite stopping before any case.
PROOF_RES=$(sed -n 's/^PROOF_RES=//p' "$RUN")
if [ -z "$PROOF_RES" ]; then
  PROOF_RES=no-proof-res-declared
fi
# CONTROL_TREE: the name stem of a control job's copied tree, declared in run.sh. The cp shim below
# matches */CONTROL_TREE*, so a rename there reaches it without an edit here. When run.sh declares
# no CONTROL_TREE, the stem falls back to one that matches no directory, so the case reports FAIL itself.
CONTROL_TREE=$(sed -n 's/^CONTROL_TREE=//p' "$RUN")
if [ -z "$CONTROL_TREE" ]; then
  CONTROL_TREE=no-control-tree-declared
fi
REAL_WF="$REPO/.github/workflows/validate.yml"
SIZE_STEP="Enforce size cap on core skills"
SIZE_FILE="skills/honesty/SKILL.md"
EXPECTED_CASES=91
export VALIDATE_WORKFLOW_JOBS=1

TMP=$(mktemp -d) || exit 2
PART_PIDS=
TREE_PIDS=

# add_tree PID: add PID and each of its descendants to TREE_PIDS, the parent before its children.
# This is the reverse of kill_tree in tools/validate_workflow/run.sh: a shell that gets TERM while
# its foreground child still runs has the signal pending, so it cannot start its next command unhandled.
# shellcheck disable=SC2317,SC2329
add_tree() {
  TREE_PIDS="$TREE_PIDS $1"
  if command -v pgrep > /dev/null 2>&1; then
    for at_child in $(pgrep -P "$1" 2> /dev/null); do
      add_tree "$at_child"
    done
  fi
}

# sp_alive: succeed while a process of TREE_PIDS that is not a part shell is alive.
# shellcheck disable=SC2317,SC2329
sp_alive() {
  for sp_pid in $TREE_PIDS; do
    case " $PART_PIDS " in *" $sp_pid "*) continue ;; esac
    if kill -0 "$sp_pid" 2> /dev/null; then
      return 0
    fi
  done
  return 1
}

# stop_parts: TERM the parts and all their descendants, each parent before its children (TREE_PIDS
# order from add_tree), wait a bounded time for the descendants to end, then KILL what is left and
# reap the parts.
# shellcheck disable=SC2317,SC2329
stop_parts() {
  TREE_PIDS=
  for sp_pid in $PART_PIDS; do
    add_tree "$sp_pid"
  done
  for sp_pid in $TREE_PIDS; do
    kill -TERM "$sp_pid" 2> /dev/null
  done
  sp_tries=0
  while [ "$sp_tries" -lt 10 ] && sp_alive; do
    sleep 1
    sp_tries=$((sp_tries + 1))
  done
  for sp_pid in $TREE_PIDS; do
    if kill -0 "$sp_pid" 2> /dev/null; then
      kill -KILL "$sp_pid" 2> /dev/null
    fi
  done
  for sp_pid in $PART_PIDS; do
    wait "$sp_pid" 2> /dev/null
  done
  PART_PIDS=
}

# cleanup: stop the parts of a parallel run if any are left, then remove TMP. It runs on EXIT and
# keeps the exit status.
# shellcheck disable=SC2317,SC2329
cleanup() {
  cl_status=$?
  if [ -n "$PART_PIDS" ]; then
    stop_parts
  fi
  rm -rf "$TMP"
  exit "$cl_status"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
CASES=0
FAILS=0

# Adds one probe step before the first named step; used by the new-step cases.
ADD_STEP_AWK='
  !added && /^      - name: / {
    print "      - name: Probe new step"
    print "        run: |"
    print "          echo probe"
    print ""
    added = 1
  }
  { print }'

# Step block for the symlink probe: its run needs skills/honesty/LINK.md to be a link
# whose target is non-empty. The block is passed through ENVIRON, so it is not escaped.
PROBE_LINK_BLOCK='      - name: Probe symlink in the tree
        run: |
          test -L skills/honesty/LINK.md || { echo "LINK is not a link"; exit 1; }
          test -s skills/honesty/LINK.md || { echo "LINK target is empty"; exit 1; }'

# Step block for the frontmatter probe: its run reads the frontmatter of agents/implementer.md
# (up to the second line that is exactly ---) and prints INVALID FRONTMATTER VALUE for a line
# with a colon followed by a space after the key. Read through a heredoc, so it is not escaped.
PROBE_FM_BLOCK=$(cat <<'EOF'
      - name: Probe frontmatter values
        run: |
          awk 'NR == 1 && $0 != "---" { exit 1 } NR > 1 && $0 == "---" { exit 0 } /^[a-z-]+: .*: / { print "INVALID FRONTMATTER VALUE: " $0; exit 1 }' agents/implementer.md
EOF
)

# Step block for the append and insert-before probes: it reads SIZE_FILE and exits 1 with
# "echo two" in its output when a line reading exactly "echo two" is present. The unmodified
# file passes; a mode that writes the line makes the must-fail run fail with "two".
PROBE_APPEND_BLOCK="      - name: Probe appended line
        run: |
          if grep -qx \"echo two\" $SIZE_FILE; then echo \"appended line found: echo two\"; exit 1; fi"

# Step block for the replace probe: its run needs .claude/hooks/session-start.sh to be a link.
# The replace case turns the link into a regular file, so the probe prints "is not a symlink".
PROBE_REPLACE_BLOCK='      - name: Probe replaced symlink
        run: |
          test -L .claude/hooks/session-start.sh || { echo "session-start.sh is not a symlink"; exit 1; }'

# commit_all REPO MESSAGE: stage everything and commit, allowing an empty commit.
commit_all() {
  git -C "$1" add -A &&
    git -C "$1" -c user.name=test -c user.email=test@example.invalid \
      -c commit.gpgsign=false commit -q --allow-empty -m "$2"
}

# set_content FILE: replace FILE with standard input, staged through a temp file.
set_content() {
  cat > "$TMP/edit.tmp" && mv "$TMP/edit.tmp" "$1"
}

# make_list WORKFLOW: print one step line for every step in WORKFLOW and nothing else.
make_list() {
  grep -E '^      - name: ' "$1" | sed 's/^      - name: //' | while IFS= read -r name; do
    printf 'step\t%s\n' "$name"
  done
}

# add_rows WORKFLOW WITH_PENDING: print the rows that complete a list made by make_list. The
# size step gets its seven covers lines and one proof line. When WITH_PENDING is 1, every other
# step also gets a pending line with a coverage debt reason; without it, no pending line is printed, so a
# head list written with add_rows holds none. A case that needs a complete list appends this
# output after make_list.
add_rows() {
  grep -E '^      - name: ' "$1" | sed 's/^      - name: //' | while IFS= read -r name; do
    if [ "$name" = "$SIZE_STEP" ]; then
      for path in skills/honesty/SKILL.md skills/communication/SKILL.md \
        skills/subagent-driven-development/SKILL.md skills/two-stage-review/SKILL.md \
        skills/running-a-sprint/SKILL.md skills/session-bootstrap/SKILL.md skills/sprint-close-out/SKILL.md; do
        printf 'covers\t%s\t%s\n' "$name" "$path"
      done
      printf 'proof\t%s\t-\t%s\toversize\texceeding the 20000-character limit\n' \
        "$name" "$SIZE_FILE"
    elif [ "${2:-}" = 1 ]; then
      printf 'pending\t%s\tcoverage debt\n' "$name"
    fi
  done
}

# copy_size_files REPO: copy the seven files the size step covers from the real
# repository into REPO, so the size step's control run can read them.
copy_size_files() {
  for path in skills/honesty/SKILL.md skills/communication/SKILL.md \
    skills/subagent-driven-development/SKILL.md skills/two-stage-review/SKILL.md \
    skills/running-a-sprint/SKILL.md skills/session-bootstrap/SKILL.md skills/sprint-close-out/SKILL.md; do
    mkdir -p "$1/$(dirname "$path")" && cp "$REPO/$path" "$1/$path" || return 1
  done
}

# make_base REPO WITH_LIST: base commit on branch base holding the real workflow,
# the size step's seven covered files and, when WITH_LIST is 1, a complete checks.list.
make_base() {
  mkdir -p "$1/.github/workflows" "$1/tools/validate_workflow"
  git -C "$1" init -q && git -C "$1" symbolic-ref HEAD refs/heads/base || return 1
  cp "$REAL_WF" "$1/.github/workflows/validate.yml"
  copy_size_files "$1" || return 1
  if [ "$2" = 1 ]; then
    make_list "$1/.github/workflows/validate.yml" > "$1/tools/validate_workflow/checks.list"
    add_rows "$1/.github/workflows/validate.yml" 1 >> "$1/tools/validate_workflow/checks.list"
  fi
  commit_all "$1" "base"
}

# use_head REPO: create branch head at the current base commit, then drop the pending lines
# from the working-tree checks.list, so the head list holds none. The Act commit of each case
# carries the dropped lines; the base commit keeps them.
use_head() {
  git -C "$1" checkout -q -b head || return 1
  head_list="$1/tools/validate_workflow/checks.list"
  if [ -f "$head_list" ]; then
    awk -F "$(printf '\t')" '$1 != "pending"' "$head_list" | set_content "$head_list"
  fi
}

# set_proof LIST STEP ENV TARGET MODE SUBSTRING: replace the pending or proof entry
# of STEP in LIST with a proof entry built from the arguments. When LIST holds neither
# for STEP, append one proof entry built from the arguments.
set_proof() {
  awk -v s="$2" -v e="$3" -v t="$4" -v m="$5" -v x="$6" 'BEGIN { FS = OFS = "\t" }
    ($1 == "pending" || $1 == "proof") && $2 == s { print "proof", s, e, t, m, x; done = 1; next }
    { print }
    END { if (!done) print "proof", s, e, t, m, x }
  ' "$1" | set_content "$1"
}

# check_run LABEL REPO EXPECT_RC FINDING [inner] [TEXT]: run run.sh against REPO and
# report PASS or FAIL. FINDING is an id such as R1, or - to check the exit code only.
# The optional fifth argument "inner" exports VALIDATE_WORKFLOW_INNER=1 to the
# suite; any other call (such as -) runs the suite with that variable unset.
# The optional sixth argument TEXT must appear as a fixed string in the combined
# stdout and stderr of the run.
check_run() {
  CASES=$((CASES + 1))
  out="$TMP/run$CASES.out"
  if [ "${5:-}" = inner ]; then
    env VALIDATE_WORKFLOW_INNER=1 VALIDATE_WORKFLOW_ROOT="$2" VALIDATE_WORKFLOW_BASE=base \
      sh "$RUN" > "$out" 2>&1
  else
    env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$2" VALIDATE_WORKFLOW_BASE=base \
      sh "$RUN" > "$out" 2>&1
  fi
  rc=$?
  bad=0
  if [ "$rc" -ne "$3" ]; then
    echo "FAIL: $1: exit $rc, expected $3"
    bad=1
  fi
  if [ "$4" != "-" ] && ! grep -F "FINDING $4" "$out" > /dev/null; then
    echo "FAIL: $1: no FINDING $4 line in output"
    bad=1
  fi
  if [ -n "${6:-}" ] && ! grep -F "$6" "$out" > /dev/null; then
    echo "FAIL: $1: output lacks '$6'"
    bad=1
  fi
  if [ "$bad" -eq 0 ]; then
    echo "PASS: $1"
  else
    FAILS=$((FAILS + 1))
    sed -n '1,3p' "$out" | sed 's/^/  | /'
  fi
}

# check_jobs LABEL REPO JOBS_VALUE INNER_FLAG EXPECT_RC: run run.sh against REPO with
# VALIDATE_WORKFLOW_JOBS set to JOBS_VALUE (an empty JOBS_VALUE is set and stays empty) and
# report PASS or FAIL. The optional fourth argument "inner" exports VALIDATE_WORKFLOW_INNER=1;
# any other call (such as -) runs the suite with that variable unset. Stdout and stderr are
# captured separately. For EXPECT_RC 2, stderr must hold the fixed string VALIDATE_WORKFLOW_JOBS
# and only printable ASCII bytes, and stdout must hold no line that starts with PROOF. The
# first failed assertion is the one reported, so each case adds at most one FAIL line.
check_jobs() {
  CASES=$((CASES + 1))
  out="$TMP/jobs$CASES.out"
  err="$TMP/jobs$CASES.err"
  if [ "$4" = inner ]; then
    env VALIDATE_WORKFLOW_INNER=1 VALIDATE_WORKFLOW_ROOT="$2" VALIDATE_WORKFLOW_BASE=base \
      VALIDATE_WORKFLOW_JOBS="$3" sh "$RUN" > "$out" 2> "$err"
  else
    env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$2" VALIDATE_WORKFLOW_BASE=base \
      VALIDATE_WORKFLOW_JOBS="$3" sh "$RUN" > "$out" 2> "$err"
  fi
  rc=$?
  reason=""
  if [ "$rc" -ne "$5" ]; then
    reason="exit $rc, expected $5"
  elif [ "$5" -eq 2 ] && ! grep -F "VALIDATE_WORKFLOW_JOBS" "$err" > /dev/null; then
    reason="stderr lacks VALIDATE_WORKFLOW_JOBS"
  elif [ "$5" -eq 2 ] && LC_ALL=C grep -q '[^ -~]' "$err"; then
    reason="stderr holds a byte outside printable ASCII"
  elif [ "$5" -eq 2 ] && grep -q '^PROOF' "$out"; then
    reason="stdout has a line starting with PROOF"
  fi
  if [ -z "$reason" ]; then
    echo "PASS: $1"
  else
    echo "FAIL: $1: $reason"
    FAILS=$((FAILS + 1))
  fi
}

# PROBE_CHECK: the closing test of a probe step. It exits 1 with "echo two" in its output when
# SIZE_FILE holds the line "echo two"; the control run of a probe passes and the must-fail run fails.
PROBE_CHECK="if grep -qx \"echo two\" $SIZE_FILE; then echo \"appended line found: echo two\"; exit 1; fi"

# step_block NAME BODY: print a workflow step named NAME whose run block is the one line BODY.
# BODY goes through printf %s, so its dollar signs reach the workflow file unexpanded.
step_block() {
  printf '      - name: %s\n        run: |\n          %s\n' "$1" "$2"
}

# add_steps_first REPO BLOCKS: insert BLOCKS before the first named step of the head workflow.
add_steps_first() {
  VW_BLOCK=$2 awk '!added && /^      - name: / { print ENVIRON["VW_BLOCK"]; added = 1 } { print }' \
    "$1/.github/workflows/validate.yml" | set_content "$1/.github/workflows/validate.yml"
}

# probe_body LOG: the run body of a probe step. It appends S to LOG, sleeps 1 second, appends E
# to LOG, then runs PROBE_CHECK.
probe_body() {
  printf 'echo S >> %s; sleep 1; echo E >> %s; %s' "$1" "$1" "$PROBE_CHECK"
}

# probe_pid_body PIDS TAIL: the run body of a probe step that appends its shell pid to PIDS,
# sleeps 2 seconds, then runs TAIL.
probe_pid_body() {
  printf 'echo $$ >> %s; sleep 2; %s' "$1" "$2"
}

# probe_steps LOG NAME...: print one probe step per NAME, each with the run body probe_body LOG.
probe_steps() {
  ps_log=$1
  shift
  for ps_name in "$@"; do
    step_block "$ps_name" "$(probe_body "$ps_log")"
  done
}

# list_probe NAME [TEXT]: print the step entry of NAME and its append proof row. The row expects
# TEXT (default two) in the must-fail output and appends "echo two" to SIZE_FILE.
list_probe() {
  printf 'step\t%s\nproof\t%s\t-\t%s\tappend\t%s\techo two\n' "$1" "$1" "$SIZE_FILE" "${2:-two}"
}

# run_par REPO JOBS OUT ERR: run run.sh against REPO with VALIDATE_WORKFLOW_JOBS=JOBS and the inner
# guard unset; stdout goes to OUT, stderr to ERR, and the exit status is left in RC.
run_par() {
  env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$1" VALIDATE_WORKFLOW_BASE=base \
    VALIDATE_WORKFLOW_JOBS="$2" sh "$RUN" > "$3" 2> "$4"
  RC=$?
}

# par_result LABEL REASON: count one case; print PASS when REASON is empty, else FAIL with REASON.
par_result() {
  CASES=$((CASES + 1))
  if [ -z "$2" ]; then
    echo "PASS: $1"
  else
    echo "FAIL: $1: $2"
    FAILS=$((FAILS + 1))
  fi
}

# mini_suite DIR BLOCKS COUNT: write the throwaway suite DIR/tools/validate_workflow/tests/run.sh. It
# holds the preamble of this file with EXPECTED_CASES set to COUNT, the case blocks in file BLOCKS,
# and the epilogue from the "# Suite end" marker on. DIR also gets a copy of run.sh.
mini_suite() {
  mkdir -p "$1/tools/validate_workflow/tests" "$1/tools/validate_workflow" || return 1
  cp "$RUN" "$1/tools/validate_workflow/run.sh" || return 1
  {
    awk '/^# Case/ { exit } { print }' "$HERE/run.sh" | sed "s/^EXPECTED_CASES=.*/EXPECTED_CASES=$3/"
    cat "$2"
    awk '/^# Suite end:/ { found = 1 } found { print }' "$HERE/run.sh"
  } > "$1/tools/validate_workflow/tests/run.sh"
}

# step_run STEP OUT: write the run block of the step named STEP in REAL_WF to OUT. The awk is the
# one in extract_run in tools/validate_workflow/run.sh: a block scalar gives its content lines with
# the ten-space indent removed, and the block ends at the next step line or top-level key.
step_run() {
  VW_STEP=$1 awk -v out="$2" '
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
  ' "$REAL_WF"
}

# make_hook_tree DIR: write DIR/hooks/session-start.sh, a stub SessionStart hook. It reads the
# source from the JSON on stdin and prints the banner for that source. The source named in the
# environment variable BIG_SRC also gets 200000 filler bytes. A startup text ends with the line
# First Tool Call; the startup banner appears only when BIG_SRC is startup. The text is built
# through jq -Rs, which takes it on stdin, so no large value passes through argv.
make_hook_tree() {
  mkdir -p "$1/hooks"
  cat > "$1/hooks/session-start.sh" <<'STUB'
#!/bin/bash
src=$(jq -r '.source')
{
  case "$src" in
    compact) printf '%s\n' '[CONTINUATION: source=compact]' 'Skill(session-bootstrap)' ;;
    resume) printf '%s\n' '[CONTINUATION: source=resume]' ;;
    startup) if [ "$BIG_SRC" = startup ]; then printf '%s\n' '[CONTINUATION: source=startup]'; fi ;;
  esac
  if [ "$src" = "$BIG_SRC" ]; then head -c 200000 /dev/zero | tr '\0' 'x'; printf '\n'; fi
  if [ "$src" = startup ]; then printf '%s\n' 'First Tool Call'; fi
} | jq -Rs '{hookSpecificOutput:{additionalContext:.}}'
STUB
}

# run_ten TREE BLOCKFILE BIGSRC TEXT: run BLOCKFILE 10 times in TREE with BIG_SRC set to BIGSRC
# and stdin from /dev/null. Sets RT_ZERO to the runs that exit 0, RT_ONE to the runs that exit 1,
# and RT_TEXT to the runs whose output holds TEXT.
run_ten() {
  RT_ZERO=0
  RT_ONE=0
  RT_TEXT=0
  rt_i=0
  while [ "$rt_i" -lt 10 ]; do
    rt_i=$((rt_i + 1))
    rt_out="$TMP/ten-$rt_i.out"
    ( cd "$1" && BIG_SRC="$3" bash -eo pipefail "$2" < /dev/null > "$rt_out" 2>&1 )
    rt_rc=$?
    if [ "$rt_rc" -eq 0 ]; then
      RT_ZERO=$((RT_ZERO + 1))
    elif [ "$rt_rc" -eq 1 ]; then
      RT_ONE=$((RT_ONE + 1))
    fi
    if grep -F -- "$4" "$rt_out" > /dev/null; then
      RT_TEXT=$((RT_TEXT + 1))
    fi
  done
}

# count_quiet_pipes FILE: print how many places in FILE pipe output into a quiet grep. A line
# ending in a backslash is joined with the next line first. A match is a segment after a single
# pipe (not ||) that starts with grep, optionally after LC_ALL=C, and has a quiet flag word: -q, a
# short-flag cluster holding q, --quiet or --silent. A segment ends at ||, ; or &. It does not count
# `|& grep -q`, `egrep -q`, or a pipe that ends a line with no backslash; a search found none of
# these feeding a quiet grep in validate.yml today.
count_quiet_pipes() {
  awk '
    function scan(t,   n, i, j, m, s, w, seg, words) {
      gsub(/\|\|/, "\001", t)
      n = split(t, seg, "|")
      for (i = 2; i <= n; i++) {
        s = seg[i]
        sub(/\001.*/, "", s)
        sub(/[;&].*/, "", s)
        sub(/^[ \t]+/, "", s)
        sub(/^LC_ALL=C[ \t]+/, "", s)
        if (s !~ /^grep([ \t]|$)/) continue
        m = split(s, words, /[ \t]+/)
        for (j = 2; j <= m; j++) {
          w = words[j]
          if (w == "-q" || w == "--quiet" || w == "--silent" || w ~ /^-[A-Za-z]*q[A-Za-z]*$/) {
            count++
            break
          }
        }
      }
    }
    BEGIN { count = 0; buf = "" }
    /\\$/ { buf = buf substr($0, 1, length($0) - 1) " "; next }
    { scan(buf $0); buf = "" }
    END { if (buf != "") scan(buf); print count + 0 }
  ' "$1"
}

# check_quiet_count LABEL TEXT WANT: write TEXT to a sample file and count its quiet pipes. When the
# count is not WANT, append a note to reason and set qc_bad to 1.
check_quiet_count() {
  printf '%s\n' "$2" > "$TMP/quiet-sample.sh"
  qc_got=$(count_quiet_pipes "$TMP/quiet-sample.sh")
  if [ "$qc_got" != "$3" ]; then
    reason="${reason:+$reason; }sample $1 counts $qc_got quiet pipes, expected $3"
    qc_bad=1
  fi
}

# is_alive PID: exit 0 only when PID exists and is not a zombie. kill -0 also succeeds on a zombie (a
# process that ended but was not reaped), so the state from ps decides: an empty state or one that
# starts with Z counts as dead.
is_alive() {
  kill -0 "$1" 2> /dev/null || return 1
  ia_stat=$(ps -o stat= -p "$1" 2> /dev/null | tr -d ' ')
  case $ia_stat in
    '' | Z*) return 1 ;;
  esac
  return 0
}

# peak_overlap LOG: print the most S lines open at once in LOG; each E line closes one.
peak_overlap() {
  awk '$0 == "S" { n++; if (n > m) m = n } $0 == "E" { n-- } END { print m + 0 }' "$1"
}

# in_order FILE TEXT...: exit 0 when each TEXT occurs in FILE as a fixed string, each on a later
# line than the one before it.
in_order() {
  io_file=$1
  shift
  io_prev=0
  for io_text in "$@"; do
    io_n=$(grep -nF -- "$io_text" "$io_file" | head -n 1 | cut -d: -f1)
    [ -n "$io_n" ] && [ "$io_n" -gt "$io_prev" ] || return 1
    io_prev=$io_n
  done
}

# Negative control: the run block of the "SessionStart source-branch detector" step as it stood
# before the here-string change. It is kept verbatim, with its five printf | grep -q pipes, so the control
# legs of the cases below show the fault: the pipes fail under pipefail when grep -q exits early.
MAIN_DETECTOR_BLOCK="$TMP/main-detector.block"
cat > "$MAIN_DETECTOR_BLOCK" <<'MAIN_DETECTOR'
set -e
cont=$(printf '{"source":"compact"}' | bash hooks/session-start.sh | jq -r '.hookSpecificOutput.additionalContext')
printf '%s' "$cont" | grep -q "CONTINUATION: source=compact" \
  || { echo "FAILED: compact source did not produce continuation banner"; exit 1; }
printf '%s' "$cont" | grep -q "Skill(session-bootstrap)" \
  || { echo "FAILED: continuation banner missing the reload instruction"; exit 1; }
res=$(printf '{"source":"resume"}' | bash hooks/session-start.sh | jq -r '.hookSpecificOutput.additionalContext')
printf '%s' "$res" | grep -q "CONTINUATION: source=resume" \
  || { echo "FAILED: resume source did not produce continuation banner"; exit 1; }
fresh=$(printf '{"source":"startup"}' | bash hooks/session-start.sh | jq -r '.hookSpecificOutput.additionalContext')
if printf '%s' "$fresh" | grep -q "CONTINUATION:"; then
  echo "FAILED: startup source leaked continuation banner"; exit 1; fi
printf '%s' "$fresh" | grep -q "First Tool Call" \
  || { echo "FAILED: fresh injection missing Iron-Laws block"; exit 1; }
echo "[+] SessionStart source branching verified (compact->banner+reload, startup->no banner)"

MAIN_DETECTOR

# gitdir_probe_block ROOTOBJ: print the Probe private git dir step. Its run block checks the
# private git dir of a proof tree; ROOTOBJ is the absolute objects directory that alternates
# must name. Read through a quoted heredoc, so the dollar signs and quotes stay literal; sed
# fills in ROOTOBJ and SIZE_FILE.
gitdir_probe_block() {
  sed -e "s|ROOTOBJ|$1|" -e "s|SIZE_FILE|$SIZE_FILE|" <<'EOF'
      - name: Probe private git dir
        run: |
          test -d .git
          test ! -L .git/objects
          test -d .git/objects
          grep -qxF "ROOTOBJ" .git/objects/info/alternates
          test -z "$(find .git/objects -type f ! -path '*/info/*')"
          git cat-file -e 'HEAD^{commit}'
          if grep -qx "echo two" SIZE_FILE; then echo "appended line found: echo two"; exit 1; fi
EOF
}

# gitdir_insert REPO BLOCK: insert BLOCK before the first named step of the head workflow of REPO,
# with a blank line after it, as case z does.
gitdir_insert() {
  VW_BLOCK=$2 awk '!added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 } { print }' \
    "$1/.github/workflows/validate.yml" | set_content "$1/.github/workflows/validate.yml"
}

# gitdir_rows REPO NAME: append the step row of NAME and its append proof row for SIZE_FILE to the
# head checks.list of REPO, with the seventh field of case z.
gitdir_rows() {
  printf 'step\t%s\nproof\t%s\t-\t%s\tappend\ttwo\t%s\n' "$2" "$2" "$SIZE_FILE" "echo \$HOME\\necho two" \
    >> "$1/tools/validate_workflow/checks.list"
}

# gitdir_run ROOT OUT: run run.sh against ROOT with the inner guard unset and the base branch
# "base"; stdout and stderr go to OUT and the exit status is left in GRC.
gitdir_run() {
  env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$1" VALIDATE_WORKFLOW_BASE=base \
    sh "$RUN" > "$2" 2>&1
  GRC=$?
}

# Parallel parts. VALIDATE_WORKFLOW_TEST_PARTS (default 4) sets how many parts run at the same time.
# A value above 1 makes this shell (when it is not a part itself) write one part script per part:
# the preamble of this file, then the case blocks whose index modulo the part count is the part
# number, then the epilogue from the "Suite end" marker on. The two preamble lines that assign
# VW_PART_HERE and VW_PART_RESULT are replaced in each part by lines that take the values this shell
# passes in VW_TEST_HERE and VW_TEST_RESULT; the part then unsets those two, so no case inherits them.
# The cases whose header starts "# Case par-term" run alone: they are left out of the N round-robin
# parts and go into one more part, "alone", which starts only after the N parts have ended and been
# printed. Their TERM checks wait a bounded time for a probe to start, and the load of the other parts
# makes that wait too short. Serial mode runs every case in one shell, in file order, as before.
# The parts run in the background with TMPDIR in their own folder under TMP, and their output is
# printed part by part, then the one total line.
PARTS=${VALIDATE_WORKFLOW_TEST_PARTS-4}
parts_ok=1
case "$PARTS" in '' | *[!0-9]*) parts_ok=0 ;; esac
case "$PARTS" in *[1-9]*) ;; *) parts_ok=0 ;; esac
if [ "$parts_ok" -eq 0 ]; then
  echo "FAIL: suite: VALIDATE_WORKFLOW_TEST_PARTS must be a positive integer, got '$PARTS'"
  exit 2
fi
# make_part NAME K: write the part script of NAME into TMP and make its TMPDIR folder. K is the part
# number, or alone for the cases that run alone. The two preamble lines that assign VW_PART_HERE and
# VW_PART_RESULT become lines that take VW_TEST_HERE and VW_TEST_RESULT; the unset follows them.
make_part() {
  mkdir "$TMP/part-$1" || return 1
  awk -v k="$2" -v n="$PARTS" '
    BEGIN { block = -1 }
    /^# Suite end:/ { past = 1 }
    /^# Case/ && !past { block++; alone = ($0 ~ /^# Case par-term/) ? 1 : 0 }
    block < 0 && /^VW_PART_HERE=$/ { print "VW_PART_HERE=$VW_TEST_HERE"; next }
    block < 0 && /^VW_PART_RESULT=$/ { print "VW_PART_RESULT=$VW_TEST_RESULT"; print "unset VW_TEST_HERE VW_TEST_RESULT"; next }
    past || block < 0 || (k == "alone" ? alone : (!alone && (block % n) == (k + 0))) { print }
  ' "$HERE/run.sh" > "$TMP/part-$1.sh"
}

# report_part NAME STATUS: print the log of part NAME whole, then count its result line. A part that
# left no result is a FAIL, and so is a part whose exit status STATUS is not 0.
report_part() {
  cat "$TMP/part-$1.log"
  rp_pc=
  rp_pf=
  if [ -f "$TMP/part-$1.res" ]; then
    read -r rp_pc rp_pf < "$TMP/part-$1.res" || true
  fi
  case "$rp_pc" in '' | *[!0-9]*) rp_pc= ;; esac
  case "$rp_pf" in '' | *[!0-9]*) rp_pf= ;; esac
  if [ -z "$rp_pc" ] || [ -z "$rp_pf" ]; then
    echo "FAIL: suite: part $1 left no result (exit status $2)"
    FAILS=$((FAILS + 1))
  else
    if [ "$2" -ne 0 ]; then
      echo "FAIL: suite: part $1 exited with status $2"
      FAILS=$((FAILS + 1))
    fi
    CASES=$((CASES + rp_pc))
    FAILS=$((FAILS + rp_pf))
  fi
}

if [ -z "${VW_PART_RESULT:-}" ] && [ "$PARTS" -gt 1 ]; then
  part_k=0
  while [ "$part_k" -lt "$PARTS" ]; do
    make_part "$part_k" "$part_k" || exit 2
    VW_TEST_HERE=$HERE VW_TEST_RESULT=$TMP/part-$part_k.res TMPDIR=$TMP/part-$part_k \
      sh "$TMP/part-$part_k.sh" > "$TMP/part-$part_k.log" 2>&1 &
    PART_PIDS="$PART_PIDS $!"
    part_k=$((part_k + 1))
  done
  part_k=0
  for part_pid in $PART_PIDS; do
    wait "$part_pid"
    report_part "$part_k" "$?"
    part_k=$((part_k + 1))
  done
  PART_PIDS=
  make_part alone alone || exit 2
  VW_TEST_HERE=$HERE VW_TEST_RESULT=$TMP/part-alone.res TMPDIR=$TMP/part-alone \
    sh "$TMP/part-alone.sh" > "$TMP/part-alone.log" 2>&1 &
  PART_PIDS=$!
  wait "$PART_PIDS"
  alone_status=$?
  PART_PIDS=
  report_part alone "$alone_status"
  if [ "$CASES" -ne "$EXPECTED_CASES" ]; then
    echo "FAIL: suite: ran $CASES cases, expected $EXPECTED_CASES"
    FAILS=$((FAILS + 1))
  fi
  echo "CASES RUN: $CASES; FAILED: $FAILS"
  if [ "$FAILS" -ne 0 ] || [ "$CASES" -eq 0 ]; then
    exit 1
  fi
  exit 0
fi

# Case a: control. Head equals base and the list holds an entry for every step.
# Arrange
repo="$TMP/a"
make_base "$repo" 1
use_head "$repo"
# Act
commit_all "$repo" "head: no change"
# Assert
check_run "a control" "$repo" 0 -

# Case b: a base step removed from the head workflow.
# Arrange
repo="$TMP/b"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk -v t="Hook script smoke test" '
  /^      - / || /^  [A-Za-z]/ { skip = ($0 == "      - name: " t) }
  !skip { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: drop a step"
# Assert
check_run "b step removed" "$repo" 1 R1

# Case c: a covers path dropped from the size step's for line.
# Arrange
repo="$TMP/c"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '/for f in skills\/honesty\/SKILL\.md / { sub(/skills\/honesty\/SKILL\.md /, "") } { print }' \
  "$wf" | set_content "$wf"
commit_all "$repo" "head: drop covers path from for line"
# Assert
check_run "c covers path dropped" "$repo" 1 R1

# Case d: a covers path left only on a comment line inside the size step.
# Arrange
repo="$TMP/d"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk -v s="$SIZE_STEP" '
  /for f in skills\/honesty\/SKILL\.md / { sub(/skills\/honesty\/SKILL\.md /, "") }
  $0 == "      - name: " s { armed = 1 }
  { print }
  armed && $0 == "          set -e" { print "          # skills/honesty/SKILL.md"; armed = 0 }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: covers path on a comment only"
# Assert
check_run "d covers path on comment only" "$repo" 1 R1

# Case e: a base proof entry downgraded to pending in head.
# Arrange
repo="$TMP/e"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
awk -v s="$SIZE_STEP" 'BEGIN { FS = OFS = "\t" }
  $1 == "proof" && $2 == s { $0 = "pending" OFS $2 OFS "coverage debt" }
  { print }
' "$list" | set_content "$list"
commit_all "$repo" "head: proof downgraded to pending"
# Assert
check_run "e proof downgraded" "$repo" 2 - - "malformed head checks.list"

# Case f1: a head step with a proof entry and no step entry.
# Arrange
repo="$TMP/f1"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
awk "$ADD_STEP_AWK" "$wf" | set_content "$wf"
printf 'proof\tProbe new step\t-\t%s\toversize\texceeding the 20000-character limit\n' \
  "$SIZE_FILE" >> "$list"
commit_all "$repo" "head: add a step with a proof entry and no step entry"
# Assert
check_run "f1 new step with proof, no step entry" "$repo" 1 R3

# Case f2: a new head step with a step entry and no proof entry.
# Arrange
repo="$TMP/f2"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
awk "$ADD_STEP_AWK" "$wf" | set_content "$wf"
printf 'step\tProbe new step\n' >> "$list"
commit_all "$repo" "head: add a step with a step entry only"
# Assert
check_run "f2 new step with step entry only" "$repo" 1 R3

# Case h: a list entry naming a step absent from head.
# Arrange
repo="$TMP/h"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
printf 'step\tGhost step that is gone\n' >> "$list"
commit_all "$repo" "head: list entry for an absent step"
# Assert
check_run "h list entry for absent step" "$repo" 1 R5

# Case numeric-entry: head steps named 1 and 1.0, with a step entry for 1 only. has_entry must compare
# step names as strings: read as numbers, "1" would match "1.0" and hide the R3 finding for 1.0.
# The guard must print the step-entry finding for 1.0 as a whole line and exit 1.
# Arrange
repo="$TMP/numeric-entry"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(step_block 1 true; step_block 1.0 true)"
printf 'step\t1\n' >> "$list"
commit_all "$repo" "head: steps 1 and 1.0 with a step entry for 1 only"
run_par "$repo" 1 "$TMP/numeric-entry.out" "$TMP/numeric-entry.err"
# Assert
out="$TMP/numeric-entry.out"
reason=""
if [ "$RC" -ne 1 ]; then
  reason="exit $RC, expected 1"
elif ! grep -qxF 'FINDING R3: head step "1.0" has no step entry in checks.list' "$out"; then
  reason='output lacks the line FINDING R3: head step "1.0" has no step entry in checks.list'
fi
par_result "numeric-entry head step 1.0 with a step entry only for 1 gets R3" "$reason"

# Case numeric-covers: base steps 1 and 1.0, the base covers entry of 1.0 for skills/honesty/SKILL.md.
# The head keeps both steps and their blocks, but its checks.list holds that covers entry for 1 only.
# has_covers must compare step names as strings, so the guard must print the R1 finding for the
# covers entry of 1.0 as a whole line and exit 1.
# Arrange
repo="$TMP/numeric-covers"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
# Base commit: steps 1 and 1.0 (the 1.0 block reads the covered path), with covers for 1.0.
add_steps_first "$repo" "$(step_block 1 true; step_block 1.0 'test -f skills/honesty/SKILL.md')"
printf 'step\t1\nstep\t1.0\ncovers\t1.0\tskills/honesty/SKILL.md\n' >> "$list"
commit_all "$repo" "base: steps 1 and 1.0 with covers for 1.0"
use_head "$repo"
# Act
awk 'BEGIN { FS = OFS = "\t" } $1 == "covers" && $2 == "1.0" { $2 = "1" } { print }' "$list" | set_content "$list"
commit_all "$repo" "head: covers entry moved from 1.0 to 1"
run_par "$repo" 1 "$TMP/numeric-covers.out" "$TMP/numeric-covers.err"
# Assert
out="$TMP/numeric-covers.out"
reason=""
if [ "$RC" -ne 1 ]; then
  reason="exit $RC, expected 1"
elif ! grep -qxF 'FINDING R1: base covers path "skills/honesty/SKILL.md" of step "1.0" is absent from the head checks.list' "$out"; then
  reason='output lacks the line FINDING R1: base covers path "skills/honesty/SKILL.md" of step "1.0" is absent from the head checks.list'
fi
par_result "numeric-covers base covers entry of 1.0 with a head entry only for 1 gets R1" "$reason"

# Case j: a malformed list line (empty step name).
# Arrange
repo="$TMP/j"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
awk 'BEGIN { FS = OFS = "\t" }
  $1 == "step" && $2 == "Hook script smoke test" { $2 = "" }
  { print }
' "$list" | set_content "$list"
commit_all "$repo" "head: malformed list line"
# Assert
check_run "j malformed list line" "$repo" 2 -

# Case k: absent base checks.list is treated as empty; head holds a complete list.
# Arrange
repo="$TMP/k"
make_base "$repo" 0
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
make_list "$wf" > "$list"
add_rows "$wf" >> "$list"
commit_all "$repo" "head: add a complete list"
# Assert
check_run "k absent base list" "$repo" 0 -

# Case l: absent base workflow.
# Arrange
repo="$TMP/l"
mkdir -p "$repo"
git -C "$repo" init -q && git -C "$repo" symbolic-ref HEAD refs/heads/base
printf 'readme\n' > "$repo/README.md"
commit_all "$repo" "base: no workflow"
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
mkdir -p "$repo/.github/workflows" "$repo/tools/validate_workflow"
cp "$REAL_WF" "$wf"
copy_size_files "$repo"
make_list "$wf" > "$list"
add_rows "$wf" >> "$list"
commit_all "$repo" "head: add workflow and list"
# Assert
check_run "l absent base workflow" "$repo" 2 -

# Case m: a dash line that is neither "name:" nor "uses:" in the steps.
# Arrange
repo="$TMP/m"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '!added && /^      - / { print "      - run: echo stray"; added = 1 } { print }' \
  "$wf" | set_content "$wf"
commit_all "$repo" "head: stray step line"
# Assert
check_run "m stray dash line" "$repo" 2 -

# Case n: a base covers entry dropped from the head list while the head workflow keeps the path.
# Arrange
repo="$TMP/n"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
awk -v s="$SIZE_STEP" -v p="$SIZE_FILE" 'BEGIN { FS = OFS = "\t" }
  $1 == "covers" && $2 == s && $3 == p { next }
  { print }
' "$list" | set_content "$list"
commit_all "$repo" "head: covers line dropped from the list"
# Assert
check_run "n covers list entry dropped" "$repo" 1 R1

# Case o: a step-level if key added to a check step.
# Arrange
repo="$TMP/o"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  $0 == "      - name: Validate hooks.json" { print; print "        if: always()"; next }
  { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: step-level if on a check step"
# Assert
check_run "R4 step-level if" "$repo" 1 R4

# Case p: a job-level continue-on-error key added under validate.
# Arrange
repo="$TMP/p"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  $0 == "    runs-on: ubuntu-latest" { print; print "    continue-on-error: true"; next }
  { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: job-level continue-on-error"
# Assert
check_run "R4 job-level continue-on-error" "$repo" 1 R4

# Case q: a paths filter added inside the on: block.
# Arrange
repo="$TMP/q"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  !done && $0 == "  pull_request:" { print; print "    paths: [skills]"; done = 1; next }
  { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: paths filter in the on block"
# Assert
check_run "R4 path filter in on block" "$repo" 1 R4

# Case r: the push trigger and its branches key removed from the on: block.
# Arrange
repo="$TMP/r"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  $0 == "  push:" { skip = 1; next }
  skip && /^    / { next }
  { skip = 0; print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: remove the push trigger"
# Assert
check_run "R1 push trigger removed" "$repo" 1 R1

# Case s: a proof whose control run fails on the unmodified copy. The flaky-test
# step is pointed at a file absent from the tree, so its run block exits non-zero.
# Arrange
repo="$TMP/s"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "Check the flaky-test rules are pinned" \
  "FLAKY_TESTS_PATH=skills/testing/references/NO_SUCH.md" \
  skills/testing/references/FLAKY_TESTS.md empty "flaky-test rule pins"
commit_all "$repo" "head: proof whose control run fails"
# Assert
check_run "proof control fails" "$repo" 1 R2

# Case t: a proof whose target, emptied, prints output without the expected substring.
# The flaky-test step prints FAILED lines on an empty target, never the substring below.
# Arrange
repo="$TMP/t"
make_base "$repo" 1
mkdir -p "$repo/skills/testing/references" &&
  cp "$REPO/skills/testing/references/FLAKY_TESTS.md" "$repo/skills/testing/references/" &&
  cp "$REPO/skills/testing/SKILL.md" "$repo/skills/testing/" || exit 2
commit_all "$repo" "base: flaky-test step files"
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "Check the flaky-test rules are pinned" - \
  skills/testing/references/FLAKY_TESTS.md empty "UNPRINTED-SUBSTRING"
commit_all "$repo" "head: proof expected substring never printed"
# Assert
check_run "proof expected substring lost" "$repo" 1 R2 - \
  "did not fail with the expected output"

# Case u: the size step's oversize proof with the correct substring, restated explicitly.
# The step fails on the 20001-byte copy, so both the control and the must-fail run hold.
# Arrange
repo="$TMP/u"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "$SIZE_STEP" - "$SIZE_FILE" oversize "exceeding the 20000-character limit"
commit_all "$repo" "head: size proof restated"
# Assert
check_run "proof oversize mode passes" "$repo" 0 - - "PROOF ok: $SIZE_STEP"

# Case v: a proof whose expected substring is empty.
# Arrange
repo="$TMP/v"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "$SIZE_STEP" - "$SIZE_FILE" oversize ""
commit_all "$repo" "head: proof with an empty expected substring"
# Assert
check_run "empty expected substring" "$repo" 2 - - "empty expected output substring"

# Case w: a proof whose mode is not empty or oversize.
# Arrange
repo="$TMP/w"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "$SIZE_STEP" - "$SIZE_FILE" delete "exceeding the 20000-character limit"
commit_all "$repo" "head: proof with an unknown mode"
# Assert
check_run "proof with unknown mode" "$repo" 2 -

# Case x: the control-failing proof of case s, run with VALIDATE_WORKFLOW_INNER unset.
# The proof must run, so the control failure is reported.
# Arrange
repo="$TMP/x"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "Check the flaky-test rules are pinned" \
  "FLAKY_TESTS_PATH=skills/testing/references/NO_SUCH.md" \
  skills/testing/references/FLAKY_TESTS.md empty "flaky-test rule pins"
commit_all "$repo" "head: control-failing proof, inner guard unset"
# Assert
check_run "guard runs proofs when INNER unset" "$repo" 1 R2

# Case y: the same list as case x, run with VALIDATE_WORKFLOW_INNER=1 exported.
# The proofs are skipped, so the suite passes.
# Arrange
repo="$TMP/y"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "Check the flaky-test rules are pinned" \
  "FLAKY_TESTS_PATH=skills/testing/references/NO_SUCH.md" \
  skills/testing/references/FLAKY_TESTS.md empty "flaky-test rule pins"
commit_all "$repo" "head: control-failing proof, inner guard set"
# Assert
check_run "guard skips proofs when INNER=1" "$repo" 0 - inner "PROOF skipped: VALIDATE_WORKFLOW_INNER=1"

# Case zz: the size step's oversize proof for session-bootstrap, restated explicitly.
# Both the control and the must-fail run hold: the step fails on the 20001-byte copy of session-bootstrap.
# Arrange
repo="$TMP/zz"
make_base "$repo" 1
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "$SIZE_STEP" - skills/session-bootstrap/SKILL.md oversize "exceeding the 20000-character limit"
commit_all "$repo" "head: session-bootstrap size proof restated"
# Assert
check_run "session-bootstrap size proof passes" "$repo" 0 - - "PROOF ok: $SIZE_STEP"

# Case z: a proof row in append mode with a seventh field of two lines and a dollar sign.
# A probe step reads SIZE_FILE (PROBE_APPEND_BLOCK). The control run passes; the must-fail
# run passes only when append wrote "echo two", so a no-op append fails this case.
# The seventh field is passed through printf %s so its backslash-n stays literal.
# Arrange
repo="$TMP/z"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
VW_BLOCK=$PROBE_APPEND_BLOCK awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe appended line\nproof\tProbe appended line\t-\t%s\tappend\ttwo\t%s\n' \
  "$SIZE_FILE" "echo \$HOME\\necho two" >> "$list"
commit_all "$repo" "head: append proof with a seventh field"
# Assert
check_run "z append mode writes the two lines" "$repo" 0 - - "PROOF ok: Probe appended line"

# Case aa: a proof row in insert-before mode with a seventh field of two lines and a dollar sign.
# The mode puts the text before the last line of its target, so the target has many lines
# (SIZE_FILE). The probe step (PROBE_APPEND_BLOCK) passes on the control run and fails on the
# must-fail run only when insert-before wrote "echo two"; a no-op insert-before fails this case.
# The seventh field is passed through printf %s so its backslash-n stays literal.
# Arrange
repo="$TMP/aa"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
VW_BLOCK=$PROBE_APPEND_BLOCK awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe appended line\nproof\tProbe appended line\t-\t%s\tinsert-before\ttwo\t%s\n' \
  "$SIZE_FILE" "echo \$HOME\\necho two" >> "$list"
commit_all "$repo" "head: insert-before proof with a seventh field"
# Assert
check_run "aa insert-before mode writes the two lines" "$repo" 0 - - "PROOF ok: Probe appended line"

# Case ab: a symlink in the tracked tree is copied as a link. The probe step's control run
# needs skills/honesty/LINK.md to be a link, so it fails unless prepare_tree copies the
# symlink as a link instead of following it.
# Arrange
repo="$TMP/ab"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
ln -s SKILL.md "$repo/skills/honesty/LINK.md" || exit 2
VW_BLOCK=$PROBE_LINK_BLOCK awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe symlink in the tree\nproof\tProbe symlink in the tree\t-\t%s\tempty\tLINK target is empty\n' \
  "$SIZE_FILE" >> "$list"
commit_all "$repo" "head: symlink probe step and proof"
# Assert
check_run "symlink in the tree is copied as a link" "$repo" 0 - - "PROOF ok: Probe symlink in the tree"

# Case ac: an insert-before-close proof puts a bad value inside the frontmatter range. The probe
# step reads the frontmatter of agents/implementer.md: the control run passes, and the must-fail
# run prints INVALID FRONTMATTER VALUE only when the text lands before the closing --- line.
# Arrange
repo="$TMP/ac"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
mkdir -p "$repo/agents" && cp "$REPO/agents/implementer.md" "$repo/agents/implementer.md" || exit 2
# Act
VW_BLOCK=$PROBE_FM_BLOCK awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe frontmatter values\ncovers\tProbe frontmatter values\tagents/implementer.md\nproof\tProbe frontmatter values\t-\tagents/implementer.md\tinsert-before-close\tINVALID FRONTMATTER VALUE\tprobe: a: b\n' >> "$list"
commit_all "$repo" "head: frontmatter probe step and proof"
# Assert
check_run "insert-before-close puts a bad value inside the frontmatter range" "$repo" 0 - - "PROOF ok: Probe frontmatter values"

# Case ad: a replace proof turns a symlink into a regular file. The probe step's control run
# finds .claude/hooks/session-start.sh a link, so it passes. The must-fail run replaces the link
# with a regular file holding "regular file text", so the probe prints "is not a symlink" and exits 1.
# Arrange
repo="$TMP/ad"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
# Act
mkdir -p "$repo/.claude/hooks" || exit 2
printf 'real hook\n' > "$repo/.claude/hooks/REAL.sh"
ln -s REAL.sh "$repo/.claude/hooks/session-start.sh" || exit 2
VW_BLOCK=$PROBE_REPLACE_BLOCK awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe replaced symlink\ncovers\tProbe replaced symlink\t.claude/hooks/session-start.sh\nproof\tProbe replaced symlink\t-\t.claude/hooks/session-start.sh\treplace\tis not a symlink\tregular file text\n' >> "$list"
commit_all "$repo" "head: replace probe step and proof"
# Assert
check_run "replace turns a symlink into a regular file" "$repo" 0 - - "PROOF ok: Probe replaced symlink"

# Case pinned-file: a file pinned by a proof of the hand-back step is removed from the head tree. The
# step's control run fails on the unmodified copy, so the guard reports the proof control failure.
# Arrange
repo="$TMP/pinned-file"
make_base "$repo" 1
mkdir -p "$repo/skills/running-a-sprint/references" "$repo/agents" &&
  cp "$REPO/skills/running-a-sprint/references/HANDBACK_ROUTING.md" "$repo/skills/running-a-sprint/references/" &&
  cp "$REPO/agents/story-coordinator.md" "$repo/agents/" || exit 2
commit_all "$repo" "base: hand-back step files"
use_head "$repo"
list="$repo/tools/validate_workflow/checks.list"
# Act
set_proof "$list" "Check hand-back size contract strings" - \
  skills/running-a-sprint/references/HANDBACK_ROUTING.md empty "is missing required contract string"
rm -f "$repo/skills/running-a-sprint/references/HANDBACK_ROUTING.md"
commit_all "$repo" "head: pinned file removed"
# Assert
check_run "pinned-file removing a pinned file from the head tree fails proof control" "$repo" 1 R2 - \
  'proof control for "Check hand-back size contract strings" failed'

# Case issue-citation: no issue-number citation in tools/validate_workflow. The grep reads the head tree
# (REPO) with the bracket form of the digit class, so this case does not match its own text.
# grep exit 1 means no line matched and the case passes; exit 0 (a citation) or 2 (grep error) fails.
# Arrange
# Act
CASES=$((CASES + 1))
grep -rn '#[[:digit:]]' "$REPO/tools/validate_workflow" > "$TMP/issue-citation.out" 2>&1
rc=$?
# Assert
if [ "$rc" -eq 1 ]; then
  echo "PASS: issue-citation no issue-number citation in tools/validate_workflow"
else
  FAILS=$((FAILS + 1))
  echo "FAIL: issue-citation no issue-number citation in tools/validate_workflow: grep exit $rc"
  sed -n '1,3p' "$TMP/issue-citation.out" | sed 's/^/  | /'
fi

# Case key-a: a paths-ignore key added inside the on: block. The guard counts it as on-paths.
# Arrange
repo="$TMP/key-a"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  !done && $0 == "  pull_request:" { print; print "    paths-ignore: [docs]"; done = 1; next }
  { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: paths-ignore in the on block"
# Assert
check_run "key-a adding paths-ignore fails" "$repo" 1 R4 - 'head has 1 "on-paths" key(s) against 0 in base'

# Case key-b: continue-on-error added to one step. The guard counts it as step-continue-on-error.
# Arrange
repo="$TMP/key-b"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  $0 == "      - name: Validate hooks.json" { print; print "        continue-on-error: true"; next }
  { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: continue-on-error on a check step"
# Assert
check_run "key-b adding continue-on-error to a step fails" "$repo" 1 R4 - \
  'head has 1 "step-continue-on-error" key(s) against 0 in base'

# Case key-c: a job-level if key added under validate. The guard counts it as job-if.
# Arrange
repo="$TMP/key-c"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  $0 == "    runs-on: ubuntu-latest" && !added { added = 1; print; print "    if: always()"; next }
  { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: job-level if"
# Assert
check_run "key-c adding a job-level if fails" "$repo" 1 R4 - 'head has 1 "job-if" key(s) against 0 in base'

# Case trigger-d: the workflow_dispatch trigger key removed from the on: block. The guard reports
# it as a base trigger the head drops (R1, check_triggers).
# Arrange
repo="$TMP/trigger-d"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '$0 == "  workflow_dispatch:" { next } { print }' "$wf" | set_content "$wf"
commit_all "$repo" "head: remove the workflow_dispatch trigger"
# Assert
check_run "trigger-d removing workflow_dispatch emits FINDING R1" "$repo" 1 R1 - \
  'base trigger "workflow_dispatch" is absent from the head on: block'

# Case delete-a: a delete-line proof removes the one line that holds TEXT. The probe step fails
# once the line is absent, so the control run (line present) passes and the must-fail run fails.
# Arrange
repo="$TMP/delete-a"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
printf 'keep one\ndrop me\nkeep two\n' > "$repo/skills/honesty/LINES.txt" || exit 2
# Act
VW_BLOCK='      - name: Probe deleted line
        run: |
          grep -qF "keep one" skills/honesty/LINES.txt && grep -qF "keep two" skills/honesty/LINES.txt || { echo "kept lines missing"; exit 1; }
          grep -qF "drop me" skills/honesty/LINES.txt || { echo "line is absent"; exit 1; }' awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe deleted line\nproof\tProbe deleted line\t-\tskills/honesty/LINES.txt\tdelete-line\tline is absent\tdrop me\n' >> "$list"
commit_all "$repo" "head: delete-line probe step and proof"
# Assert
check_run "delete-a delete-line removes exactly one line" "$repo" 0 - - "PROOF ok: Probe deleted line"

# Case delete-b: a delete-line proof whose TEXT matches no line stops the guard with exit 2.
# Arrange
repo="$TMP/delete-b"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
printf 'keep one\nkeep two\n' > "$repo/skills/honesty/LINES.txt" || exit 2
# Act
VW_BLOCK='      - name: Probe deleted line
        run: |
          grep -qF "drop me" skills/honesty/LINES.txt || { echo "line is absent"; exit 1; }' awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe deleted line\nproof\tProbe deleted line\t-\tskills/honesty/LINES.txt\tdelete-line\tline is absent\tdrop me\n' >> "$list"
commit_all "$repo" "head: delete-line proof with no matching line"
# Assert
check_run "delete-b delete-line with zero matching lines exits 2" "$repo" 2 - - \
  "validate-workflow: delete-line in skills/honesty/LINES.txt needs exactly one matching line, found 0"

# Case delete-c: a delete-line proof whose TEXT matches two lines stops the guard with exit 2.
# Arrange
repo="$TMP/delete-c"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
printf 'drop me\nkeep\ndrop me\n' > "$repo/skills/honesty/LINES.txt" || exit 2
# Act
VW_BLOCK='      - name: Probe deleted line
        run: |
          grep -qF "drop me" skills/honesty/LINES.txt || { echo "line is absent"; exit 1; }' awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe deleted line\nproof\tProbe deleted line\t-\tskills/honesty/LINES.txt\tdelete-line\tline is absent\tdrop me\n' >> "$list"
commit_all "$repo" "head: delete-line proof with two matching lines"
# Assert
check_run "delete-c delete-line with two matching lines exits 2" "$repo" 2 - - \
  "validate-workflow: delete-line in skills/honesty/LINES.txt needs exactly one matching line, found 2"

# Case delete-d: a delete-line proof row with six fields is refused at parse, because the mode
# takes a seventh field for TEXT.
# Arrange
repo="$TMP/delete-d"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
list="$repo/tools/validate_workflow/checks.list"
printf 'drop me\nkeep\n' > "$repo/skills/honesty/LINES.txt" || exit 2
# Act
VW_BLOCK='      - name: Probe deleted line
        run: |
          grep -qF "drop me" skills/honesty/LINES.txt || { echo "line is absent"; exit 1; }' awk '
  !added && /^      - name: / { print ENVIRON["VW_BLOCK"]; print ""; added = 1 }
  { print }
' "$wf" | set_content "$wf"
printf 'step\tProbe deleted line\nproof\tProbe deleted line\t-\tskills/honesty/LINES.txt\tdelete-line\tdrop me\n' >> "$list"
commit_all "$repo" "head: delete-line proof with six fields"
# Assert
check_run "delete-d delete-line with six fields exits 2 at parse" "$repo" 2 - - "expected 7 fields"

# Cases jobs-*: VALIDATE_WORKFLOW_JOBS resolves to a positive integer before any proof runs.
# Arrange
repo="$TMP/jobs"
make_base "$repo" 1
use_head "$repo"
# Act
commit_all "$repo" "head: no change"
# Assert
check_jobs jobs-zero "$repo" 0 - 2
check_jobs jobs-negative "$repo" -2 - 2
check_jobs jobs-word "$repo" abc - 2
check_jobs jobs-plus "$repo" +4 - 2
check_jobs jobs-decimal "$repo" 1.5 - 2
check_jobs jobs-space "$repo" " 4" - 2
check_jobs jobs-inner-invalid "$repo" 0 inner 2
check_jobs jobs-empty "$repo" "" inner 0
check_jobs jobs-leading-zero "$repo" 04 inner 0
check_jobs jobs-large "$repo" 8 inner 0

# Case par-peak-4: four probe steps at JOBS 4. Proof runs must overlap, so the peak is at least 2.
# Arrange
repo="$TMP/par-peak-4"
log="$TMP/par-peak-4.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(probe_steps "$log" "Probe A" "Probe B" "Probe C" "Probe D")"
{ list_probe "Probe A"; list_probe "Probe B"; list_probe "Probe C"; list_probe "Probe D"; } >> "$list"
commit_all "$repo" "head: four probe steps"
run_par "$repo" 4 "$TMP/par-peak-4.out" "$TMP/par-peak-4.err"
# Assert
peak=$(peak_overlap "$log")
reason=""
if [ "$RC" -ne 0 ]; then
  reason="run.sh exited $RC, expected 0"
elif [ "$peak" -lt 2 ]; then
  reason="peak overlap is $peak, expected at least 2"
fi
par_result "par-peak-4 proof runs overlap at JOBS 4" "$reason"

# Case par-peak-2: the same four probe steps at JOBS 2. The peak must be exactly 2.
# Arrange
repo="$TMP/par-peak-2"
log="$TMP/par-peak-2.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(probe_steps "$log" "Probe A" "Probe B" "Probe C" "Probe D")"
{ list_probe "Probe A"; list_probe "Probe B"; list_probe "Probe C"; list_probe "Probe D"; } >> "$list"
commit_all "$repo" "head: four probe steps"
run_par "$repo" 2 "$TMP/par-peak-2.out" "$TMP/par-peak-2.err"
# Assert
peak=$(peak_overlap "$log")
reason=""
if [ "$RC" -ne 0 ]; then
  reason="run.sh exited $RC, expected 0"
elif [ "$peak" -ne 2 ]; then
  reason="peak overlap is $peak, expected 2"
fi
par_result "par-peak-2 peak is 2 at JOBS 2" "$reason"

# Case par-peak-1: the same four probe steps at JOBS 1. The peak must be exactly 1.
# Arrange
repo="$TMP/par-peak-1"
log="$TMP/par-peak-1.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(probe_steps "$log" "Probe A" "Probe B" "Probe C" "Probe D")"
{ list_probe "Probe A"; list_probe "Probe B"; list_probe "Probe C"; list_probe "Probe D"; } >> "$list"
commit_all "$repo" "head: four probe steps"
run_par "$repo" 1 "$TMP/par-peak-1.out" "$TMP/par-peak-1.err"
# Assert
peak=$(peak_overlap "$log")
reason=""
if [ "$RC" -ne 0 ]; then
  reason="run.sh exited $RC, expected 0"
elif [ "$peak" -ne 1 ]; then
  reason="peak overlap is $peak, expected 1"
fi
par_result "par-peak-1 peak is 1 at JOBS 1" "$reason"

# Case par-order-same: probe A passes, B's control fails, C passes, D lacks its expected text.
# At JOBS 1 and JOBS 4 the two stdout files are identical and the four lines keep list order.
# Arrange
repo="$TMP/par-order-same"
log="$TMP/par-order-same.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
blocks=$(step_block "Probe A" "$(probe_body "$log")"
  step_block "Probe B" "exit 1"
  step_block "Probe C" "$(probe_body "$log")"
  step_block "Probe D" "$(probe_body "$log")")
add_steps_first "$repo" "$blocks"
{ list_probe "Probe A"; list_probe "Probe B"; list_probe "Probe C"; list_probe "Probe D" "no such text"; } >> "$list"
commit_all "$repo" "head: four probes with two findings"
run_par "$repo" 1 "$TMP/par-order-same.1.out" "$TMP/par-order-same.1.err"
rc1=$RC
run_par "$repo" 4 "$TMP/par-order-same.4.out" "$TMP/par-order-same.4.err"
rc4=$RC
# Assert
out1="$TMP/par-order-same.1.out"
out4="$TMP/par-order-same.4.out"
reason=""
if [ "$rc1" -ne 1 ] || [ "$rc4" -ne 1 ]; then
  reason="exit $rc1 and $rc4, expected 1 and 1"
elif ! cmp -s "$out1" "$out4"; then
  reason="stdout differs between JOBS 1 and JOBS 4"
elif ! in_order "$out4" 'PROOF ok: Probe A' 'FINDING R2: proof control for "Probe B" failed' \
  'PROOF ok: Probe C' 'FINDING R2: proof for "Probe D" did not fail with the expected output'; then
  reason="findings and proof lines are out of list order"
elif [ "$(tail -n 1 "$out4")" != "validate-workflow: 2 findings" ]; then
  reason="last stdout line is not the findings count"
fi
par_result "par-order-same output is ordered and identical at JOBS 1 and 4" "$reason"

# Case par-die: probe A passes, probe B's delete-line row matches two lines and stops the guard
# with exit 2 at JOBS 4, and probe C never reports a proof.
# Arrange
repo="$TMP/par-die"
log="$TMP/par-die.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
printf 'drop me\nkeep\ndrop me\n' > "$repo/skills/honesty/LINES.txt" || exit 2
# Act
blocks=$(step_block "Probe A" "$(probe_body "$log")"
  step_block "Probe B" 'grep -qF "drop me" skills/honesty/LINES.txt || { echo "line is absent"; exit 1; }'
  step_block "Probe C" "$(probe_body "$log")")
add_steps_first "$repo" "$blocks"
{ list_probe "Probe A"
  printf 'step\tProbe B\nproof\tProbe B\t-\tskills/honesty/LINES.txt\tdelete-line\tline is absent\tdrop me\n'
  list_probe "Probe C"; } >> "$list"
commit_all "$repo" "head: delete-line probe between two probes"
run_par "$repo" 4 "$TMP/par-die.out" "$TMP/par-die.err"
rc=$RC
# Assert
out="$TMP/par-die.out"
err="$TMP/par-die.err"
reason=""
if [ "$rc" -ne 2 ]; then
  reason="exit $rc, expected 2"
elif ! grep -qF "PROOF ok: Probe A" "$out"; then
  reason="stdout lacks PROOF ok: Probe A"
elif grep -qF "PROOF ok: Probe C" "$out"; then
  reason="stdout holds a PROOF line for Probe C"
elif ! grep -qF "needs exactly one matching line" "$err"; then
  reason="stderr lacks needs exactly one matching line"
fi
par_result "par-die delete-line guard stops before probe C at JOBS 4" "$reason"

# Case par-skip-slot: probe A passes, a step with no run key carries a proof row, probe C passes.
# At JOBS 4 the lines keep list order: PROOF ok A, the no-run finding, PROOF ok C.
# Arrange
repo="$TMP/par-skip-slot"
log="$TMP/par-skip-slot.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
blocks=$(step_block "Probe A" "$(probe_body "$log")"
  printf '      - name: Probe no run\n        shell: bash\n'
  step_block "Probe C" "$(probe_body "$log")")
add_steps_first "$repo" "$blocks"
{ list_probe "Probe A"; list_probe "Probe no run"; list_probe "Probe C"; } >> "$list"
commit_all "$repo" "head: probe, no-run step, probe"
run_par "$repo" 4 "$TMP/par-skip-slot.out" "$TMP/par-skip-slot.err"
rc=$RC
# Assert
out="$TMP/par-skip-slot.out"
reason=""
if [ "$rc" -ne 1 ]; then
  reason="exit $rc, expected 1"
elif ! in_order "$out" 'PROOF ok: Probe A' \
  'FINDING R2: proof for "Probe no run" has no run block in the head workflow' 'PROOF ok: Probe C'; then
  reason="lines out of order or missing"
fi
par_result "par-skip-slot a step without a run block keeps its slot at JOBS 4" "$reason"

# Case par-no-leftover: four probes append their shell pid to a file and sleep 2 seconds; probe P2
# then exits 1, so its control run fails. At JOBS 4 no recorded proof process may outlive run.sh.
# Arrange
repo="$TMP/par-no-leftover"
pids="$TMP/par-no-leftover.pids"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
blocks=$(step_block "Probe P1" "$(probe_pid_body "$pids" "$PROBE_CHECK")"
  step_block "Probe P2" "$(probe_pid_body "$pids" "exit 1")"
  step_block "Probe P3" "$(probe_pid_body "$pids" "$PROBE_CHECK")"
  step_block "Probe P4" "$(probe_pid_body "$pids" "$PROBE_CHECK")")
add_steps_first "$repo" "$blocks"
{ list_probe "Probe P1"; list_probe "Probe P2"; list_probe "Probe P3"; list_probe "Probe P4"; } >> "$list"
commit_all "$repo" "head: four pid probes, one failing control"
run_par "$repo" 4 "$TMP/par-no-leftover.out" "$TMP/par-no-leftover.err"
# Assert
reason=""
if [ ! -s "$pids" ]; then
  reason="no pid recorded in $pids"
else
  while IFS= read -r pid; do
    if is_alive "$pid"; then
      reason="proof process $pid outlives run.sh"
      break
    fi
  done < "$pids"
fi
par_result "par-no-leftover no proof process outlives run.sh at JOBS 4" "$reason"

# Case par-term: one probe appends its shell pid to a file and sleeps 30 seconds. run.sh gets TERM
# once the file holds the pid; the recorded proof process must be gone within 5 seconds of that.
# Arrange
repo="$TMP/par-term"
pidfile="$TMP/par-term.pid"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(step_block "Probe P" "echo \$\$ > $pidfile; sleep 30")"
list_probe "Probe P" >> "$list"
commit_all "$repo" "head: probe that sleeps 30 seconds"
env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$repo" VALIDATE_WORKFLOW_BASE=base \
  VALIDATE_WORKFLOW_JOBS=2 sh "$RUN" > "$TMP/par-term.out" 2>&1 &
runpid=$!
i=0
while [ "$i" -lt 10 ] && [ ! -s "$pidfile" ]; do
  sleep 1
  i=$((i + 1))
done
pid=$(head -n 1 "$pidfile" 2> /dev/null)
kill -TERM "$runpid" 2> /dev/null
wait "$runpid" 2> /dev/null
alive=0
if [ -n "$pid" ]; then
  i=0
  while [ "$i" -lt 5 ] && is_alive "$pid"; do
    sleep 1
    i=$((i + 1))
  done
  is_alive "$pid" && alive=1
  pkill -9 -P "$pid" 2> /dev/null
  kill -9 "$pid" 2> /dev/null
fi
# Assert
reason=""
if [ -z "$pid" ]; then
  reason="no pid recorded in $pidfile"
elif [ "$alive" -eq 1 ]; then
  reason="proof process $pid still alive 5 seconds after TERM to run.sh"
fi
par_result "par-term TERM to run.sh ends the proof process at JOBS 2" "$reason"

# Case par-term-window: two probes at JOBS 1. Probe W1 records its pid and sleeps 30 seconds; probe W2
# waits for a free slot behind it. TERM to run.sh while W1 is still running must end W1 and must not start W2.
# Arrange
repo="$TMP/par-term-window"
pidfile1="$TMP/par-term-window.1.pid"
pidfile2="$TMP/par-term-window.2.pid"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(step_block "Probe W1" "echo \$\$ > $pidfile1; sleep 30")
$(step_block "Probe W2" "echo \$\$ > $pidfile2; sleep 30")"
list_probe "Probe W1" >> "$list"
list_probe "Probe W2" >> "$list"
commit_all "$repo" "head: two probes that sleep 30 seconds"
env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$repo" VALIDATE_WORKFLOW_BASE=base \
  VALIDATE_WORKFLOW_JOBS=1 sh "$RUN" > "$TMP/par-term-window.out" 2>&1 &
runpid=$!
i=0
while [ "$i" -lt 10 ] && [ ! -s "$pidfile1" ]; do
  sleep 1
  i=$((i + 1))
done
pid1=$(head -n 1 "$pidfile1" 2> /dev/null)
kill -TERM "$runpid" 2> /dev/null
wait "$runpid" 2> /dev/null
alive1=0
if [ -n "$pid1" ]; then
  i=0
  while [ "$i" -lt 5 ] && is_alive "$pid1"; do
    sleep 1
    i=$((i + 1))
  done
  is_alive "$pid1" && alive1=1
fi
pid2=$(head -n 1 "$pidfile2" 2> /dev/null)
alive2=0
if [ -n "$pid2" ] && is_alive "$pid2"; then
  alive2=1
fi
for p in "$pid1" "$pid2"; do
  if [ -n "$p" ]; then
    pkill -9 -P "$p" 2> /dev/null
    kill -9 "$p" 2> /dev/null
  fi
done
# Assert
reason=""
if [ -z "$pid1" ]; then
  reason="no pid recorded in $pidfile1"
elif [ "$alive1" -eq 1 ]; then
  reason="proof process $pid1 still alive 5 seconds after TERM to run.sh"
elif [ "$alive2" -eq 1 ]; then
  reason="queued proof process $pid2 is alive after TERM to run.sh"
fi
par_result "par-term-window TERM while the first proof runs ends every proof process at JOBS 1" "$reason"

# Case par-term-prompt: one probe records its pid and sleeps 30 seconds, at JOBS 1. run.sh runs under a
# wrapper subshell that waits for it, so run.sh is reaped as soon as it exits and is_alive sees it gone.
# TERM to run.sh must end run.sh within 10 seconds, not after the probe's sleep, and the probe must be
# gone once run.sh has exited.
# Arrange
repo="$TMP/par-term-prompt"
pidfile="$TMP/par-term-prompt.pid"
runpidfile="$TMP/par-term-prompt.runpid"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(step_block "Probe T" "echo \$\$ > $pidfile; sleep 30")"
list_probe "Probe T" >> "$list"
commit_all "$repo" "head: probe that sleeps 30 seconds at JOBS 1"
( sh -c 'echo $$ > "$1"; exec env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$2" VALIDATE_WORKFLOW_BASE=base VALIDATE_WORKFLOW_JOBS=1 sh "$3"' _ "$runpidfile" "$repo" "$RUN" > "$TMP/par-term-prompt.out" 2>&1 ) &
wrapper=$!
i=0
while [ "$i" -lt 10 ] && [ ! -s "$pidfile" ]; do
  sleep 1
  i=$((i + 1))
done
pid=$(head -n 1 "$pidfile" 2> /dev/null)
runpid=$(head -n 1 "$runpidfile" 2> /dev/null)
kill -TERM "$runpid" 2> /dev/null
runalive=0
if [ -n "$runpid" ]; then
  i=0
  while [ "$i" -lt 10 ] && is_alive "$runpid"; do
    sleep 1
    i=$((i + 1))
  done
  is_alive "$runpid" && runalive=1
fi
probealive=0
if [ "$runalive" -eq 0 ] && [ -n "$runpid" ] && [ -n "$pid" ]; then
  i=0
  while [ "$i" -lt 5 ] && is_alive "$pid"; do
    sleep 1
    i=$((i + 1))
  done
  is_alive "$pid" && probealive=1
fi
if [ -n "$pid" ]; then
  pkill -9 -P "$pid" 2> /dev/null
  kill -9 "$pid" 2> /dev/null
fi
if [ "$runalive" -eq 1 ]; then
  kill -9 "$runpid" 2> /dev/null
fi
wait "$wrapper" 2> /dev/null
# Assert
reason=""
if [ -z "$runpid" ]; then
  reason="no run.sh pid recorded in $runpidfile"
elif [ -z "$pid" ]; then
  reason="no pid recorded in $pidfile"
elif [ "$runalive" -eq 1 ]; then
  reason="run.sh still alive 10 seconds after TERM"
elif [ "$probealive" -eq 1 ]; then
  reason="proof process $pid still alive after run.sh exited"
fi
par_result "par-term-prompt TERM to run.sh ends run.sh within 10 seconds at JOBS 1" "$reason"

# Case gitdir-private: the proof tree gets its own private git dir whose objects directory names
# the real objects directory in alternates.
# Arrange
repo="$TMP/gitdir-private"
make_base "$repo" 1
use_head "$repo"
# Act
gitdir_insert "$repo" "$(gitdir_probe_block "$repo/.git/objects")"
gitdir_rows "$repo" "Probe private git dir"
commit_all "$repo" "head: private git dir probe with append proof"
# Assert
check_run "gitdir-private: probe runs in a private git dir with alternates" "$repo" 0 - - \
  "PROOF ok: Probe private git dir"

# Case gitdir-no-write-through: an object written in a proof tree lands in its private copy, so the
# real repository keeps the same object count and git status. A regression guard.
# Arrange
repo="$TMP/gitdir-nwt"
make_base "$repo" 1
use_head "$repo"
block=$(printf '%s\n' '      - name: Probe no write-through' '        run: |' \
  '          echo "probe-$$" | git hash-object -w --stdin > /dev/null' "          $PROBE_CHECK")
# Act
gitdir_insert "$repo" "$block"
gitdir_rows "$repo" "Probe no write-through"
commit_all "$repo" "head: write-through probe with append proof"
objects_before=$(git -C "$repo" count-objects -v | grep -E '^(count|in-pack):')
status_before=$(git -C "$repo" status --porcelain)
gitdir_run "$repo" "$TMP/gitdir-nwt.out"
objects_after=$(git -C "$repo" count-objects -v | grep -E '^(count|in-pack):')
status_after=$(git -C "$repo" status --porcelain)
# Assert
reason=""
if [ "$GRC" -ne 0 ]; then
  reason="exit $GRC, expected 0"
elif [ "$objects_before" != "$objects_after" ]; then
  reason="object count of the real repository changed"
elif [ "$status_before" != "$status_after" ]; then
  reason="git status of the real repository changed"
fi
par_result "gitdir-no-write-through: object writes in a proof tree stay out of the real store" "$reason"

# Case gitdir-worktree: a proof tree of a linked worktree gets a private git DIRECTORY, not a copy
# of the pointer file, with alternates naming the shared objects directory.
# Arrange
repo="$TMP/gitdir-wt-src"
wt="$TMP/gitdir-wt"
make_base "$repo" 1
use_head "$repo"
common=$(git -C "$repo" rev-parse --git-common-dir)
case "$common" in
  /*) ;;
  *) common="$repo/$common" ;;
esac
# Act
gitdir_insert "$repo" "$(gitdir_probe_block "$common/objects")"
gitdir_rows "$repo" "Probe private git dir"
commit_all "$repo" "head: private git dir probe for a worktree"
git -C "$repo" worktree add -q "$wt" -b wt > /dev/null 2>&1
wt_rc=$?
objects_before=$(git -C "$repo" count-objects -v | grep -E '^(count|in-pack):')
status_before=$(git -C "$wt" status --porcelain 2> /dev/null)
gitdir_run "$wt" "$TMP/gitdir-wt.out"
objects_after=$(git -C "$repo" count-objects -v | grep -E '^(count|in-pack):')
status_after=$(git -C "$wt" status --porcelain 2> /dev/null)
git -C "$repo" worktree remove --force "$wt" > /dev/null 2>&1
# Assert
reason=""
if [ "$wt_rc" -ne 0 ]; then
  reason="git worktree add failed"
elif [ "$GRC" -ne 0 ]; then
  reason="exit $GRC, expected 0"
elif ! grep -qF "PROOF ok: Probe private git dir" "$TMP/gitdir-wt.out"; then
  reason="output lacks PROOF ok: Probe private git dir"
elif [ "$objects_before" != "$objects_after" ]; then
  reason="object count of the common repository changed"
elif [ "$status_before" != "$status_after" ]; then
  reason="git status of the worktree changed"
fi
par_result "gitdir-worktree: probe in a worktree runs in a private git dir with alternates" "$reason"

# Case par-tree-lifetime: six probes at JOBS 1 each append the number of validate.yml files under
# TMPDIR, found by content (a path with /.github/workflows/), to a log before their PROBE_CHECK. The
# count is measured at 3 at the highest: the prepared tree, then the control tree of its key (removed
# before the fail run), then the fail tree of the proof, so no count may exceed 3; the log holds at
# least 12 lines (six probes, two runs each).
# The count must reach 2 at least once (the prepared tree plus one proof tree); a highest count under 2 means
# the case never saw a proof tree and tested nothing.
# The guard runs under a private TMPDIR, so the count sees only that directory.
# Arrange
repo="$TMP/par-tree-lifetime"
log="$TMP/par-tree-lifetime.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
mkdir -p "$TMP/lifetime-tmp" || exit 2
# Act
count_cmd="find \"\$TMPDIR\" -type f -name validate.yml -path '*/.github/workflows/*' 2> /dev/null | wc -l | tr -d ' '"
tl_body=$(printf '%s >> %s; %s' "$count_cmd" "$log" "$PROBE_CHECK")
blocks=$(for tl_n in 1 2 3 4 5 6; do step_block "Probe T$tl_n" "$tl_body"; done)
add_steps_first "$repo" "$blocks"
for tl_n in 1 2 3 4 5 6; do list_probe "Probe T$tl_n"; done >> "$list"
commit_all "$repo" "head: six tree-count probes"
tl_had_tmpdir=${TMPDIR+set}; tl_old_tmpdir=${TMPDIR-}
TMPDIR=$TMP/lifetime-tmp; export TMPDIR
run_par "$repo" 1 "$TMP/par-tree-lifetime.out" "$TMP/par-tree-lifetime.err"
if [ "$tl_had_tmpdir" = set ]; then TMPDIR=$tl_old_tmpdir; export TMPDIR; else unset TMPDIR; fi
# Assert
reason=""
lines=0
largest=0
if [ -f "$log" ]; then
  lines=$(wc -l < "$log" | tr -d ' ')
  largest=$(awk '{ if ($1 + 0 > m) m = $1 + 0 } END { print m + 0 }' "$log")
fi
if [ "$lines" -lt 12 ]; then
  reason="log has $lines lines, expected at least 12"
elif [ "$largest" -lt 2 ]; then
  reason="the highest count was $largest, so the case never saw a proof tree"
elif [ "$largest" -gt 3 ]; then
  reason="a proof saw $largest proof trees alive, expected at most 3"
fi
par_result "par-tree-lifetime a proof holds at most three validate.yml trees at JOBS 1" "$reason"

# Case par-missing-result: a cat first on the PATH exits 1 with no output for any argument under
# TMPDIR/*/PROOF_RES*, the proof result files of the guard's temporary directory. It simulates an unreadable
# proof result by failing every cat of such a file, so the control reads still pass and flush_proof's
# guard is the one reached. The guard must exit 2 with the line "validate-workflow: proof 1 left no result" on stderr and
# print no FINDING line on stdout.
# Arrange
repo="$TMP/par-missing-result"
shim="$TMP/shim-cat"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
real_cat=$(command -v cat)
mkdir -p "$shim" "$TMP/missing-tmp" || exit 2
printf "#!/bin/sh\nfor arg in \"\$@\"; do\n  case \$arg in\n    \"\$TMPDIR\"/*/%s*) exit 1 ;;\n  esac\ndone\nexec %s \"\$@\"\n" "$PROOF_RES" "$real_cat" > "$shim/cat" && chmod 755 "$shim/cat" || exit 2
# Act
add_steps_first "$repo" "$(step_block "Probe M1" "$PROBE_CHECK")"
list_probe "Probe M1" >> "$list"
commit_all "$repo" "head: one probe for the missing-result guard"
old_path=$PATH
PATH="$shim:$PATH"; export PATH
mm_had_tmpdir=${TMPDIR+set}; mm_old_tmpdir=${TMPDIR-}
TMPDIR=$TMP/missing-tmp; export TMPDIR
run_par "$repo" 1 "$TMP/par-missing-result.out" "$TMP/par-missing-result.err"
if [ "$mm_had_tmpdir" = set ]; then TMPDIR=$mm_old_tmpdir; export TMPDIR; else unset TMPDIR; fi
PATH=$old_path; export PATH
# Assert
rc=$RC
out="$TMP/par-missing-result.out"
err="$TMP/par-missing-result.err"
reason=""
if [ "$rc" -ne 2 ]; then
  reason="exit $rc, expected 2"
elif ! grep -qxF "validate-workflow: proof 1 left no result" "$err"; then
  reason="stderr lacks the line validate-workflow: proof 1 left no result"
elif grep -qF "FINDING" "$out"; then
  reason="stdout holds a FINDING line"
fi
par_result "par-missing-result an unreadable result file stops the guard with exit 2 at JOBS 1" "$reason"

# Case par-empty-result: a cat first on the PATH prints nothing and exits 0 for any proof result file
# under TMPDIR/*/PROOF_RES*, the guard's temporary directory, so every proof result reads as empty. The
# guard must exit 2 with the line "validate-workflow: proof 1 left no result" on stderr and print no
# FINDING line on stdout.
# Arrange
repo="$TMP/par-empty-result"
shim="$TMP/shim-empty"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
real_cat=$(command -v cat)
mkdir -p "$shim" "$TMP/empty-tmp" || exit 2
printf "#!/bin/sh\nfor arg in \"\$@\"; do\n  case \$arg in\n    \"\$TMPDIR\"/*/%s*) exit 0 ;;\n  esac\ndone\nexec %s \"\$@\"\n" "$PROOF_RES" "$real_cat" > "$shim/cat" && chmod 755 "$shim/cat" || exit 2
# Act
add_steps_first "$repo" "$(step_block "Probe E1" "$PROBE_CHECK")"
list_probe "Probe E1" >> "$list"
commit_all "$repo" "head: one probe for the empty-result guard"
old_path=$PATH
PATH="$shim:$PATH"; export PATH
me_had_tmpdir=${TMPDIR+set}; me_old_tmpdir=${TMPDIR-}
TMPDIR=$TMP/empty-tmp; export TMPDIR
run_par "$repo" 1 "$TMP/par-empty-result.out" "$TMP/par-empty-result.err"
if [ "$me_had_tmpdir" = set ]; then TMPDIR=$me_old_tmpdir; export TMPDIR; else unset TMPDIR; fi
PATH=$old_path; export PATH
# Assert
rc=$RC
out="$TMP/par-empty-result.out"
err="$TMP/par-empty-result.err"
reason=""
if [ "$rc" -ne 2 ]; then
  reason="exit $rc, expected 2"
elif ! grep -qxF "validate-workflow: proof 1 left no result" "$err"; then
  reason="stderr lacks the line validate-workflow: proof 1 left no result"
elif grep -qF "FINDING" "$out"; then
  reason="stdout holds a FINDING line"
fi
par_result "par-empty-result an empty result file stops the guard with exit 2 at JOBS 1" "$reason"

# Case par-numeric-names: two probe steps named 1 and 1.0, each with one proof row. Step 1 is a normal
# probe; step 1.0 always exits 1. The names are different keys, so 1.0 gets its own control run and
# reports its own control failure; the guard must not run step 1's body for 1.0. The guard must exit 1
# with "PROOF ok: 1" as a whole line, the control FINDING line for "1.0" as a whole line, and no
# "PROOF ok: 1.0".
# Arrange
repo="$TMP/par-numeric-names"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
nn_blocks=$(step_block 1 "$PROBE_CHECK"; step_block 1.0 "exit 1")
add_steps_first "$repo" "$nn_blocks"
list_probe 1 >> "$list"
list_probe 1.0 >> "$list"
commit_all "$repo" "head: two probes with numeric step names 1 and 1.0"
run_par "$repo" 1 "$TMP/par-numeric-names.out" "$TMP/par-numeric-names.err"
rc=$RC
# Assert
out="$TMP/par-numeric-names.out"
reason=""
if [ "$rc" -ne 1 ]; then
  reason="exit $rc, expected 1"
elif ! grep -qxF 'PROOF ok: 1' "$out"; then
  reason="output lacks the line PROOF ok: 1"
elif ! grep -qxF 'FINDING R2: proof control for "1.0" failed' "$out"; then
  reason="output lacks the line FINDING R2: proof control for \"1.0\" failed"
elif grep -qF 'PROOF ok: 1.0' "$out"; then
  reason="output holds PROOF ok: 1.0"
fi
par_result "par-numeric-names steps 1 and 1.0 keep separate controls and results at JOBS 1" "$reason"

# Case par-control-thrice: one probe step whose unchanged run exits 1 always, with three proof rows
# for that step at JOBS 4. Each row reports its own control failure, so the guard prints the control
# FINDING line three times, then "validate-workflow: 3 findings", and exits 1.
# Arrange
repo="$TMP/par-control-thrice"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(step_block "Probe F1" "exit 1")"
printf 'step\tProbe F1\n' >> "$list"
printf 'proof\tProbe F1\t-\t%s\tappend\ttwo\techo two\n' "$SIZE_FILE" "$SIZE_FILE" "$SIZE_FILE" >> "$list"
commit_all "$repo" "head: one failing probe with three proof rows"
run_par "$repo" 4 "$TMP/par-control-thrice.out" "$TMP/par-control-thrice.err"
rc=$RC
# Assert
out="$TMP/par-control-thrice.out"
reason=""
if [ "$rc" -ne 1 ]; then
  reason="exit $rc, expected 1"
elif [ "$(grep -cxF 'FINDING R2: proof control for "Probe F1" failed' "$out")" -ne 3 ]; then
  reason="control FINDING line count is not 3"
elif ! grep -qxF 'validate-workflow: 3 findings' "$out"; then
  reason="output lacks validate-workflow: 3 findings"
fi
par_result "par-control-thrice a failing control reports once per proof row at JOBS 4" "$reason"

# Case par-kill-worker: one probe step kills the background wrapper of the control job that runs it,
# the process that writes res.cID.rc, and so leaves no result for that control job. The probe first
# runs in the control job, so that is the wrapper it kills; the probe's parent is the control job's
# worker and the worker's parent is that wrapper; the wrapper is the only process of this run that the
# probe kills. The guard must find the worker gone through kill -0 in reap_one, exit 2 with "left no
# result" on stderr, and finish; timeout 120 ends the run if it does not, and the case fails.
# Arrange
repo="$TMP/par-kill-worker"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# shellcheck disable=SC2016 # the probe body is single-quoted on purpose: its dollar signs expand when it runs
kw_body='wp=$(ps -o ppid= -p "$(ps -o ppid= -p $$ | tr -d " ")" | tr -d " "); if [ -n "$wp" ]; then kill -KILL "$wp"; fi; exit 1'
# Act
add_steps_first "$repo" "$(step_block "Probe K1" "$kw_body")"
list_probe "Probe K1" >> "$list"
commit_all "$repo" "head: one probe that kills its own proof wrapper"
kw_wrap=
if command -v timeout > /dev/null 2>&1; then kw_wrap="timeout 120"; fi
# shellcheck disable=SC2086
env -u VALIDATE_WORKFLOW_INNER VALIDATE_WORKFLOW_ROOT="$repo" VALIDATE_WORKFLOW_BASE=base \
  VALIDATE_WORKFLOW_JOBS=1 $kw_wrap sh "$RUN" > "$TMP/par-kill-worker.out" 2> "$TMP/par-kill-worker.err"
RC=$?
# Assert
rc=$RC
err="$TMP/par-kill-worker.err"
reason=""
if [ "$rc" -eq 124 ]; then
  reason="run.sh did not finish within 120 seconds"
elif [ "$rc" -ne 2 ]; then
  reason="exit $rc, expected 2"
elif ! grep -qF "left no result" "$err"; then
  reason="stderr lacks left no result"
fi
par_result "par-kill-worker a control job's wrapper killed before its result stops the guard with exit 2" "$reason"

# Case par-control-copy: a cp first on the PATH exits 1 for any argument under a control job's tree,
# the directory copy_tree makes for each control job, named CONTROL_TREE from run.sh (the shim below
# matches */CONTROL_TREE*). The control job dies with exit 2
# before it writes a status, so flush_control must read its rc of 2, print the control's stderr and stop
# the guard with exit 2 and the line 'proof 1: the control run of "$SIZE_STEP" exited with status 2' on
# stderr. Stdout must hold no OK line and no PROOF ok line.
# Arrange
repo="$TMP/par-control-copy"
shim="$TMP/shim-cp"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
real_cp=$(command -v cp)
mkdir -p "$shim" || exit 2
printf "#!/bin/sh\nfor arg in \"\$@\"; do\n  case \$arg in\n    */%s*) exit 1 ;;\n  esac\ndone\nexec %s \"\$@\"\n" "$CONTROL_TREE" "$real_cp" > "$shim/cp" && chmod 755 "$shim/cp" || exit 2
# Act
add_steps_first "$repo" "$(step_block "Probe CP1" "$PROBE_CHECK")"
list_probe "Probe CP1" >> "$list"
commit_all "$repo" "head: one probe for the control copy guard"
old_path=$PATH
PATH="$shim:$PATH"; export PATH
run_par "$repo" 1 "$TMP/par-control-copy.out" "$TMP/par-control-copy.err"
PATH=$old_path; export PATH
# Assert
rc=$RC
out="$TMP/par-control-copy.out"
err="$TMP/par-control-copy.err"
reason=""
if [ "$rc" -ne 2 ]; then
  reason="exit $rc, expected 2"
elif ! grep -qxF "validate-workflow: proof 1: the control run of \"$SIZE_STEP\" exited with status 2" "$err"; then
  reason="stderr lacks the line validate-workflow: proof 1: the control run of \"$SIZE_STEP\" exited with status 2"
elif grep -qxF 'OK validate-workflow' "$out"; then
  reason="stdout holds an OK validate-workflow line"
elif grep -qF "PROOF ok" "$out"; then
  reason="stdout holds a PROOF ok line"
fi
par_result "par-control-copy a control job whose proof tree copy fails stops the guard with exit 2 at JOBS 1" "$reason"

# Case is-alive-zombie: kill -0 succeeds on a zombie, so is_alive must report a zombie as dead and a
# live process as alive. The outer shell execs sleep, which never waits, so the inner child stays a
# zombie while the parent lives.
# Arrange
zfile="$TMP/is-alive-zombie.pid"
# Act
sh -c 'sh -c "exit 0" & echo $! > "$1"; exec sleep 30' _ "$zfile" &
zparent=$!
i=0
while [ "$i" -lt 5 ] && [ ! -s "$zfile" ]; do
  sleep 1
  i=$((i + 1))
done
sleep 1
zpid=$(head -n 1 "$zfile" 2> /dev/null)
# Assert
reason=""
if ! kill -0 "$zpid" 2> /dev/null; then
  reason="no zombie was made: kill -0 $zpid fails"
elif is_alive "$zpid"; then
  reason="is_alive reports zombie $zpid as alive"
elif ! is_alive "$zparent"; then
  reason="is_alive reports live process $zparent as dead"
fi
kill "$zparent" 2> /dev/null
wait "$zparent" 2> /dev/null
par_result "is-alive-zombie is_alive treats a zombie as dead and a live process as alive" "$reason"

# Case cdpath-relative-root: an exported CDPATH must not change the guard when ROOT is relative.
# The run starts in the parent directory, so with CDPATH=.:/tmp the cd into ROOT=repo prints the
# directory; the guard must still exit 0 with no FINDING line, as it does without CDPATH.
# Arrange
repo="$TMP/cdpath-relative-root/repo"
log="$TMP/cdpath-relative-root.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
add_steps_first "$repo" "$(probe_steps "$log" "Probe Q")"
list_probe "Probe Q" >> "$list"
commit_all "$repo" "head: one probe step"
( cd "$TMP/cdpath-relative-root" && env -u VALIDATE_WORKFLOW_INNER CDPATH=".:/tmp" \
  VALIDATE_WORKFLOW_ROOT=repo VALIDATE_WORKFLOW_BASE=base VALIDATE_WORKFLOW_JOBS=1 \
  sh "$RUN" > "$TMP/cdpath-relative-root.out" 2> "$TMP/cdpath-relative-root.err" )
RC=$?
# Assert
reason=""
if [ "$RC" -ne 0 ]; then
  reason="exit $RC, expected 0"
elif grep -qF "FINDING" "$TMP/cdpath-relative-root.out"; then
  reason="stdout holds a FINDING line"
fi
par_result "cdpath-relative-root: a relative root with CDPATH set exits 0 with no FINDING" "$reason"

# Case python-matrix-structure: python-tests job runs the fifteen Python unittest suites on a
# 3.12, 3.13, 3.14 matrix with an unnamed SHA-pinned setup-python step, while tests holds none.
# Arrange
py_block="$TMP/python-tests.block"
tests_block="$TMP/tests.block"
awk '
  /^  python-tests:/ { in_job = 1; print; next }
  in_job && /^  [A-Za-z]/ { exit }
  in_job { print }
' "$REAL_WF" > "$py_block"
awk '
  /^  tests:/ { in_job = 1; print; next }
  in_job && /^  [A-Za-z]/ { exit }
  in_job { print }
' "$REAL_WF" > "$tests_block"
# Assert
reason=""
if [ ! -s "$py_block" ]; then
  reason="python-tests job block missing from validate.yml"
elif ! grep -q '^    runs-on: ubuntu-latest$' "$py_block"; then
  reason="python-tests missing runs-on: ubuntu-latest"
elif ! awk '
  /^    permissions:/ { p = 1; next }
  p && /^    [A-Za-z]/ { p = 0 }
  p && /^      contents: read$/ { ok = 1 }
  END { exit !ok }
' "$py_block"; then
  reason="python-tests missing permissions contents: read"
elif ! grep -q '^    timeout-minutes: 15$' "$py_block"; then
  reason="python-tests missing timeout-minutes: 15"
elif ! awk '
  /^[[:space:]]*#/ { next }
  /^    strategy:[[:space:]]*(#.*)?$/ { strat = 1; mat = 0; next }
  strat && (/^    [A-Za-z]/ || /^  [A-Za-z]/) { strat = 0; mat = 0 }
  strat && /^      [A-Za-z]/ { mat = 0 }
  strat && /^      fail-fast: false[[:space:]]*(#.*)?$/ { ff = 1 }
  strat && /^      matrix:[[:space:]]*(#.*)?$/ { mat = 1; next }
  mat && /^        python-version: \["3\.12", "3\.13", "3\.14"\][[:space:]]*(#.*)?$/ { pv = 1 }
  END { exit !(ff && pv) }
' "$py_block"; then
  reason="python-tests missing strategy fail-fast: false or matrix python-version 3.12, 3.13, 3.14"
elif ! awk '
  /^[[:space:]]*#/ { next }
  /actions\/setup-python/ { sp_refs++ }
  /^    steps:[[:space:]]*(#.*)?$/ { in_steps = 1; next }
  in_steps && (/^    [A-Za-z]/ || /^  [A-Za-z]/) {
    in_steps = 0
    in_sp = 0
    sp_in_with = 0
    in_named = 0
  }
  in_steps && /^      - name:/ {
    seen_named = 1
    in_sp = 0
    sp_in_with = 0
    in_named = 1
    if (tolower($0) ~ /setup-python/) bad_named = 1
    next
  }
  in_steps && /^      - / {
    in_sp = 0
    sp_in_with = 0
    in_named = 0
  }
  in_named && tolower($0) ~ /setup-python/ { bad_named = 1 }
  in_steps && /^      - uses: actions\/setup-python@/ {
    if (seen_named) sp_after_named = 1
    rest = $0
    sub(/^      - uses: actions\/setup-python@/, "", rest)
    if (rest ~ /^[0-9a-fA-F]+([[:space:]]+(#.*)?)?$/) {
      sha = rest
      sub(/[[:space:]].*$/, "", sha)
      if (length(sha) == 40) {
        sp_pinned = 1
        in_sp = 1
      }
    }
    next
  }
  in_sp && /^        name[[:space:]]*:/ { sp_bad_name = 1 }
  in_sp && /^        with:[[:space:]]*(#.*)?$/ { sp_in_with = 1; next }
  in_sp && /^        [A-Za-z]/ { sp_in_with = 0 }
  in_sp && sp_in_with && /^          python-version: \$\{\{ matrix\.python-version \}\}[[:space:]]*(#.*)?$/ {
    sp_with_pyver = 1
  }
  END {
    exit !(sp_refs == 1 && sp_pinned && sp_with_pyver && !sp_bad_name && !sp_after_named && !bad_named)
  }
' "$py_block"; then
  reason="python-tests setup-python step must be unique, unnamed, SHA-pinned, with matrix.python-version, and before named steps"
elif grep -qE 'git (commit|push)' "$py_block"; then
  reason="python-tests contains git commit or git push"
fi
if [ -z "$reason" ]; then
  for py_step in \
    "Run session-events converter unit tests" \
    "Run context-measure unit tests" \
    "Run phrase-evidence unit tests" \
    "Run tier usage script unit tests" \
    "Run eval grouping unit tests" \
    "Run behavior-index unit tests" \
    "Run review-check unit tests" \
    "Run Antigravity hook dispatcher unit tests" \
    "Run eval runner unit tests" \
    "Run friction telemetry unit tests" \
    "Run status dashboard unit tests" \
    "Run plan report unit tests" \
    "Run pre-PR check tests" \
    "Run two-edit runner tests" \
    "Run execution rule check tests"; do
    if ! grep -qxF "      - name: $py_step" "$py_block"; then
      reason="python-tests missing step: $py_step"
      break
    fi
    if grep -qxF "      - name: $py_step" "$tests_block"; then
      reason="tests still contains Python step: $py_step"
      break
    fi
  done
fi
par_result "python-matrix-structure: python-tests matrix job owns all 15 Python unittest steps" "$reason"

# Case unnamed-setup-python: an unnamed uses setup-python step under a job passes workflow_parse
# and exits 0 with no FINDING line.
# Arrange
repo="$TMP/unnamed-setup-python"
make_base "$repo" 1
use_head "$repo"
wf="$repo/.github/workflows/validate.yml"
# Act
awk '
  !added && /^      - name: / {
    print "      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"
    print "        with:"
    print "          python-version: \"3.13\""
    print ""
    added = 1
  }
  { print }
' "$wf" | set_content "$wf"
commit_all "$repo" "head: add unnamed setup-python step"
run_par "$repo" 1 "$TMP/unnamed-setup-python.out" "$TMP/unnamed-setup-python.err"
# Assert
reason=""
if [ "$RC" -ne 0 ]; then
  reason="exit $RC, expected 0"
elif grep -qF "FINDING" "$TMP/unnamed-setup-python.out"; then
  reason="stdout holds a FINDING line"
fi
par_result "unnamed-setup-python: unnamed uses setup-python step exits 0 with no FINDING" "$reason"

# Case detector-large-early-banner: with the compact-text stub tree (compact text holds the banner and then
# 200000 bytes), the detector block from REAL_WF exits 0 on 10 of 10 runs. The main copy exits 1 on
# 10 of 10 runs with the compact banner message on 10 of 10 (negative control).
# Arrange
early_tree="$TMP/detector-large-early-banner/tree"
real_block="$TMP/detector-large-early-banner/real.block"
make_hook_tree "$early_tree"
step_run "SessionStart source-branch detector" "$real_block"
# Act
banner_msg="compact source did not produce continuation banner"
run_ten "$early_tree" "$real_block" compact "$banner_msg"
real_zero=$RT_ZERO
real_one=$RT_ONE
run_ten "$early_tree" "$MAIN_DETECTOR_BLOCK" compact "$banner_msg"
main_one=$RT_ONE
main_text=$RT_TEXT
# Assert
reason=""
ctl_note="negative control passes (exit 1 on $main_one of 10 runs, banner message on $main_text of 10)"
if [ ! -s "$real_block" ]; then
  reason="REAL_WF has no run block for the SessionStart source-branch detector step"
elif [ "$real_zero" -ne 10 ]; then
  reason="block from REAL_WF exited 0 on $real_zero of 10 runs (exit 1 on $real_one), expected 10"
fi
if [ "$main_one" -ne 10 ] || [ "$main_text" -ne 10 ]; then
  ctl_note="negative control FAILED (exit 1 on $main_one of 10 runs, banner message on $main_text of 10)"
  reason="${reason:+$reason; }$ctl_note"
elif [ -n "$reason" ]; then
  reason="$reason; $ctl_note"
fi
par_result "detector-large-early-banner: the detector passes a compact banner followed by 200000 bytes on 10 of 10 runs" "$reason"

# Case detector-large-leaked-banner: with the startup-text stub tree (startup text holds the banner, then
# 200000 bytes, then First Tool Call), the detector block from REAL_WF exits 1 on 10 of 10 runs
# with the leak message. The main copy exits 0 on 10 of 10 runs (it misses the leak; negative control).
# Arrange
leaked_tree="$TMP/detector-large-leaked-banner/tree"
real_block="$TMP/detector-large-leaked-banner/real.block"
make_hook_tree "$leaked_tree"
step_run "SessionStart source-branch detector" "$real_block"
# Act
leak_msg="startup source leaked continuation banner"
run_ten "$leaked_tree" "$real_block" startup "$leak_msg"
real_one=$RT_ONE
real_text=$RT_TEXT
run_ten "$leaked_tree" "$MAIN_DETECTOR_BLOCK" startup "$leak_msg"
main_zero=$RT_ZERO
# Assert
reason=""
ctl_note="negative control passes (exit 0 on $main_zero of 10 runs)"
if [ ! -s "$real_block" ]; then
  reason="REAL_WF has no run block for the SessionStart source-branch detector step"
elif [ "$real_one" -ne 10 ] || [ "$real_text" -ne 10 ]; then
  reason="block from REAL_WF exited 1 on $real_one of 10 runs with the leak message on $real_text, expected 10 and 10"
fi
if [ "$main_zero" -ne 10 ]; then
  ctl_note="negative control FAILED (exit 0 on $main_zero of 10 runs)"
  reason="${reason:+$reason; }$ctl_note"
elif [ -n "$reason" ]; then
  reason="$reason; $ctl_note"
fi
par_result "detector-large-leaked-banner: the detector reports a startup banner leak on 10 of 10 runs" "$reason"

# Case validate-yml-no-quiet-pipe: count_quiet_pipes counts the quiet-grep pipes it should and skips
# the ones it should not. The main detector copy holds 5, and REAL_WF must hold 0.
# Arrange
reason=""
qc_bad=0
# Act and Assert: the samples, one per line
check_quiet_count "short flag -q" 'x | grep -q a' 1
check_quiet_count "cluster -qF" 'x | grep -qF a' 1
check_quiet_count "cluster -Eq" 'x | grep -Eq a' 1
check_quiet_count "--quiet" 'x | grep --quiet a' 1
check_quiet_count "--silent" 'x | grep --silent a' 1
check_quiet_count "LC_ALL=C prefix" 'x | LC_ALL=C grep -q a' 1
check_quiet_count "continued line" 'x | \
  grep -q a' 1
# shellcheck disable=SC2016 # the sample is literal text; $x must not expand
check_quiet_count "here-string" 'grep -q a <<< "$x"' 0
check_quiet_count "file argument" 'grep -q a file' 0
check_quiet_count "logical or" 'x || grep -q a' 0
check_quiet_count "no quiet flag" 'x | grep a' 0
main_count=$(count_quiet_pipes "$MAIN_DETECTOR_BLOCK")
real_count=$(count_quiet_pipes "$REAL_WF")
if [ "$main_count" != 5 ]; then
  reason="${reason:+$reason; }negative control counts $main_count quiet pipes, expected 5"
fi
if [ "$real_count" != 0 ]; then
  reason="${reason:+$reason; }REAL_WF counts $real_count quiet pipes, expected 0"
fi
if [ -n "$reason" ]; then
  if [ "$qc_bad" -eq 0 ]; then sample_note="all 11 samples as expected"; else sample_note="samples FAILED"; fi
  if [ "$main_count" = 5 ]; then main_note="negative control counts 5 as expected"; else main_note="negative control FAILED"; fi
  reason="$reason; other legs: $sample_note; $main_note"
fi
par_result "validate-yml-no-quiet-pipe: REAL_WF pipes no output into a quiet grep" "$reason"

# Case prepare-tree-bulk-edges: prepare_tree preserves executables, spaced/quoted paths,
# and symlinks to files while skipping broken symlinks, symlinks to directories, and
# tracked files missing from the working tree.
# Arrange
repo="$TMP/prepare-tree-bulk-edges"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
mkdir -p "$repo/tools" "$repo/dir with spaces"
printf '#!/bin/sh\nexit 0\n' > "$repo/tools/exec-probe.sh"
chmod 755 "$repo/tools/exec-probe.sh"
printf 'ok\n' > "$repo/dir with spaces/file's name.txt"
ln -s exec-probe.sh "$repo/tools/link-to-file.txt"
ln -s does-not-exist "$repo/tools/broken-link"
ln -s "../dir with spaces" "$repo/tools/link-to-dir"
printf 'gone\n' > "$repo/tools/missing-file.txt"
probe_body='[ -x "tools/exec-probe.sh" ] || { echo "exec-probe not executable"; exit 1; }; [ -f "dir with spaces/file'\''s name.txt" ] || { echo "quoted spaced file missing"; exit 1; }; [ -L "tools/link-to-file.txt" ] || { echo "link-to-file not a symlink"; exit 1; }; [ ! -e "tools/broken-link" ] && [ ! -L "tools/broken-link" ] || { echo "broken-link present"; exit 1; }; [ ! -e "tools/link-to-dir" ] && [ ! -L "tools/link-to-dir" ] || { echo "link-to-dir present"; exit 1; }; [ ! -e "tools/missing-file.txt" ] || { echo "missing-file present"; exit 1; }; '"$PROBE_CHECK"
# Act
add_steps_first "$repo" "$(step_block "Probe prepare-tree edges" "$probe_body")"
list_probe "Probe prepare-tree edges" >> "$list"
commit_all "$repo" "head: prepare-tree edge cases"
rm "$repo/tools/missing-file.txt"
run_par "$repo" 1 "$TMP/prepare-tree-bulk-edges.out" "$TMP/prepare-tree-bulk-edges.err"
# Assert
reason=""
if [ "$RC" -ne 0 ]; then
  reason="exit $RC, expected 0"
elif grep -qF "FINDING" "$TMP/prepare-tree-bulk-edges.out"; then
  reason="stdout holds a FINDING line"
fi
par_result "prepare-tree-bulk-edges: prepare_tree handles edge files and symlinks" "$reason"

# Case par-stream-order: at JOBS 2, Proof 1 (Probe S1, 1s) and Proof 2 (Probe S2, 0s)
# stream to stdout in list order before Proof 3 (Probe S3, 5s) finishes.
# Arrange
repo="$TMP/par-stream-order"
list="$repo/tools/validate_workflow/checks.list"
marker="$TMP/par-stream-order.marker"
out="$TMP/par-stream-order.out"
err="$TMP/par-stream-order.err"
ts_log="$TMP/par-stream-order.ts"
make_base "$repo" 1
use_head "$repo"
s1_body="sleep 1; $PROBE_CHECK"
s2_body="$PROBE_CHECK"
s3_body="sleep 5; if grep -qx \"echo two\" $SIZE_FILE; then python3 -c 'import sys, time; open(sys.argv[1], \"w\").write(repr(time.time()))' \"$marker\"; echo \"appended line found: echo two\"; exit 1; fi"
# Act
blocks=$(step_block "Probe S1" "$s1_body"
  step_block "Probe S2" "$s2_body"
  step_block "Probe S3" "$s3_body")
add_steps_first "$repo" "$blocks"
{ list_probe "Probe S1"; list_probe "Probe S2"; list_probe "Probe S3"; } >> "$list"
commit_all "$repo" "head: three streaming order probes"
python3 - "$RUN" "$repo" "$out" "$err" "$ts_log" <<'PY'
import os, subprocess, sys, time
run_sh, repo, out_p, err_p, ts_p = sys.argv[1:6]
env = os.environ.copy()
env.pop("VALIDATE_WORKFLOW_INNER", None)
env["VALIDATE_WORKFLOW_ROOT"] = repo
env["VALIDATE_WORKFLOW_BASE"] = "base"
env["VALIDATE_WORKFLOW_JOBS"] = "2"
with open(out_p, "w") as out_f, open(err_p, "w") as err_f, open(ts_p, "w") as ts_f:
    proc = subprocess.Popen(["sh", run_sh], env=env, stdout=subprocess.PIPE, stderr=err_f, text=True)
    for line in iter(proc.stdout.readline, ""):
        ts_f.write(f"{time.time():.6f}\t{line}")
        out_f.write(line)
    proc.wait()
    sys.exit(proc.returncode)
PY
rc=$?
# Assert
reason=""
if [ "$rc" -ne 0 ]; then
  reason="exit $rc, expected 0"
elif grep -qF "FINDING" "$out"; then
  reason="stdout holds a FINDING line"
elif ! in_order "$out" "PROOF ok: Probe S1" "PROOF ok: Probe S2" "PROOF ok: Probe S3"; then
  reason="PROOF ok lines missing or out of order"
elif [ ! -s "$marker" ]; then
  reason="Probe S3 completion marker missing"
else
  stream_err=$(python3 - "$ts_log" "$marker" <<'PY'
import sys
ts_p, marker_p = sys.argv[1], sys.argv[2]
with open(marker_p) as fh:
    marker_t = float(fh.read().strip())
times = {}
with open(ts_p) as fh:
    for raw in fh:
        ts_s, line = raw.rstrip("\n").split("\t", 1)
        for name in ("Probe S1", "Probe S2", "Probe S3"):
            if line == f"PROOF ok: {name}":
                times[name] = float(ts_s)
for name in ("Probe S1", "Probe S2", "Probe S3"):
    if name not in times:
        print(f"missing timestamp for {name}")
        sys.exit(0)
gap1 = marker_t - times["Probe S1"]
gap2 = marker_t - times["Probe S2"]
if gap1 < 1.0 or gap2 < 1.0:
    print(f"streamed too late: gap1={gap1:.3f}s gap2={gap2:.3f}s (expected >= 1.0s before Probe S3 finish)")
elif times["Probe S3"] - times["Probe S1"] < 1.0 or times["Probe S3"] - times["Probe S2"] < 1.0:
    print(f"stdout gap too small: S3-S1={times['Probe S3']-times['Probe S1']:.3f}s S3-S2={times['Probe S3']-times['Probe S2']:.3f}s")
PY
  )
  if [ -n "$stream_err" ]; then
    reason="$stream_err"
  fi
fi
par_result "par-stream-order completed proofs stream in list order before later workers finish" "$reason"

# Case par-no-head-block: at JOBS 2, Probe W polls for a marker that Probe Y creates; Probe X does
# nothing else. Probe W is first in list order and waits; a finished proof must free its slot at
# once, so Probe Y starts while W still waits and creates the marker, and W passes. W's wait is
# capped at 30 seconds, so a window that holds W until it finishes fails with a FINDING.
# Arrange
repo="$TMP/par-no-head-block"
list="$repo/tools/validate_workflow/checks.list"
marker="$TMP/par-no-head-block.marker"
make_base "$repo" 1
use_head "$repo"
# Act
w_body="n=0; while [ ! -e \"$marker\" ]; do n=\$((n + 1)); if [ \$n -gt 30 ]; then echo \"marker not created within 30 seconds\"; exit 1; fi; sleep 1; done; $PROBE_CHECK"
y_body="echo made > \"$marker\"; $PROBE_CHECK"
blocks=$(step_block "Probe W" "$w_body"
  step_block "Probe X" "$PROBE_CHECK"
  step_block "Probe Y" "$y_body")
add_steps_first "$repo" "$blocks"
{ list_probe "Probe W"; list_probe "Probe X"; list_probe "Probe Y"; } >> "$list"
commit_all "$repo" "head: wait, pass, and marker probes"
run_par "$repo" 2 "$TMP/par-no-head-block.out" "$TMP/par-no-head-block.err"
rc=$RC
# Assert
out="$TMP/par-no-head-block.out"
reason=""
if [ "$rc" -ne 0 ]; then
  reason="exit $rc, expected 0"
elif grep -qF "FINDING" "$out"; then
  reason="stdout holds a FINDING line"
elif ! in_order "$out" "PROOF ok: Probe W" "PROOF ok: Probe X" "PROOF ok: Probe Y"; then
  reason="PROOF ok lines missing or out of order"
fi
par_result "par-no-head-block a finished proof frees its slot while an earlier proof waits at JOBS 2" "$reason"

# Case par-shared-control: one probe step with four proof rows, three with envs "-" and one with
# envs VW_PROBE=1. Rows of the same step and envs share one control run, so the control log holds
# two lines (one per envs value), not four. At JOBS 4 all four PROOF ok lines appear and no FINDING.
# Arrange
repo="$TMP/par-shared-control"
log="$TMP/par-shared-control.log"
list="$repo/tools/validate_workflow/checks.list"
make_base "$repo" 1
use_head "$repo"
# Act
shared_body="if grep -qx \"echo two\" $SIZE_FILE; then echo \"appended line found: echo two\"; exit 1; fi; echo control >> $log"
add_steps_first "$repo" "$(step_block "Probe S" "$shared_body")"
{
  printf 'step\tProbe S\n'
  printf 'proof\tProbe S\t-\t%s\tappend\ttwo\techo two\n' "$SIZE_FILE"
  printf 'proof\tProbe S\t-\t%s\tappend\ttwo\techo two\n' "$SIZE_FILE"
  printf 'proof\tProbe S\t-\t%s\tappend\ttwo\techo two\n' "$SIZE_FILE"
  printf 'proof\tProbe S\tVW_PROBE=1\t%s\tappend\ttwo\techo two\n' "$SIZE_FILE"
} >> "$list"
commit_all "$repo" "head: one probe step with four proof rows"
run_par "$repo" 4 "$TMP/par-shared-control.out" "$TMP/par-shared-control.err"
# Assert
out="$TMP/par-shared-control.out"
lines=0
if [ -f "$log" ]; then lines=$(wc -l < "$log" | tr -d ' '); fi
reason=""
if [ "$RC" -ne 0 ]; then
  reason="run.sh exited $RC, expected 0"
elif [ "$(grep -cF "PROOF ok: Probe S" "$out")" -ne 4 ]; then
  reason="expected four PROOF ok: Probe S lines"
elif grep -qF FINDING "$out"; then
  reason="stdout holds a FINDING line"
elif [ "$lines" -ne 2 ]; then
  reason="control log holds $lines lines, expected 2"
fi
par_result "par-shared-control proofs with the same step and envs share one control run at JOBS 4" "$reason"

# Case p1: a failing case in one of two parts makes the suite exit 1 with its FAIL line and total line.
pm="$TMP/mini-p1"
mkdir -p "$pm/tmp" || exit 2
{
  # shellcheck disable=SC2016 # the case text is literal; it runs in the mini suite
  printf '%s\n' '# Case m1: runs in a part' 'if [ -n "$VW_PART_RESULT" ]; then r=; else r="not in a part"; fi' 'par_result "m1 runs in a part" "$r"'
  printf '%s\n' '# Case m2: fails' 'par_result "m2 fails" "broken on purpose"'
  printf '%s\n' '# Case m3: passes' 'par_result "m3 passes" ""'
} > "$pm/blocks"
mini_suite "$pm" "$pm/blocks" 3
TMPDIR="$pm/tmp" VALIDATE_WORKFLOW_TEST_PARTS=2 sh "$pm/tools/validate_workflow/tests/run.sh" > "$pm/out" 2>&1
RC=$?
# Assert
reason=""
if [ "$RC" -ne 1 ]; then
  reason="mini suite exited $RC, expected 1"
elif ! grep -qxF "FAIL: m2 fails: broken on purpose" "$pm/out"; then
  reason="no FAIL line for m2 in the output"
elif ! grep -qxF "CASES RUN: 3; FAILED: 1" "$pm/out"; then
  reason="total line is not CASES RUN: 3; FAILED: 1"
fi
par_result "p1 a failing case in one of two parts exits 1 with its FAIL line and total line" "$reason"

# Case p2: a part that dies before its end makes the suite exit 1 and report that it left no result.
pd="$TMP/mini-p2"
mkdir -p "$pd/tmp" || exit 2
{
  printf '%s\n' '# Case d1: passes' 'par_result "d1 passes" ""'
  printf '%s\n' '# Case d2: kills its own shell' 'kill -KILL $$'
  printf '%s\n' '# Case d3: passes' 'par_result "d3 passes" ""'
} > "$pd/blocks"
mini_suite "$pd" "$pd/blocks" 3
TMPDIR="$pd/tmp" VALIDATE_WORKFLOW_TEST_PARTS=2 sh "$pd/tools/validate_workflow/tests/run.sh" > "$pd/out" 2>&1
RC=$?
# Assert
reason=""
if [ "$RC" -ne 1 ]; then
  reason="mini suite exited $RC, expected 1"
elif ! grep -qE '^FAIL: suite: part 1 left no result \(exit status [0-9]+\)$' "$pd/out"; then
  reason="no left-no-result FAIL line for part 1"
fi
par_result "p2 a part that dies before its end exits 1 and reports that it left no result" "$reason"

# Case p3: a case count one higher than the cases run makes the suite exit 1 with the count line.
pc="$TMP/mini-p3"
mkdir -p "$pc/tmp" || exit 2
{
  # shellcheck disable=SC2016 # the case text is literal; it runs in the mini suite
  printf '%s\n' '# Case m1: runs in a part' 'if [ -n "$VW_PART_RESULT" ]; then r=; else r="not in a part"; fi' 'par_result "m1 runs in a part" "$r"'
  printf '%s\n' '# Case m2: passes' 'par_result "m2 passes" ""'
  printf '%s\n' '# Case m3: passes' 'par_result "m3 passes" ""'
} > "$pc/blocks"
mini_suite "$pc" "$pc/blocks" 4
TMPDIR="$pc/tmp" VALIDATE_WORKFLOW_TEST_PARTS=2 sh "$pc/tools/validate_workflow/tests/run.sh" > "$pc/out" 2>&1
RC=$?
# Assert
reason=""
if [ "$RC" -ne 1 ]; then
  reason="mini suite exited $RC, expected 1"
elif ! grep -qxF "FAIL: suite: ran 3 cases, expected 4" "$pc/out"; then
  reason="no count FAIL line for 3 cases, expected 4"
elif ! grep -qxF "CASES RUN: 3; FAILED: 1" "$pc/out"; then
  reason="total line is not CASES RUN: 3; FAILED: 1"
fi
par_result "p3 a case count one higher than the cases run exits 1 with the count line" "$reason"

# Case p4: TERM to the suite while a case sleeps leaves no process alive and an empty TMPDIR.
# Only processes whose command line holds this run's own folder count, so another run of the suite
# is never seen. The suite gets 30 seconds after TERM: above the 10 seconds stop_parts may take,
# below the 90-second sleep. A suite or sleep still alive then is a FAIL, and this run's processes
# are killed so none is left behind.
pt="$TMP/mini-p4"
mkdir -p "$pt/tmp" || exit 2
{
  printf '%s\n' '# Case t1: sleeps until TERM' "sleep 90 & echo \$! > $pt/sleep.pid" 'wait' 'par_result "t1 wakes" ""'
} > "$pt/blocks"
mini_suite "$pt" "$pt/blocks" 1
TMPDIR="$pt/tmp" VALIDATE_WORKFLOW_TEST_PARTS=2 sh "$pt/tools/validate_workflow/tests/run.sh" > "$pt/out" 2>&1 &
pt_pid=$!
pt_i=0
while [ ! -s "$pt/sleep.pid" ] && [ "$pt_i" -lt 20 ]; do
  sleep 1
  pt_i=$((pt_i + 1))
done
pt_sleep=$(cat "$pt/sleep.pid" 2> /dev/null)
kill -TERM "$pt_pid" 2> /dev/null
pt_j=0
while [ "$pt_j" -lt 30 ] && { is_alive "$pt_pid" || is_alive "$pt_sleep"; }; do
  sleep 1
  pt_j=$((pt_j + 1))
done
# Assert
pt_left=0
if is_alive "$pt_pid" || is_alive "$pt_sleep"; then
  pt_left=1
fi
pt_procs=$(pgrep -f "$pt/" 2> /dev/null | wc -l | tr -d ' ')
for pt_proc in $(pgrep -f "$pt/" 2> /dev/null); do
  kill -KILL "$pt_proc" 2> /dev/null
done
if is_alive "$pt_sleep"; then
  kill -KILL "$pt_sleep" 2> /dev/null
fi
wait "$pt_pid" 2> /dev/null
reason=""
if [ "$pt_i" -ge 20 ]; then
  reason="the sleep never started"
elif [ "$pt_left" -ne 0 ]; then
  reason="the suite or its sleep $pt_sleep still alive 30 seconds after TERM"
elif [ "$pt_procs" -ne 0 ]; then
  reason="$pt_procs process(es) of the mini suite still alive after TERM"
elif [ -n "$(ls -A "$pt/tmp")" ]; then
  reason="TMPDIR of the mini suite is not empty after TERM"
fi
par_result "p4 TERM to the suite leaves no process alive and an empty TMPDIR" "$reason"

# Case p5: a VALIDATE_WORKFLOW_TEST_PARTS that is not a positive integer exits 2 with its FAIL line, and no case runs.
pe="$TMP/mini-p5"
mkdir -p "$pe/tmp" || exit 2
printf '%s\n' '# Case q1: would pass' 'par_result "q1 runs" ""' > "$pe/blocks"
mini_suite "$pe" "$pe/blocks" 1
reason=""
for pe_val in 0 00 abc ""; do
  TMPDIR="$pe/tmp" VALIDATE_WORKFLOW_TEST_PARTS="$pe_val" sh "$pe/tools/validate_workflow/tests/run.sh" > "$pe/out" 2>&1
  pe_rc=$?
  if [ "$pe_rc" -ne 2 ]; then
    reason="${reason:+$reason; }value '$pe_val' exits $pe_rc, expected 2"
  elif ! grep -q "^FAIL: suite: VALIDATE_WORKFLOW_TEST_PARTS must be a positive integer" "$pe/out"; then
    reason="${reason:+$reason; }value '$pe_val' gives no FAIL line"
  elif grep -q "q1" "$pe/out"; then
    reason="${reason:+$reason; }value '$pe_val' runs a case"
  fi
done
par_result "p5 a VALIDATE_WORKFLOW_TEST_PARTS that is not a positive integer exits 2 and runs no case" "$reason"

# Case p6: an inherited VW_PART_RESULT and VW_PART_HERE do not turn a failing suite into exit 0 or a crash.
pf="$TMP/mini-p6"
mkdir -p "$pf/tmp" || exit 2
printf '%s\n' '# Case f1: fails' 'par_result "f1 fails" "broken on purpose"' > "$pf/blocks"
mini_suite "$pf" "$pf/blocks" 1
reason=""
for pf_parts in 1 2; do
  TMPDIR="$pf/tmp" VW_PART_RESULT="$pf/result" VW_PART_HERE=/nonexistent VALIDATE_WORKFLOW_TEST_PARTS="$pf_parts" \
    sh "$pf/tools/validate_workflow/tests/run.sh" > "$pf/out$pf_parts" 2>&1
  pf_rc=$?
  if [ "$pf_rc" -ne 1 ]; then
    reason="${reason:+$reason; }parts $pf_parts exits $pf_rc, expected 1"
  elif ! grep -qxF "FAIL: f1 fails: broken on purpose" "$pf/out$pf_parts"; then
    reason="${reason:+$reason; }parts $pf_parts has no FAIL line for f1"
  fi
done
par_result "p6 an inherited VW_PART_RESULT and VW_PART_HERE do not change the exit status of a failing suite" "$reason"

# Case p7: a case headed "# Case par-term-" runs alone after the parts, so it sees the marker that g1 creates after 2 seconds.
pg="$TMP/mini-p7"
mkdir -p "$pg/tmp" || exit 2
{
  printf '%s\n' '# Case g1: sleeps 2 seconds, then creates a marker' "sleep 2; : > \"$pg/marker\"; par_result \"g1 creates the marker\" \"\""
  # shellcheck disable=SC2016 # the case text is literal; "$r" expands in the mini suite
  printf '%s\n' '# Case par-term-g2: passes only when the marker exists' "if [ -f \"$pg/marker\" ]; then r=; else r=\"marker missing\"; fi" 'par_result "g2 sees the marker" "$r"'
} > "$pg/blocks"
mini_suite "$pg" "$pg/blocks" 2
TMPDIR="$pg/tmp" VALIDATE_WORKFLOW_TEST_PARTS=2 sh "$pg/tools/validate_workflow/tests/run.sh" > "$pg/out" 2>&1
RC=$?
# Assert
reason=""
if [ "$RC" -ne 0 ]; then
  reason="mini suite exited $RC, expected 0"
elif ! grep -qxF "CASES RUN: 2; FAILED: 0" "$pg/out"; then
  reason="total line is not CASES RUN: 2; FAILED: 0"
fi
par_result "p7 a par-term case runs after the parts and sees the marker an earlier part created" "$reason"

# Case p8 TERM while a case that runs alone sleeps: the mini suite's only case is headed par-term, so
# it runs in the alone part, the part the suite shell waits for last. Only processes whose command
# line holds this run's own folder count, so another run of the suite is never seen. The mini suite
# gets 30 seconds after TERM. A suite or sleep still alive then is a FAIL, and this case's processes
# are killed so none is left behind.
pq="$TMP/mini-p8"
mkdir -p "$pq/tmp" || exit 2
printf '%s\n' '# Case par-term-t1: sleeps until TERM' "sleep 90 & echo \$! > $pq/sleep.pid" 'wait' 'par_result "t1 wakes" ""' > "$pq/blocks"
mini_suite "$pq" "$pq/blocks" 1
TMPDIR="$pq/tmp" VALIDATE_WORKFLOW_TEST_PARTS=2 sh "$pq/tools/validate_workflow/tests/run.sh" > "$pq/out" 2>&1 &
pq_pid=$!
pq_i=0
while [ ! -s "$pq/sleep.pid" ] && [ "$pq_i" -lt 20 ]; do
  sleep 1
  pq_i=$((pq_i + 1))
done
pq_sleep=$(cat "$pq/sleep.pid" 2> /dev/null)
kill -TERM "$pq_pid" 2> /dev/null
pq_j=0
while [ "$pq_j" -lt 30 ] && { is_alive "$pq_pid" || is_alive "$pq_sleep"; }; do
  sleep 1
  pq_j=$((pq_j + 1))
done
# Assert
pq_left=0
if is_alive "$pq_pid" || is_alive "$pq_sleep"; then
  pq_left=1
fi
pq_procs=$(pgrep -f "$pq/" 2> /dev/null | wc -l | tr -d ' ')
for pq_proc in $(pgrep -f "$pq/" 2> /dev/null); do
  kill -KILL "$pq_proc" 2> /dev/null
done
if is_alive "$pq_sleep"; then
  kill -KILL "$pq_sleep" 2> /dev/null
fi
wait "$pq_pid" 2> /dev/null
reason=""
if [ "$pq_i" -ge 20 ]; then
  reason="the sleep never started"
elif [ "$pq_left" -ne 0 ]; then
  reason="the suite or its sleep $pq_sleep still alive 30 seconds after TERM"
elif [ "$pq_procs" -ne 0 ]; then
  reason="$pq_procs process(es) of the mini suite still alive after TERM"
elif [ -n "$(ls -A "$pq/tmp")" ]; then
  reason="TMPDIR of the mini suite is not empty after TERM"
fi
par_result "p8 TERM while a case that runs alone sleeps leaves no process alive and an empty TMPDIR" "$reason"

# Suite end: the case count check and the summary. A part of a parallel run writes its counts instead.
if [ -n "${VW_PART_RESULT:-}" ]; then
  echo "$CASES $FAILS" > "$VW_PART_RESULT"
  exit 0
fi
if [ "$CASES" -ne "$EXPECTED_CASES" ]; then
  echo "FAIL: suite: ran $CASES cases, expected $EXPECTED_CASES"
  FAILS=$((FAILS + 1))
fi
echo "CASES RUN: $CASES; FAILED: $FAILS"
if [ "$FAILS" -ne 0 ] || [ "$CASES" -eq 0 ]; then
  exit 1
fi
exit 0
