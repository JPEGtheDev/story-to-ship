#!/bin/sh
# validate-workflow guard. Compares the head validate workflow
# and checks.list with the base and reports:
#   R1  a base step, covers path or proof entry that the head drops, or a base
#       trigger (push, pull_request, workflow_dispatch) the head drops
#   R2  a proof whose control run fails or whose must-fail run lacks the
#       expected output
#   R3  a head step with no step entry, or a new head step lacking a proof entry
#   R4  a skip key or path filter whose head count exceeds the base count
#   R5  a list entry naming a step absent from the head workflow
# A pending entry (coverage debt) is accepted on the base list only; a pending
# entry on the head list is refused at parse, so the run exits 2.
# Usage: sh tools/validate_workflow/run.sh
# Env: VALIDATE_WORKFLOW_ROOT (default: current directory),
#      VALIDATE_WORKFLOW_BASE (default: origin/main),
#      VALIDATE_WORKFLOW_JOBS (default: CPU count, at most 4; a set value must be a decimal integer above 0, else exit 2).
# Exit: 0 no findings; 1 one or more findings; 2 cannot run.
# The control run is shared per step and envs: one control job per distinct pair among the proofs
# run, and one fail job per proof. Jobs run in bounded parallel workers (JOBS at a time); each fail
# job starts after its control job, and results print in checks.list order.

set -u
# An exported CDPATH makes cd print the directory it enters, which corrupts captured paths.
unset CDPATH

WF=.github/workflows/validate.yml
LIST=tools/validate_workflow/checks.list
ROOT=${VALIDATE_WORKFLOW_ROOT:-.}
BASE=${VALIDATE_WORKFLOW_BASE:-origin/main}
TAB=$(printf '\t')
FINDINGS=0
# PROOF_RES: the name stem of a finished proof's result files, TMP/PROOF_RES<N>.rc, .out and .err.
# tests/run.sh reads this line to build the shims of its proof-result cases.
PROOF_RES=res.p
# CONTROL_TREE: the name stem of a control job's copied tree, TMP/CONTROL_TREE<N>; tests/run.sh reads this line.
CONTROL_TREE=control.

TMP=$(mktemp -d) || exit 2
RUN_PAIRS=

# kill_tree PID: kill the descendants of PID first (found with pgrep -P), then PID itself.
# shellcheck disable=SC2317,SC2329
kill_tree() {
  if command -v pgrep > /dev/null 2>&1; then
    for kt_child in $(pgrep -P "$1" 2> /dev/null); do
      kill_tree "$kt_child"
    done
  fi
  kill -TERM "$1" 2> /dev/null
}

# cleanup: kill every running job and its descendants, wait for the jobs, then
# remove TMP. It runs on EXIT and keeps the exit status of run.sh.
# shellcheck disable=SC2317,SC2329
cleanup() {
  cl_status=$?
  for cl_pair in $RUN_PAIRS; do
    kill_tree "${cl_pair#*:}"
  done
  for cl_pair in $RUN_PAIRS; do
    wait "${cl_pair#*:}" 2> /dev/null
  done
  rm -rf "$TMP"
  exit "$cl_status"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

# finding ID DETAIL: print one FINDING line and count it.
finding() {
  FINDINGS=$((FINDINGS + 1))
  printf 'FINDING %s: %s\n' "$1" "$2"
}

# die MESSAGE: diagnostic on standard error, then exit 2.
die() {
  printf 'validate-workflow: %s\n' "$1" >&2
  exit 2
}

# workflow_parse WORKFLOW STEPS BLOCKS: STEPS gets each step name in order; BLOCKS
# gets NAME<TAB>LINE for each non-comment line of each named step block. A line
# that starts with six spaces and a dash is a step entry; the only other entries
# allowed are unnamed uses: steps (such as checkout or setup-python). Anything else exits 2.
workflow_parse() {
  : > "$2"
  : > "$3"
  awk -v steps="$2" -v blocks="$3" '
    /^      - / {
      if (index($0, "      - name: ") == 1 && length($0) > 14) {
        block = substr($0, 15)
        print block > steps
        inblock = 1
        next
      }
      if (index($0, "      - uses:") == 1) {
        inblock = 0
        next
      }
      print "validate-workflow: unrecognized step line " NR ": " $0 | "cat 1>&2"
      exit 2
    }
    /^  [A-Za-z]/ { inblock = 0; next }
    inblock && !/^[ \t]*#/ { print block "\t" $0 > blocks }
  ' "$1"
}

# parse_list CHECKS OUT KIND: copy the entries of CHECKS to OUT after the strict check.
# KIND is base or head; a pending entry is accepted only for base. Blank lines and lines
# starting with # are skipped. Exits 2 on a malformed line.
parse_list() {
  awk -F "$TAB" -v kind="$3" '
    function takes_text(mode) {
      return mode == "append" || mode == "insert-before" || mode == "insert-before-close" || mode == "replace" || mode == "delete-line"
    }
    /^#/ || /^[ \t]*$/ { next }
    {
      problem = ""
      if ($1 == "step") want = 2
      else if ($1 == "covers" || ($1 == "pending" && kind == "base")) want = 3
      else if ($1 == "proof") want = takes_text($5) ? 7 : 6
      else want = 0
      if ($1 == "proof" && NF == 6 && $6 == "") {
        print "validate-workflow: empty expected output substring in checks.list line " NR | "cat 1>&2"
        exit 2
      }
      if ($1 == "pending" && kind == "head") {
        problem = "pending is refused on the head list"
      } else if (want == 0) {
        problem = "unknown type"
      } else if (NF != want) {
        problem = "expected " want " fields"
      } else {
        for (i = 2; i <= NF && problem == ""; i++) {
          if ($i == "") problem = "empty field " i
        }
        if (problem == "" && $1 == "proof" && $5 != "empty" && $5 != "oversize" && !takes_text($5)) {
          problem = "unknown proof mode " $5
        }
      }
      if (problem == "" && $2 ~ /^[ \t]|[ \t]$/) problem = "step name has surrounding whitespace"
      if (problem != "") {
        print FILENAME ": line " NR ": malformed, " problem | "cat 1>&2"
        exit 2
      }
      print
    }
  ' "$1" > "$2"
}

# has_entry KIND STEP FILE: exit 0 when FILE holds a KIND entry naming STEP.
has_entry() {
  VW_KIND=$1 VW_STEP=$2 awk -F "$TAB" '
    ($1 "") == (ENVIRON["VW_KIND"] "") && ($2 "") == (ENVIRON["VW_STEP"] "") { found = 1 }
    END { exit !found }
  ' "$3"
}

# has_covers STEP PATH FILE: exit 0 when FILE holds a covers entry naming STEP and PATH.
has_covers() {
  VW_STEP=$1 VW_PATH=$2 awk -F "$TAB" '
    ($1 "") == "covers" && ($2 "") == (ENVIRON["VW_STEP"] "") && ($3 "") == (ENVIRON["VW_PATH"] "") { found = 1 }
    END { exit !found }
  ' "$3"
}

# in_block STEP PATH BLOCKS: exit 0 when a non-comment line of STEP's block holds PATH.
in_block() {
  VW_STEP=$1 VW_PATH=$2 awk '
    index($0, ENVIRON["VW_STEP"] "\t") == 1 {
      line = substr($0, length(ENVIRON["VW_STEP"]) + 2)
      if (index(line, ENVIRON["VW_PATH"]) > 0) found = 1
    }
    END { exit !found }
  ' "$3"
}

# has_head_step STEP: exit 0 when the head workflow has a step named STEP.
has_head_step() {
  grep -Fxq -- "$1" "$TMP/head.steps"
}

# check_removal: R1 for base steps and for base covers and proof entries the head drops.
check_removal() {
  while IFS= read -r step; do
    if ! has_head_step "$step"; then
      finding R1 "base step \"$step\" is absent from the head workflow"
    fi
  done < "$TMP/base.steps"

  while IFS="$TAB" read -r kind step detail; do
    has_head_step "$step" || continue
    case $kind in
      covers)
        in_block "$step" "$detail" "$TMP/head.blocks" ||
          finding R1 "base covers path \"$detail\" of step \"$step\" is absent from the head step block (non-comment line)"
        has_covers "$step" "$detail" "$TMP/head.list" ||
          finding R1 "base covers path \"$detail\" of step \"$step\" is absent from the head checks.list"
        ;;
      proof)
        has_entry proof "$step" "$TMP/head.list" ||
          finding R1 "base proof entry of step \"$step\" is absent from the head list"
        ;;
    esac
  done < "$TMP/base.list"
}

# check_new_steps: R3 for head steps without a step entry, and for new head steps
# without a proof entry.
check_new_steps() {
  while IFS= read -r step; do
    has_entry step "$step" "$TMP/head.list" ||
      finding R3 "head step \"$step\" has no step entry in checks.list"
    if ! grep -Fxq -- "$step" "$TMP/base.steps"; then
      has_entry proof "$step" "$TMP/head.list" ||
        finding R3 "new head step \"$step\" has no proof entry"
    fi
  done < "$TMP/head.steps"
}

# check_list_entries: R5 for each head list entry naming a step absent from the head.
check_list_entries() {
  while IFS="$TAB" read -r kind step detail; do
    has_head_step "$step" ||
      finding R5 "$kind entry names step \"$step\", which is absent from the head workflow"
  done < "$TMP/head.list"
}

# on_triggers WORKFLOW: print each push, pull_request or workflow_dispatch key of the on: block.
on_triggers() {
  awk '
    /^on:/ { area = 1; next }
    /^[^[:space:]#]/ { area = 0 }
    area && /^[[:space:]]*(push|pull_request|workflow_dispatch):/ {
      name = $0
      sub(/^[[:space:]]*/, "", name)
      sub(/:.*/, "", name)
      print name
    }
  ' "$1"
}

# skip_counts WORKFLOW: print "KEY COUNT" for each skip key and path filter. Step-level keys
# sit at exactly eight spaces and job-level keys at exactly four; a run block holds only
# deeper lines, so these never match inside one. paths and paths-ignore count inside on:.
skip_counts() {
  awk '
    /^on:/ { area = "on"; next }
    /^[^[:space:]#]/ { area = "" }
    area == "on" && /^[[:space:]]+paths(-ignore)?:/ { n["on-paths"]++ }
    /^        if:/ { n["step-if"]++ }
    /^        continue-on-error:/ { n["step-continue-on-error"]++ }
    /^    if:/ { n["job-if"]++ }
    /^    continue-on-error:/ { n["job-continue-on-error"]++ }
    END {
      split("step-if step-continue-on-error job-if job-continue-on-error on-paths", keys, " ")
      for (i = 1; i <= 5; i++) print keys[i], n[keys[i]] + 0
    }
  ' "$1"
}

# check_triggers: R1 for each base trigger absent from the head on: block.
check_triggers() {
  on_triggers "$TMP/base.wf" > "$TMP/base.triggers"
  on_triggers "$ROOT/$WF" > "$TMP/head.triggers"
  while IFS= read -r t; do
    grep -Fxq -- "$t" "$TMP/head.triggers" ||
      finding R1 "base trigger \"$t\" is absent from the head on: block"
  done < "$TMP/base.triggers"
}

# check_skip_keys: R4 for each skip key or path filter whose head count exceeds the base count.
check_skip_keys() {
  skip_counts "$TMP/base.wf" > "$TMP/base.keys"
  skip_counts "$ROOT/$WF" > "$TMP/head.keys"
  while IFS=' ' read -r key head_n; do
    base_n=$(awk -v k="$key" '$1 == k { print $2 }' "$TMP/base.keys")
    if [ "$head_n" -gt "$base_n" ]; then
      finding R4 "head has $head_n \"$key\" key(s) against $base_n in base; skip keys and path filters are refused"
    fi
  done < "$TMP/head.keys"
}

# extract_run STEP WORKFLOW OUT: write the run block of STEP to OUT and exit 0. A block scalar
# (run: |) gives its content lines with the ten-space indent removed; a single-line run gives
# its command. Exit 1 when the step has no run key.
# scripts/ci-local.sh carries a copy of this function; scripts/tests/test-ci-local.sh fails when the two differ.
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

# copy_git_dir GITDIR: give the proof tree a private .git, built from the absolute git dir
# GITDIR of ROOT and its common git dir. It copies HEAD, index, config, packed-refs, refs and
# shallow, and objects/info/alternates points at the common dir's objects. No object is copied,
# so a write in a proof tree never reaches the real store.
copy_git_dir() {
  cgd_gitdir=$1
  cgd_commondir=$(git -C "$ROOT" rev-parse --git-common-dir) || die "cannot find the git common dir"
  case "$cgd_commondir" in
    /*) ;;
    *) cgd_commondir="$(cd -- "$ROOT" && pwd)/$cgd_commondir" ;;
  esac
  mkdir "$TMP/tree/.git" || die "cannot make the proof tree git dir"
  cp "$cgd_gitdir/HEAD" "$TMP/tree/.git/HEAD" || die "cannot copy HEAD into the proof tree"
  if [ -f "$cgd_gitdir/index" ]; then
    cp "$cgd_gitdir/index" "$TMP/tree/.git/index" || die "cannot copy the index into the proof tree"
  fi
  cp "$cgd_commondir/config" "$TMP/tree/.git/config" || die "cannot copy the config into the proof tree"
  if [ -f "$cgd_commondir/packed-refs" ]; then
    cp "$cgd_commondir/packed-refs" "$TMP/tree/.git/packed-refs" || die "cannot copy packed-refs into the proof tree"
  fi
  cp -R "$cgd_commondir/refs" "$TMP/tree/.git/refs" || die "cannot copy the refs into the proof tree"
  if [ -f "$cgd_commondir/shallow" ]; then
    cp "$cgd_commondir/shallow" "$TMP/tree/.git/shallow" || die "cannot copy shallow into the proof tree"
  fi
  mkdir -p "$TMP/tree/.git/objects/info" || die "cannot make the proof tree objects dir"
  printf '%s\n' "$cgd_commondir/objects" > "$TMP/tree/.git/objects/info/alternates" || die "cannot write alternates"
}

# prepare_tree: copy the tracked files of ROOT into TMP/tree once. When ROOT has a .git, the
# tree also gets a private git dir (copy_git_dir).
prepare_tree() {
  mkdir "$TMP/tree" || die "cannot make the proof tree"
  command -v python3 > /dev/null 2>&1 || die "python3 is required to prepare the proof tree"
  git -C "$ROOT" ls-files -z > "$TMP/tracked" || die "cannot list the tracked files"
  python3 - "$ROOT" "$TMP/tree" "$TMP/tracked" <<'PY' || die "cannot copy tracked files into the proof tree"
import os
import shutil
import sys

root, tree, tracked_path = sys.argv[1], sys.argv[2], sys.argv[3]
with open(tracked_path, "rb") as fh:
    raw = fh.read()
if not raw:
    sys.exit(0)

seen = set()
for entry in raw.split(b"\0"):
    if not entry or entry in seen:
        continue
    seen.add(entry)
    rel = os.fsdecode(entry)
    src = os.path.join(root, rel)
    if not os.path.isfile(src):
        continue
    dst = os.path.join(tree, rel)
    parent = os.path.dirname(dst)
    if parent:
        os.makedirs(parent, exist_ok=True)
    if os.path.islink(src):
        os.symlink(os.readlink(src), dst)
    else:
        shutil.copy2(src, dst)
PY
  if [ -e "$ROOT/.git" ] && pt_gitdir=$(git -C "$ROOT" rev-parse --absolute-git-dir 2> /dev/null); then
    copy_git_dir "$pt_gitdir"
  fi
}

# run_block DIR ENVS BODY OUT: run BODY under bash -eo pipefail in DIR with the ENVS
# pairs exported ("-" exports none) and VALIDATE_WORKFLOW_INNER=1, so a guard run
# inside a proof does not recurse. Standard input is empty; output goes to OUT.
run_block() {
  rb_dir=$1 rb_envs=$2 rb_body=$3 rb_out=$4
  (
    cd "$rb_dir" || exit 2
    set --
    if [ "$rb_envs" != - ]; then
      set -f
      for pair in $rb_envs; do set -- "$@" "$pair"; done
      set +f
    fi
    exec env VALIDATE_WORKFLOW_INNER=1 "$@" bash -eo pipefail "$rb_body" < /dev/null
  ) > "$rb_out" 2>&1
}

# copy_tree DEST: copy the prepared proof tree to DEST, a path that does not exist yet.
copy_tree() {
  cp -R "$TMP/tree" "$1" || die "cannot copy the proof tree"
}

# text_lines TEXT: print TEXT, one line per literal backslash-n in TEXT. TEXT reaches awk
# through ENVIRON, so no shell expands its dollar signs or backslashes.
text_lines() {
  VW_TEXT=$1 awk 'BEGIN {
    s = ENVIRON["VW_TEXT"]
    while ((i = index(s, "\\n")) > 0) { printf "%s\n", substr(s, 1, i - 1); s = substr(s, i + 2) }
    printf "%s\n", s
  }'
}

# need_one_line FILE TEXT NAME: die (exit 2) unless FILE has exactly one line that holds TEXT
# as a literal substring; NAME is the repo-relative path of FILE, used in the message.
need_one_line() {
  vw_hits=$(VW_TEXT=$2 awk 'index($0, ENVIRON["VW_TEXT"]) > 0 { n++ } END { print n + 0 }' "$1") ||
    die "cannot count the matching lines of $3"
  [ "$vw_hits" -eq 1 ] || die "delete-line in $3 needs exactly one matching line, found $vw_hits"
}

# apply_mode FILE MODE TEXT: empty truncates FILE to 0 bytes; oversize writes 20001 bytes of x;
# append adds TEXT to the end of FILE, one line per literal backslash-n in TEXT. insert-before
# puts TEXT, split the same way, before the last line of FILE. insert-before-close puts
# TEXT before the second line of FILE that is exactly ---, the frontmatter closing line; a
# FILE with no second --- line is left unchanged. replace removes FILE (a link is removed,
# not its target) and writes TEXT, split the same way as append, as a regular file at its path.
# delete-line removes the one line of FILE that holds TEXT as a literal substring (not a regular
# expression); the count of matching lines must be exactly one, else the run exits 2. NAME is the
# repo-relative path of FILE, used in that message. parse_list has already refused any other mode.
# The need_one_line call in the delete-line arm is a deliberate guard: fail_job runs the same check
# first, so apply_mode never deletes from a file where TEXT matches other than one line.
apply_mode() {
  case $2 in
    empty) : > "$1" ;;
    delete-line)
      need_one_line "$1" "$3" "$4"
      VW_TEXT=$3 awk 'index($0, ENVIRON["VW_TEXT"]) == 0' "$1" > "$1.new" && mv "$1.new" "$1" ;;
    replace) rm -f "$1" && text_lines "$3" > "$1" ;;
    oversize) awk 'BEGIN { s = sprintf("%20001s", ""); gsub(/ /, "x", s); printf "%s", s }' > "$1" ;;
    append) text_lines "$3" >> "$1" ;;
    insert-before)
      VW_TEXT=$3 awk 'BEGIN {
        s = ENVIRON["VW_TEXT"]
        while ((i = index(s, "\\n")) > 0) { add[++n] = substr(s, 1, i - 1); s = substr(s, i + 2) }
        add[++n] = s
      }
      { line[++m] = $0 }
      END {
        for (i = 1; i < m; i++) print line[i]
        for (i = 1; i <= n; i++) print add[i]
        if (m > 0) print line[m]
      }' "$1" > "$1.new" && mv "$1.new" "$1" ;;
    insert-before-close)
      VW_TEXT=$3 awk 'BEGIN {
        s = ENVIRON["VW_TEXT"]
        while ((i = index(s, "\\n")) > 0) { add[++n] = substr(s, 1, i - 1); s = substr(s, i + 2) }
        add[++n] = s
      }
      { line[++m] = $0 }
      END {
        for (i = 1; i <= m; i++) {
          if (line[i] == "---" && ++dashes == 2) {
            for (j = 1; j <= n; j++) print add[j]
          }
          print line[i]
        }
      }' "$1" > "$1.new" && mv "$1.new" "$1" ;;
  esac
}

# control_job N STEP ENVS: the control job of the key (STEP, ENVS) whose first proof is N. It runs
# in a worker. It extracts the run block of STEP to TMP/body.N.sh, runs that block on an unchanged
# copy of the prepared tree with ENVS, and writes to TMP/ctl.N.status "pass", "fail", or "norun"
# when the step has no run block. The control tree is removed as soon as its run ends.
control_job() {
  cj_n=$1 cj_step=$2 cj_envs=$3
  if ! extract_run "$cj_step" "$ROOT/$WF" "$TMP/body.$cj_n.sh"; then
    printf norun > "$TMP/ctl.$cj_n.status"
    return 0
  fi
  cj_tree=$TMP/$CONTROL_TREE$cj_n
  copy_tree "$cj_tree"
  if run_block "$cj_tree" "$cj_envs" "$TMP/body.$cj_n.sh" "$TMP/control.$cj_n.out"; then
    printf pass > "$TMP/ctl.$cj_n.status"
  else
    printf fail > "$TMP/ctl.$cj_n.status"
  fi
  rm -rf "$cj_tree"
  return 0
}

# fail_job N CID STEP ENVS TARGET MODE TEXT ADDTEXT: the fail job of proof N, run in a worker once
# the control job CID of its key has finished. A step without run block prints its R2 finding. The
# delete-line check (need_one_line) runs next and dies with exit 2 when it fails. A failed control
# prints the control FINDING and starts no fail run. A control with no status left no result; the
# fail job prints nothing and flush_control reports it. Otherwise the fail run works on its own fresh
# copy of the prepared tree: target check, apply_mode, must-fail run, grep. The worker prints the
# PROOF ok line or the FINDING line to standard output and removes its tree on every return.
fail_job() {
  fj_n=$1 fj_cid=$2 fj_step=$3 fj_envs=$4 fj_target=$5 fj_mode=$6 fj_text=$7 fj_add=$8
  fj_status=
  if [ -f "$TMP/ctl.$fj_cid.status" ]; then read -r fj_status < "$TMP/ctl.$fj_cid.status"; fi
  if [ "$fj_status" = norun ]; then
    finding R2 "proof for \"$fj_step\" has no run block in the head workflow"
    return 0
  fi
  if [ "$fj_mode" = delete-line ] && [ -f "$ROOT/$fj_target" ]; then
    need_one_line "$ROOT/$fj_target" "$fj_add" "$fj_target"
  fi
  if [ "$fj_status" = fail ]; then
    finding R2 "proof control for \"$fj_step\" failed"
    return 0
  fi
  if [ "$fj_status" != pass ]; then
    return 0
  fi
  fj_tree=$TMP/fail.$fj_n
  copy_tree "$fj_tree"
  if [ ! -f "$fj_tree/$fj_target" ]; then
    finding R2 "proof target \"$fj_target\" of step \"$fj_step\" is absent from the tree"
    rm -rf "$fj_tree"
    return 0
  fi
  apply_mode "$fj_tree/$fj_target" "$fj_mode" "$fj_add" "$fj_target"
  if ! run_block "$fj_tree" "$fj_envs" "$TMP/body.$fj_cid.sh" "$TMP/fail.$fj_n.out" &&
    grep -Fq -- "$fj_text" "$TMP/fail.$fj_n.out"; then
    printf 'PROOF ok: %s\n' "$fj_step"
  else
    finding R2 "proof for \"$fj_step\" did not fail with the expected output"
  fi
  rm -rf "$fj_tree"
  return 0
}

# result_stem ID: set the global RES_STEM to the path stem of the result files of job ID. It sets a
# variable rather than printing, so the caller needs no command substitution, which would start a
# subshell on every poll. A fail job (ID pN) writes TMP/PROOF_RES<N>, so its files are
# PROOF_RES<N>.rc, .out and .err; a control job (ID cN) writes TMP/res.ID.
result_stem() {
  case $1 in
    p*) RES_STEM="$TMP/$PROOF_RES${1#p}" ;;
    *) RES_STEM="$TMP/res.$1" ;;
  esac
}

# start_job ID KIND ARGS: run a background job named ID (c for a control job, p for a fail job, then
# the proof number). KIND is control or fail and selects control_job or fail_job, called with ARGS.
# Its standard output, standard error and exit status go to the files of result_stem ID (.out, .err
# and .rc); the pair ID:PID is appended to RUN_PAIRS, which keeps the pid until reap_one has waited
# for it. TMP/go.ID marks the job as started.
start_job() {
  # Case par-kill-worker kills the wrapper, the grandparent of the probe's shell: keep both subshell layers here.
  sj_id=$1 sj_kind=$2
  shift 2
  result_stem "$sj_id"
  sj_res=$RES_STEM
  : > "$TMP/go.$sj_id"
  { ( if [ "$sj_kind" = control ]; then control_job "$@"; else fail_job "$@"; fi ) < /dev/null > "$sj_res.out" 2> "$sj_res.err"; echo $? > "$sj_res.rc"; } &
  sj_pid=$!
  RUN_PAIRS="${RUN_PAIRS:+$RUN_PAIRS }$sj_id:$sj_pid"
  running_n=$((running_n + 1))
}

# start_one_ready: start the first job, in checks.list order, that is ready and not yet started.
# A control job is ready at once; it comes before the first proof of its key. A fail job is ready
# once TMP/fin.cCID exists, that is, its control job has been reaped. Return 0 when a job started,
# 1 when none is ready. The plan lines hold: proof number, control id, step, envs, target, mode,
# text, addtext.
start_one_ready() {
  while IFS="$TAB" read -r sr_n sr_cid sr_step sr_envs sr_target sr_mode sr_text sr_add; do
    if [ "$sr_cid" = "$sr_n" ] && [ ! -f "$TMP/go.c$sr_cid" ]; then
      start_job "c$sr_cid" control "$sr_cid" "$sr_step" "$sr_envs"
      return 0
    fi
    if [ ! -f "$TMP/go.p$sr_n" ] && [ -f "$TMP/fin.c$sr_cid" ]; then
      start_job "p$sr_n" fail "$sr_n" "$sr_cid" "$sr_step" "$sr_envs" "$sr_target" "$sr_mode" "$sr_text" "$sr_add"
      return 0
    fi
  done < "$TMP/plan"
  return 1
}

# reap_one: find the first job of RUN_PAIRS that has finished: its result .rc file (result_stem)
# is not empty, or its worker is gone (kill -0 fails) and it left no rc. Wait for that pid, mark the
# job finished (TMP/fin.ID), then drop its pair from RUN_PAIRS, so cleanup kills it only until the
# wait returns. Return 0 when a job was reaped, 1 when none has finished yet.
reap_one() {
  for ro_pair in $RUN_PAIRS; do
    ro_n=${ro_pair%%:*}
    ro_pid=${ro_pair#*:}
    result_stem "$ro_n"
    if [ -s "$RES_STEM.rc" ] || ! kill -0 "$ro_pid" 2> /dev/null; then
      wait "$ro_pid" 2> /dev/null
      : > "$TMP/fin.$ro_n"
      ro_keep_n=
      for ro_other in $RUN_PAIRS; do
        [ "$ro_other" = "$ro_pair" ] || ro_keep_n="${ro_keep_n:+$ro_keep_n }$ro_other"
      done
      RUN_PAIRS=$ro_keep_n
      return 0
    fi
  done
  return 1
}

# flush_control N CID STEP: run before the first proof N of a key prints. It checks the control job
# CID of that key. A control whose rc or status cannot be read left no result: die, exit 2. A control
# that exits non-zero prints its stderr and stops the guard with exit 2.
flush_control() {
  fc_n=$1 fc_cid=$2 fc_step=$3
  fc_rc=$(cat "$TMP/res.c$fc_cid.rc" 2> /dev/null)
  case $fc_rc in '' | *[!0-9]*) die "proof $fc_n left no result: the control run of \"$fc_step\" did not report" ;; esac
  if [ "$fc_rc" -ne 0 ]; then
    cat "$TMP/res.c$fc_cid.err" >&2
    die "proof $fc_n: the control run of \"$fc_step\" exited with status $fc_rc"
  fi
  [ -s "$TMP/ctl.$fc_cid.status" ] || die "proof $fc_n left no result: the control run of \"$fc_step\" wrote no status"
}

# flush_proof N: print the buffered result of the fail job of proof N, count its findings,
# and exit 2 on a non-zero worker status. A proof whose rc or out file cannot be read
# left no result: die, exit 2. The .out file of PROOF_RES N is read twice on purpose: the first cat only
# proves it reads, the second prints it, because command substitution would strip the
# trailing newlines of the output.
flush_proof() {
  rp_i=$1
  rp_rc=$(cat "$TMP/$PROOF_RES$rp_i.rc") || die "proof $rp_i left no result"
  case $rp_rc in '' | *[!0-9]*) die "proof $rp_i left no result" ;; esac
  cat "$TMP/$PROOF_RES$rp_i.out" > /dev/null || die "proof $rp_i left no result"
  cat "$TMP/$PROOF_RES$rp_i.out"
  FINDINGS=$((FINDINGS + $(grep -c '^FINDING ' "$TMP/$PROOF_RES$rp_i.out")))
  if [ "$rp_rc" -ne 0 ]; then
    cat "$TMP/$PROOF_RES$rp_i.err" >&2
    exit 2
  fi
}

# flush_ready: print the results in list order, from next_to_print up to the last proof
# (total), for as long as the next proof's fail job is finished (TMP/fin.pN exists). The control
# job of a key is checked just before its first proof prints. flush_control and flush_proof exit 2
# on a failed worker, and only a result that comes first in list order can reach them.
flush_ready() {
  while [ "$next_to_print" -le "$total" ] && [ -f "$TMP/fin.p$next_to_print" ]; do
    fr_line=$(awk -F "$TAB" -v n="$next_to_print" 'NR == n { print $2 "\t" $3 }' "$TMP/plan")
    fr_cid=${fr_line%%"$TAB"*}
    fr_step=${fr_line#*"$TAB"}
    if [ "$fr_cid" = "$next_to_print" ]; then
      flush_control "$next_to_print" "$fr_cid" "$fr_step"
    fi
    flush_proof "$next_to_print"
    next_to_print=$((next_to_print + 1))
  done
}

# reap_next: poll until one running job has finished and reap it (reap_one). Poll with a
# foreground sleep of 0.1 second only while no job has finished; the sleep also lets the
# shell reap finished children, so kill -0 in reap_one is correct. Then print what is ready.
reap_next() {
  while ! reap_one; do
    sleep 0.1
  done
  running_n=$((running_n - 1))
  flush_ready
}

# run_proofs: plan the head proofs, then run the jobs. A proof for a step absent from the head is
# left to R5. Each plan line gets its key's control id: the number of the first proof with the same
# step and envs, so the control run is shared by every proof of that key. The control job of a key
# runs once, on an unchanged copy (control: exit 0 or not), and each fail job runs on a fresh copy
# with the target changed by the mode (must-fail: non-zero exit and the expected substring). At most
# JOBS jobs of either kind run at once. A job that is not ready does not hold a slot. Results are
# printed in list order as soon as the next one is finished.
run_proofs() {
  prepare_tree
  total=0
  : > "$TMP/plan"
  while IFS="$TAB" read -r kind step envs target mode text addtext; do
    [ "$kind" = proof ] || continue
    has_head_step "$step" || continue
    total=$((total + 1))
    rp_cid=$(VW_STEP=$step VW_ENVS=$envs awk -F "$TAB" '($3 "") == (ENVIRON["VW_STEP"] "") && ($4 "") == (ENVIRON["VW_ENVS"] "") { print $2; exit }' "$TMP/plan")
    [ -n "$rp_cid" ] || rp_cid=$total
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$total" "$rp_cid" "$step" "$envs" "$target" "$mode" "$text" "$addtext" >> "$TMP/plan"
  done < "$TMP/head.list"

  running_n=0
  next_to_print=1
  while :; do
    if [ "$running_n" -lt "$JOBS" ] && start_one_ready; then
      continue
    fi
    [ "$running_n" -gt 0 ] || break
    reap_next
  done
  flush_ready
}

# jobs_resolve: set JOBS from VALIDATE_WORKFLOW_JOBS. Unset or empty means the CPU count
# (nproc, else sysctl -n hw.ncpu, else 4), capped at 4; a count that is not a positive
# integer falls back to 4. A set value must be a plain decimal integer above 0, else die.
jobs_resolve() {
  jobs_value=${VALIDATE_WORKFLOW_JOBS:-}
  if [ -n "$jobs_value" ]; then
    case $jobs_value in
      *[!0-9]*) die "VALIDATE_WORKFLOW_JOBS must be a plain decimal integer above 0" ;;
    esac
    [ "$jobs_value" -gt 0 ] 2> /dev/null ||
      die "VALIDATE_WORKFLOW_JOBS must be a plain decimal integer above 0"
  else
    jobs_value=$(nproc 2> /dev/null) || jobs_value=$(sysctl -n hw.ncpu 2> /dev/null) || jobs_value=4
    case $jobs_value in
      '' | *[!0-9]*) jobs_value=4 ;;
    esac
    [ "$jobs_value" -gt 0 ] 2> /dev/null || jobs_value=4
    [ "$jobs_value" -gt 4 ] && jobs_value=4
  fi
  JOBS=$jobs_value
}

jobs_resolve

# Base ref: fetch origin/main once when the default ref is missing.
if ! git -C "$ROOT" rev-parse -q --verify "$BASE^{commit}" > /dev/null 2>&1; then
  if [ "$BASE" = origin/main ]; then
    git -C "$ROOT" fetch --no-tags --depth=1 origin +refs/heads/main:refs/remotes/origin/main > /dev/null 2>&1
  fi
  git -C "$ROOT" rev-parse -q --verify "$BASE^{commit}" > /dev/null 2>&1 ||
    die "base ref $BASE is not available"
fi

# Head inputs. An absent head checks.list counts as empty (every step then needs an entry).
[ -f "$ROOT/$WF" ] || die "head workflow $WF is absent under $ROOT"
HEAD_CHECKS=$ROOT/$LIST
[ -f "$HEAD_CHECKS" ] || HEAD_CHECKS=/dev/null

# Base inputs. An absent base checks.list counts as empty; an absent base workflow exits 2.
git -C "$ROOT" cat-file -e "$BASE:$WF" 2> /dev/null ||
  die "base workflow $WF is absent at $BASE"
git -C "$ROOT" show "$BASE:$WF" > "$TMP/base.wf" || die "cannot read base workflow at $BASE"
BASE_CHECKS=$TMP/base.checks
if git -C "$ROOT" cat-file -e "$BASE:$LIST" 2> /dev/null; then
  git -C "$ROOT" show "$BASE:$LIST" > "$BASE_CHECKS" || die "cannot read base checks.list at $BASE"
else
  BASE_CHECKS=/dev/null
fi

workflow_parse "$ROOT/$WF" "$TMP/head.steps" "$TMP/head.blocks" ||
  die "head workflow has an unrecognized step line"
workflow_parse "$TMP/base.wf" "$TMP/base.steps" "$TMP/base.blocks" ||
  die "base workflow has an unrecognized step line"
parse_list "$HEAD_CHECKS" "$TMP/head.list" head || die "malformed head checks.list"
parse_list "$BASE_CHECKS" "$TMP/base.list" base || die "malformed base checks.list"

check_removal
check_new_steps
check_list_entries
check_triggers
check_skip_keys

if [ "${VALIDATE_WORKFLOW_INNER:-}" = 1 ]; then
  echo "PROOF skipped: VALIDATE_WORKFLOW_INNER=1"
else
  run_proofs
fi

if [ "$FINDINGS" -eq 0 ]; then
  echo "OK validate-workflow"
  exit 0
fi
echo "validate-workflow: $FINDINGS findings"
exit 1
