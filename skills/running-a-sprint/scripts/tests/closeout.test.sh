#!/bin/sh
# Fixture tests for closeout-check.sh (cases 1-47, shift-note, merge-differs, merge-conflict with its object-name
# check, shim-no-merge-tree, binary-patch, textconv-patch, submodule-patch and relative-tmpdir) and closeout-steps.sh
# (group 2): the merged, fetch NOTE, ancestry, parents, patch and worktree lines, the -x and -P options, the gh
# failure paths, usage errors (exit 2), an unchanged-repositories check, the steps' removal, deletion, fast-forward
# and refusal paths, and the steps' issue, epic and flaky-run lines.
# No network: the gh command is a stub that prints a JSON fixture file, and every repository is a clone
# of a local bare origin under the test temp directory.
# CLOSEOUT_CHECK=<path> substitutes another script (used to prove a test can fail). When it is exported, the
# steps cases in group 2 run the substituted check too, because closeout-steps.sh reads it as well.
# shellcheck source=SCRIPTDIR/lib.sh
. "$(dirname "$0")/lib.sh"

# write_closeout_gh_stub <file>: a gh stand-in that dispatches on its arguments. "pr view" prints STUB_JSON
# (STUB_EXIT, when set, is its exit code). "issue view <n> --json state" prints $STUB_DIR/issue-<n>.json,
# "issue view <n> --json body" prints $STUB_DIR/epic-<n>.json and "run list ..." prints $STUB_DIR/runs.json.
# A read whose marker $STUB_DIR/fail-<key> exists exits 1; one whose $STUB_DIR/bad-<key> exists prints
# invalid JSON. The keys are issue, epic and flaky. Any other call exits 2.
# The single-quoted lines are stub source text, so their $ must stay unexpanded.
# shellcheck disable=SC2016
write_closeout_gh_stub() {
  printf '%s\n' '#!/bin/sh' \
    'if [ "$1 $2" = "pr view" ]; then' \
    '  if [ -n "${STUB_EXIT:-}" ]; then exit "$STUB_EXIT"; fi' \
    '  cat "$STUB_JSON"' \
    '  exit 0' \
    'fi' \
    'if [ "$1 $2" = "issue view" ]; then' \
    '  if [ "$5" = state ]; then _k=issue; else _k=epic; fi' \
    '  _f="$STUB_DIR/$_k-$3.json"' \
    'elif [ "$1 $2" = "run list" ]; then' \
    '  _k=flaky' \
    '  _f="$STUB_DIR/runs.json"' \
    'else' \
    '  printf "%s\n" "unexpected gh call: $*" >&2' \
    '  exit 2' \
    'fi' \
    'if [ -f "$STUB_DIR/fail-$_k" ]; then exit 1; fi' \
    'if [ -f "$STUB_DIR/bad-$_k" ]; then printf "%s\n" "not json"; exit 0; fi' \
    'cat "$_f"' > "$1" || return 1
  chmod +x "$1" || return 1
}

SCRIPT=${CLOSEOUT_CHECK:-$(dirname "$0")/../closeout-check.sh}
STUB=$TEST_TMP/gh-stub
JSON=$TEST_TMP/merge.json
export CLOSEOUT_GH="$STUB" STUB_JSON="$JSON" STUB_DIR="$TEST_TMP"
unset STUB_EXIT
write_closeout_gh_stub "$STUB" || exit 2

FX_PREFIX=example-tw
FX_BRANCH=agent/example-tw
FX_RECON=example-rc

# NOTE_FETCH: the fetch line printed after the merged line in every run, for the fixture branch.
NOTE_FETCH="NOTE fetch: ran git fetch origin main $FX_BRANCH"
# NOTE_GONE: the fetch line when the branch is not on origin (the host deleted it), so only main was fetched.
NOTE_GONE="NOTE fetch: ran git fetch origin main; $FX_BRANCH is not on origin"
# PATCH_OK: the patch line when the squash and the branch diff are equal.
PATCH_OK='OK patch: squash equals branch diff'

# short7 <sha>: the first seven characters of a sha.
short7() {
  printf '%s\n' "$1" | awk '{ print substr($0, 1, 7) }'
}

# write_merge <state> <sha or null>: the gh pr view document for the merge check.
write_merge() {
  if [ "$2" = null ]; then
    _mc=null
  else
    _mc="{\"oid\":\"$2\"}"
  fi
  printf '{"state":"%s","mergeCommit":%s}\n' "$1" "$_mc" > "$JSON" || exit 2
}

# make_fixture <dir> [squash extra line]: a bare origin at <dir>/origin.git seeded with main (file.txt and a
# .gitignore that ignores *.log), a root clone at <dir>/root on main, the branch agent/example-tw with one
# commit in the runner worktree at <dir>/root/.worktrees/example-tw (plan.md untracked there), the branch
# pushed to origin, and the squash commit pushed to origin main by a clone at <dir>/upstream. The squash
# holds the same file change as the branch plus the optional extra line. The root keeps its old origin/main
# until a fetch. Sets FX_ROOT, FX_WT, FX_ORIGIN, FX_H (branch tip) and FX_S (squash commit).
make_fixture() {
  _d=$1
  mkdir "$_d" || return 1
  git init -q -b main "$_d/seed" || return 1
  printf '%s\n' base > "$_d/seed/file.txt" || return 1
  printf '%s\n' '*.log' > "$_d/seed/.gitignore" || return 1
  git_c "$_d/seed" add -A || return 1
  git_c "$_d/seed" commit -q -m base || return 1
  git init -q --bare -b main "$_d/origin.git" || return 1
  git_c "$_d/seed" push -q "$_d/origin.git" main || return 1
  git clone -q "$_d/origin.git" "$_d/root" || return 1
  FX_ROOT=$_d/root
  FX_WT=$_d/root/.worktrees/$FX_PREFIX
  FX_ORIGIN=$_d/origin.git
  git_c "$FX_ROOT" worktree add -q -b "$FX_BRANCH" "$FX_WT" main || return 1
  printf '%s\n' feature >> "$FX_WT/file.txt" || return 1
  git_c "$FX_WT" commit -q -a -m feature || return 1
  FX_H=$(git -C "$FX_ROOT" rev-parse "$FX_BRANCH") || return 1
  git_c "$FX_ROOT" push -q origin "$FX_BRANCH" || return 1
  printf '%s\n' plan > "$FX_WT/plan.md" || return 1
  git clone -q "$_d/origin.git" "$_d/upstream" || return 1
  printf '%s\n' feature >> "$_d/upstream/file.txt" || return 1
  if [ -n "${2:-}" ]; then
    printf '%s\n' "$2" >> "$_d/upstream/file.txt" || return 1
  fi
  git_c "$_d/upstream" commit -q -a -m "squash feature" || return 1
  git_c "$_d/upstream" push -q origin main || return 1
  FX_S=$(git -C "$_d/upstream" rev-parse HEAD) || return 1
}

# make_merge <upstream dir> <side count 1|2>: one side commit per count, each on a branch from the base commit
# (the squash's parent) that adds its own file, then one --no-ff merge of those branches into main. The merge has
# the squash as its first parent, so it has count + 1 parents. It is pushed to origin main. Sets FX_M (merge sha).
make_merge() {
  _mu=$1
  _mn=$2
  _mi=1
  set --
  while [ "$_mi" -le "$_mn" ]; do
    git_c "$_mu" checkout -q -b "side$_mi" "$FX_S^" || return 1
    printf '%s\n' "side$_mi" > "$_mu/side$_mi.txt" || return 1
    git_c "$_mu" add "side$_mi.txt" || return 1
    git_c "$_mu" commit -q -m "side $_mi" || return 1
    git_c "$_mu" checkout -q main || return 1
    set -- "$@" "side$_mi"
    _mi=$((_mi + 1))
  done
  git_c "$_mu" merge -q --no-ff -m merge "$@" || return 1
  git_c "$_mu" push -q origin main || return 1
  FX_M=$(git -C "$_mu" rev-parse HEAD) || return 1
}

# shift_body <line 10 text>: the 13-line file used by the shift fixture. Its lines are digits, so git adds no
# section text to the hunk headers; the changed line is line 10, so each hunk starts 3 lines above it.
shift_body() {
  printf '%s\n' 1 2 3 4 5 6 7 8 9 "$1" 11 12 13
}

# make_shift_fixture <dir>: as make_fixture with no extra line, but the file has 13 lines and the branch changes
# line 10. The upstream commit before the squash adds two lines at the top, so the squash's hunk starts at line 9
# while the branch's starts at line 7: the patches differ only in the start numbers. Sets FX_ROOT, FX_WT,
# FX_ORIGIN, FX_H (branch tip) and FX_S (squash commit).
make_shift_fixture() {
  _d=$1
  mkdir "$_d" || return 1
  git init -q -b main "$_d/seed" || return 1
  shift_body 10 > "$_d/seed/file.txt" || return 1
  printf '%s\n' '*.log' > "$_d/seed/.gitignore" || return 1
  git_c "$_d/seed" add -A || return 1
  git_c "$_d/seed" commit -q -m base || return 1
  git init -q --bare -b main "$_d/origin.git" || return 1
  git_c "$_d/seed" push -q "$_d/origin.git" main || return 1
  git clone -q "$_d/origin.git" "$_d/root" || return 1
  FX_ROOT=$_d/root
  FX_WT=$_d/root/.worktrees/$FX_PREFIX
  FX_ORIGIN=$_d/origin.git
  git_c "$FX_ROOT" worktree add -q -b "$FX_BRANCH" "$FX_WT" main || return 1
  shift_body "10 changed" > "$FX_WT/file.txt" || return 1
  git_c "$FX_WT" commit -q -a -m feature || return 1
  FX_H=$(git -C "$FX_ROOT" rev-parse "$FX_BRANCH") || return 1
  git_c "$FX_ROOT" push -q origin "$FX_BRANCH" || return 1
  printf '%s\n' plan > "$FX_WT/plan.md" || return 1
  git clone -q "$_d/origin.git" "$_d/upstream" || return 1
  { printf '%s\n' 100 200; shift_body 10; } > "$_d/upstream/file.txt" || return 1
  git_c "$_d/upstream" commit -q -a -m "upstream lines" || return 1
  { printf '%s\n' 100 200; shift_body "10 changed"; } > "$_d/upstream/file.txt" || return 1
  git_c "$_d/upstream" commit -q -a -m "squash feature" || return 1
  git_c "$_d/upstream" push -q origin main || return 1
  FX_S=$(git -C "$_d/upstream" rev-parse HEAD) || return 1
}

# block_body <block 1 line 10> <block 2 line 10>: the 26-line file used by the block fixtures. It is two copies of the
# 13-line shift_body text, so line 10 is the changed line of the first block and line 23 of the second. Each block
# has the same lines, so a change in one block gives the same hunk body as a change in the other, and the hunk
# start numbers differ (7 and 20 with 3 lines of context).
block_body() {
  printf '%s\n' 1 2 3 4 5 6 7 8 9 "$1" 11 12 13 1 2 3 4 5 6 7 8 9 "$2" 11 12 13
}

# make_block_fixture <dir> <squash parent line 10 of block 1> <squash line 10 of block 2>: as make_fixture, with the
# block_body file. The base has "10" in both blocks. The branch changes block 1 line 10 to "10 changed". The
# upstream commit before the squash (empty when the parent line is "10") sets block 1 line 10 to the parent value,
# then the squash sets block 2 line 10 to the squash value. Sets FX_ROOT, FX_WT, FX_ORIGIN, FX_H (branch tip) and
# FX_S (squash commit).
make_block_fixture() {
  _d=$1
  mkdir "$_d" || return 1
  git init -q -b main "$_d/seed" || return 1
  block_body 10 10 > "$_d/seed/file.txt" || return 1
  printf '%s\n' '*.log' > "$_d/seed/.gitignore" || return 1
  git_c "$_d/seed" add -A || return 1
  git_c "$_d/seed" commit -q -m base || return 1
  git init -q --bare -b main "$_d/origin.git" || return 1
  git_c "$_d/seed" push -q "$_d/origin.git" main || return 1
  git clone -q "$_d/origin.git" "$_d/root" || return 1
  FX_ROOT=$_d/root
  FX_WT=$_d/root/.worktrees/$FX_PREFIX
  FX_ORIGIN=$_d/origin.git
  git_c "$FX_ROOT" worktree add -q -b "$FX_BRANCH" "$FX_WT" main || return 1
  block_body "10 changed" 10 > "$FX_WT/file.txt" || return 1
  git_c "$FX_WT" commit -q -a -m feature || return 1
  FX_H=$(git -C "$FX_ROOT" rev-parse "$FX_BRANCH") || return 1
  git_c "$FX_ROOT" push -q origin "$FX_BRANCH" || return 1
  printf '%s\n' plan > "$FX_WT/plan.md" || return 1
  git clone -q "$_d/origin.git" "$_d/upstream" || return 1
  block_body "$2" 10 > "$_d/upstream/file.txt" || return 1
  git_c "$_d/upstream" commit -q --allow-empty -a -m "upstream lines" || return 1
  block_body "$2" "$3" > "$_d/upstream/file.txt" || return 1
  git_c "$_d/upstream" commit -q -a -m "squash feature" || return 1
  git_c "$_d/upstream" push -q origin main || return 1
  FX_S=$(git -C "$_d/upstream" rev-parse HEAD) || return 1
}

# make_binary_fixture <dir>: as make_fixture, with the file bin.dat in place of file.txt. The branch adds bin.dat
# with the bytes "A", NUL, "one"; the squash commit adds bin.dat with "A", NUL, "two". Without --binary each diff
# prints only a "Binary files ... differ" line, so the two patches are equal; with --binary the bytes differ.
# Sets FX_ROOT, FX_WT, FX_ORIGIN, FX_H (branch tip) and FX_S (squash commit).
make_binary_fixture() {
  _d=$1
  mkdir "$_d" || return 1
  git init -q -b main "$_d/seed" || return 1
  printf '%s\n' base > "$_d/seed/file.txt" || return 1
  printf '%s\n' '*.log' > "$_d/seed/.gitignore" || return 1
  git_c "$_d/seed" add -A || return 1
  git_c "$_d/seed" commit -q -m base || return 1
  git init -q --bare -b main "$_d/origin.git" || return 1
  git_c "$_d/seed" push -q "$_d/origin.git" main || return 1
  git clone -q "$_d/origin.git" "$_d/root" || return 1
  FX_ROOT=$_d/root
  FX_WT=$_d/root/.worktrees/$FX_PREFIX
  FX_ORIGIN=$_d/origin.git
  git_c "$FX_ROOT" worktree add -q -b "$FX_BRANCH" "$FX_WT" main || return 1
  printf 'A\000one\n' > "$FX_WT/bin.dat" || return 1
  git_c "$FX_WT" add bin.dat || return 1
  git_c "$FX_WT" commit -q -m feature || return 1
  FX_H=$(git -C "$FX_ROOT" rev-parse "$FX_BRANCH") || return 1
  git_c "$FX_ROOT" push -q origin "$FX_BRANCH" || return 1
  printf '%s\n' plan > "$FX_WT/plan.md" || return 1
  git clone -q "$_d/origin.git" "$_d/upstream" || return 1
  printf 'A\000two\n' > "$_d/upstream/bin.dat" || return 1
  git_c "$_d/upstream" add bin.dat || return 1
  git_c "$_d/upstream" commit -q -m "squash feature" || return 1
  git_c "$_d/upstream" push -q origin main || return 1
  FX_S=$(git -C "$_d/upstream" rev-parse HEAD) || return 1
}

# make_textconv_fixture <dir>: as make_fixture, with the file file.txt in place of the seed file. The seed has a
# .gitattributes that sends file.txt to the eqtc diff driver, and the root's repository config sets that driver's
# textconv to a sed that prints "same" for every line. The branch sets file.txt to "branch" and the squash commit
# sets it to "squash", so the textconv of both sides is the same text while the contents differ. Sets FX_ROOT,
# FX_WT, FX_ORIGIN, FX_H (branch tip) and FX_S (squash commit).
make_textconv_fixture() {
  _d=$1
  mkdir "$_d" || return 1
  git init -q -b main "$_d/seed" || return 1
  printf '%s\n' base > "$_d/seed/file.txt" || return 1
  printf '%s\n' '*.log' > "$_d/seed/.gitignore" || return 1
  printf '%s\n' 'file.txt diff=eqtc' > "$_d/seed/.gitattributes" || return 1
  git_c "$_d/seed" add -A || return 1
  git_c "$_d/seed" commit -q -m base || return 1
  git init -q --bare -b main "$_d/origin.git" || return 1
  git_c "$_d/seed" push -q "$_d/origin.git" main || return 1
  git clone -q "$_d/origin.git" "$_d/root" || return 1
  git_c "$_d/root" config diff.eqtc.textconv 'sed "s/.*/same/"' || return 1
  FX_ROOT=$_d/root
  FX_WT=$_d/root/.worktrees/$FX_PREFIX
  FX_ORIGIN=$_d/origin.git
  git_c "$FX_ROOT" worktree add -q -b "$FX_BRANCH" "$FX_WT" main || return 1
  printf '%s\n' branch > "$FX_WT/file.txt" || return 1
  git_c "$FX_WT" add file.txt || return 1
  git_c "$FX_WT" commit -q -m feature || return 1
  FX_H=$(git -C "$FX_ROOT" rev-parse "$FX_BRANCH") || return 1
  git_c "$FX_ROOT" push -q origin "$FX_BRANCH" || return 1
  printf '%s\n' plan > "$FX_WT/plan.md" || return 1
  git clone -q "$_d/origin.git" "$_d/upstream" || return 1
  printf '%s\n' squash > "$_d/upstream/file.txt" || return 1
  git_c "$_d/upstream" add file.txt || return 1
  git_c "$_d/upstream" commit -q -m "squash feature" || return 1
  git_c "$_d/upstream" push -q origin main || return 1
  FX_S=$(git -C "$_d/upstream" rev-parse HEAD) || return 1
}

# make_submodule_fixture <dir>: as make_fixture, with a .gitmodules in the seed that sets ignore = all for the
# submodule sub. The branch adds the gitlink sub at 1111...1111 and the squash commit adds it at 2222...2222; no
# submodule checkout exists. Sets FX_ROOT, FX_WT, FX_ORIGIN, FX_H (branch tip) and FX_S (squash commit).
make_submodule_fixture() {
  _d=$1
  mkdir "$_d" || return 1
  git init -q -b main "$_d/seed" || return 1
  printf '%s\n' base > "$_d/seed/file.txt" || return 1
  printf '%s\n' '*.log' > "$_d/seed/.gitignore" || return 1
  printf '[submodule "sub"]\n\tpath = sub\n\turl = ../nowhere\n\tignore = all\n' > "$_d/seed/.gitmodules" || return 1
  git_c "$_d/seed" add -A || return 1
  git_c "$_d/seed" commit -q -m base || return 1
  git init -q --bare -b main "$_d/origin.git" || return 1
  git_c "$_d/seed" push -q "$_d/origin.git" main || return 1
  git clone -q "$_d/origin.git" "$_d/root" || return 1
  FX_ROOT=$_d/root
  FX_WT=$_d/root/.worktrees/$FX_PREFIX
  FX_ORIGIN=$_d/origin.git
  git_c "$FX_ROOT" worktree add -q -b "$FX_BRANCH" "$FX_WT" main || return 1
  git_c "$FX_WT" update-index --add --cacheinfo 160000,1111111111111111111111111111111111111111,sub || return 1
  git_c "$FX_WT" commit -q -m feature || return 1
  FX_H=$(git -C "$FX_ROOT" rev-parse "$FX_BRANCH") || return 1
  git_c "$FX_ROOT" push -q origin "$FX_BRANCH" || return 1
  printf '%s\n' plan > "$FX_WT/plan.md" || return 1
  git clone -q "$_d/origin.git" "$_d/upstream" || return 1
  git_c "$_d/upstream" update-index --add --cacheinfo 160000,2222222222222222222222222222222222222222,sub || return 1
  git_c "$_d/upstream" commit -q -m "squash feature" || return 1
  git_c "$_d/upstream" push -q origin main || return 1
  FX_S=$(git -C "$_d/upstream" rev-parse HEAD) || return 1
}

# list_objects <file>: the sorted path names of every file under the repository's object directory, written to
# <file>. Names only, so a file rewritten in place with the same name is not a change.
list_objects() {
  find "$FX_ROOT/.git/objects" -type f > "$1.raw" || return 1
  LC_ALL=C sort "$1.raw" > "$1" || return 1
}

# write_issue <number> <state>: the gh issue view document for the state read (issue-<number>.json).
write_issue() {
  printf '{"state":"%s"}\n' "$2" > "$TEST_TMP/issue-$1.json" || exit 2
}

# write_epic <number> <body line>...: the gh issue view document for the body read (epic-<number>.json), with
# the lines joined by newlines as the body string.
write_epic() {
  _we=$1
  shift
  printf '%s\n' "$@" | jq -Rs '{body: .}' > "$TEST_TMP/epic-$_we.json" || exit 2
}

# write_runs <JSON array>: the gh run list document for the flaky read (runs.json).
write_runs() {
  printf '%s\n' "$1" > "$TEST_TMP/runs.json" || exit 2
}

# gh_reset: the gh reads of a fresh case: issue 427 CLOSED, no runs, no epic document, and no failure or bad
# markers. A case that needs another read value writes it after new_case.
gh_reset() {
  write_issue 427 CLOSED
  write_runs '[]'
  rm -f "$TEST_TMP"/fail-* "$TEST_TMP"/bad-* "$TEST_TMP"/epic-*.json || exit 2
}

# new_case <name> [squash extra line]: a fresh fixture under TEST_TMP/<name>. Sets S7, the short squash sha.
new_case() {
  make_fixture "$TEST_TMP/$1" "${2:-}" || exit 2
  S7=$(short7 "$FX_S") || exit 2
  write_merge MERGED "$FX_S" || exit 2
  gh_reset
}

# make_local_commit: one commit on the runner branch that is not pushed, so the local tip differs from origin.
make_local_commit() {
  printf '%s\n' 'local only' >> "$FX_WT/file.txt" || return 1
  git_c "$FX_WT" commit -q -a -m 'local only' || return 1
}

# add_child <path>: a detached child worktree at main with plan.md untracked.
add_child() {
  git_c "$FX_ROOT" worktree add -q --detach "$1" main || return 1
  printf '%s\n' plan > "$1/plan.md" || return 1
}

# add_reconcile: the reconcile worktree at the origin branch tip with plan.md untracked.
add_reconcile() {
  git_c "$FX_ROOT" worktree add -q --detach "$FX_ROOT/.worktrees/$FX_RECON" "origin/$FX_BRANCH" || return 1
  printf '%s\n' plan > "$FX_ROOT/.worktrees/$FX_RECON/plan.md" || return 1
}

# run_close [args]: run the script with the arguments and no stdin. Sets RC, leaves stdout in
# $TEST_TMP/out and stderr in $TEST_TMP/err.
run_close() {
  sh "$SCRIPT" "$@" >"$TEST_TMP/out" 2>"$TEST_TMP/err" </dev/null
  RC=$?
}

# std_run [extra args]: the standard options for PR 431 on the fixture plus the extra arguments.
std_run() {
  run_close -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" "$@"
}

# want <name> <line>...: write the expected stdout lines to $TEST_TMP/want-<name>.
want() {
  _wn=$1
  shift
  printf '%s\n' "$@" > "$TEST_TMP/want-$_wn" || exit 2
}

# want_green <name> <worktree line>...: the expected stdout when the merged, NOTE, ancestry and patch lines
# are all OK for the current fixture, followed by the given worktree lines.
want_green() {
  _gn=$1
  shift
  want "$_gn" "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" "$@"
}

# assert_case <name> <expected exit> <want name>: the exit code and the exact stdout lines.
assert_case() {
  assert_exit "$1 exit" "$2" "$RC"
  assert_file_eq "$1 lines" "$TEST_TMP/want-$3" "$TEST_TMP/out"
}

# usage_expect <label> <runner function> [args]: the runner exits 2, prints nothing on stdout and a usage
# message on stderr.
usage_expect() {
  _ul=$1
  _ur=$2
  shift 2
  "$_ur" "$@"
  assert_exit "$_ul exit" 2 "$RC"
  assert_empty "$_ul stdout" "$TEST_TMP/out"
  assert_nonempty "$_ul stderr" "$TEST_TMP/err"
  assert_grep "$_ul message" 'usage' "$TEST_TMP/err"
}

# usage_case <name> [args]: usage_expect for closeout-check.sh.
usage_case() {
  _un=$1
  shift
  usage_expect "usage-$_un" run_close "$@"
}

# snapshot <file>: the refs, the worktree list, the file list under .worktrees and the status of each worktree.
snapshot() {
  {
    git -C "$FX_ROOT" for-each-ref
    git -C "$FX_ROOT" worktree list --porcelain
    find "$FX_ROOT/.worktrees" -name .git -prune -o -print | sort
    for _sw in "$FX_ROOT"/.worktrees/*; do
      printf '%s\n' "$_sw"
      git -C "$_sw" status --short --ignored
    done
  } > "$1" || exit 2
}

# Case 1: all OK on the runner worktree alone. plan.md is the only untracked file and the patch is equal.
new_case all-ok
want_green all-ok "OK worktree: $FX_WT clean"
std_run
assert_case all-ok 0 all-ok

# Case 2: two child worktrees, each with plan.md untracked. Three worktree lines in path order.
new_case two-children
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-a" || exit 2
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-b" || exit 2
want_green two-children \
  "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_PREFIX-b clean"
std_run
assert_case two-children 0 two-children

# Case 3: the squash holds one extra line, so the patch differs. Only the patch line fails.
new_case patch-differs extra
want patch-differs "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case patch-differs 1 patch-differs

# Case 4: a modified tracked file in the runner worktree fails the worktree line with its status.
new_case dirty-tracked
printf '%s\n' more >> "$FX_WT/file.txt" || exit 2
want_green dirty-tracked "FAIL worktree: $FX_WT has  M file.txt, ?? plan.md"
std_run
assert_case dirty-tracked 1 dirty-tracked

# Case 5: an untracked file other than the plan file fails the worktree line.
new_case untracked-other
printf '%s\n' scratch > "$FX_WT/scratch.txt" || exit 2
want_green untracked-other "FAIL worktree: $FX_WT has ?? plan.md, ?? scratch.txt"
std_run
assert_case untracked-other 1 untracked-other

# Case 6: an ignored file (matched by the committed .gitignore) does not fail the worktree line.
new_case ignored-file
printf '%s\n' log > "$FX_WT/ignored.log" || exit 2
want_green ignored-file "OK worktree: $FX_WT clean"
std_run
assert_case ignored-file 0 ignored-file

# Case 7: a dirty child fails only its own line; the runner and the clean sibling stay OK.
new_case dirty-child
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-a" || exit 2
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-b" || exit 2
printf '%s\n' scratch > "$FX_ROOT/.worktrees/$FX_PREFIX-b/scratch.txt" || exit 2
want_green dirty-child \
  "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a clean" \
  "FAIL worktree: $FX_ROOT/.worktrees/$FX_PREFIX-b has ?? plan.md, ?? scratch.txt"
std_run
assert_case dirty-child 1 dirty-child

# Case 8: the runner worktree is removed while the local branch stays. The worktree line is OK absent.
new_case runner-absent
git_c "$FX_ROOT" worktree remove --force "$FX_WT" || exit 2
want_green runner-absent "OK worktree: $FX_WT absent"
std_run
assert_case runner-absent 0 runner-absent

# Case 9: the runner worktree and the local branch are both gone. The patch cannot find the branch tip.
new_case branch-tip-missing
git_c "$FX_ROOT" worktree remove --force "$FX_WT" || exit 2
git -C "$FX_ROOT" branch -q -D "$FX_BRANCH" || exit 2
want branch-tip-missing "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: branch tip not found" "OK worktree: $FX_WT absent"
std_run
assert_case branch-tip-missing 1 branch-tip-missing

# Case 10: state OPEN with a null merge commit. The state line wins; the others name the missing commit.
new_case state-open
write_merge OPEN null
want state-open "FAIL merged: state is OPEN" "$NOTE_FETCH" "FAIL ancestry: no merge commit" "FAIL parents: no merge commit" \
  "FAIL patch: no merge commit" "OK worktree: $FX_WT clean"
std_run
assert_case state-open 1 state-open

# Case 11: state MERGED with a null merge commit fails the merged line with no merge commit.
new_case merged-null
write_merge MERGED null
want merged-null "FAIL merged: no merge commit" "$NOTE_FETCH" "FAIL ancestry: no merge commit" "FAIL parents: no merge commit" \
  "FAIL patch: no merge commit" "OK worktree: $FX_WT clean"
std_run
assert_case merged-null 1 merged-null

# Case 12: the gh stub exits non-zero. The merged line says gh failed; the rest follow from no merge commit.
new_case gh-exit
write_merge MERGED "$FX_S"
want gh-exit "FAIL merged: gh failed" "$NOTE_FETCH" "FAIL ancestry: no merge commit" "FAIL parents: no merge commit" \
  "FAIL patch: no merge commit" "OK worktree: $FX_WT clean"
export STUB_EXIT=1
std_run
unset STUB_EXIT
assert_case gh-exit 1 gh-exit

# Case 13: the gh stub prints invalid JSON. The same lines as the non-zero exit.
new_case gh-invalid-json
printf '%s\n' 'not json at all' > "$TEST_TMP/bad.json" || exit 2
want gh-invalid-json "FAIL merged: gh failed" "$NOTE_FETCH" "FAIL ancestry: no merge commit" "FAIL parents: no merge commit" \
  "FAIL patch: no merge commit" "OK worktree: $FX_WT clean"
export STUB_JSON="$TEST_TMP/bad.json"
std_run
export STUB_JSON="$JSON"
assert_case gh-invalid-json 1 gh-invalid-json

# Case 14: the merge commit is not in origin/main (here the branch tip, which origin has only on its branch).
new_case not-in-origin
write_merge MERGED "$FX_H"
H7=$(short7 "$FX_H") || exit 2
want not-in-origin "OK merged: $FX_H" "$NOTE_FETCH" "FAIL ancestry: $H7 is not in origin/main" \
  "OK parents: $H7 has 1 parent" "$PATCH_OK" "OK worktree: $FX_WT clean"
std_run
assert_case not-in-origin 1 not-in-origin

# Case 15: the origin path is removed, so the main fetch and the branch probe both fail. The NOTE names only the main
# fetch, since the branch fetch never ran. Ancestry and patch both say fetch failed.
new_case fetch-fails
write_merge MERGED "$FX_S"
rm -rf "$FX_ORIGIN" || exit 2
want fetch-fails "OK merged: $FX_S" "NOTE fetch: ran git fetch origin main" "FAIL ancestry: fetch failed" \
  "FAIL parents: cannot read the parent count of $S7; stop card for the owner." \
  "FAIL patch: fetch failed" "OK worktree: $FX_WT clean"
std_run
assert_case fetch-fails 1 fetch-fails

# Case 16: the local branch tip has an unpushed commit and no -x. The patch uses the local tip and differs.
new_case local-tip-no-x
make_local_commit || exit 2
want local-tip-no-x "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case local-tip-no-x 1 local-tip-no-x

# Case 17: -x with an unpushed local commit and a reconcile worktree with a child. The patch uses origin's
# branch tip, not the unpushed local tip, so it is OK; all three worktree lines are clean.
new_case x-all-ok
make_local_commit || exit 2
add_reconcile || exit 2
add_child "$FX_ROOT/.worktrees/$FX_RECON-c" || exit 2
want_green x-all-ok \
  "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_RECON clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_RECON-c clean"
std_run -x "$FX_RECON"
assert_case x-all-ok 0 x-all-ok

# Case 18: -x with a dirty reconcile worktree fails that worktree line only.
new_case x-dirty
make_local_commit || exit 2
add_reconcile || exit 2
printf '%s\n' scratch > "$FX_ROOT/.worktrees/$FX_RECON/scratch.txt" || exit 2
want_green x-dirty \
  "OK worktree: $FX_WT clean" \
  "FAIL worktree: $FX_ROOT/.worktrees/$FX_RECON has ?? plan.md, ?? scratch.txt"
std_run -x "$FX_RECON"
assert_case x-dirty 1 x-dirty

# Case 19: -x with no reconcile worktree. The reconcile path line is OK absent.
new_case x-absent
make_local_commit || exit 2
want_green x-absent "OK worktree: $FX_WT clean" "OK worktree: $FX_ROOT/.worktrees/$FX_RECON absent"
std_run -x "$FX_RECON"
assert_case x-absent 0 x-absent

# Case 20: -P notes.md with notes.md untracked and no plan.md. The worktree is clean.
new_case plan-name-ok
rm -f "$FX_WT/plan.md" || exit 2
printf '%s\n' notes > "$FX_WT/notes.md" || exit 2
want_green plan-name-ok "OK worktree: $FX_WT clean"
std_run -P notes.md
assert_case plan-name-ok 0 plan-name-ok

# Case 21: -P notes.md with plan.md untracked and no notes.md. plan.md is now an unexpected file.
new_case plan-name-fail
want_green plan-name-fail "FAIL worktree: $FX_WT has ?? plan.md"
std_run -P notes.md
assert_case plan-name-fail 1 plan-name-fail

# Case 22: the default plan file is absent, so the worktree status is empty. Nothing is unexpected: OK clean.
new_case no-plan-file
rm -f "$FX_WT/plan.md" || exit 2
want_green no-plan-file "OK worktree: $FX_WT clean"
std_run
assert_case no-plan-file 0 no-plan-file

# Case 23: a run leaves the repositories unchanged. The fetch is a no-op here (the root fetched first),
# so the refs, the worktree list, the worktree files and the worktree status must match before and after.
new_case unchanged
git -C "$FX_ROOT" fetch -q origin || exit 2
want_green unchanged "OK worktree: $FX_WT clean"
snapshot "$TEST_TMP/before" || exit 2
std_run
assert_case unchanged 0 unchanged
snapshot "$TEST_TMP/after" || exit 2
assert_file_eq "unchanged repositories" "$TEST_TMP/before" "$TEST_TMP/after"

# Cases 24-31: usage errors. Each missing required option, an unknown option and an option with no value.
new_case usage
usage_case missing-r -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX"
usage_case missing-n -r "$FX_ROOT" -b "$FX_BRANCH" -p "$FX_PREFIX"
usage_case missing-b -r "$FX_ROOT" -n 431 -p "$FX_PREFIX"
usage_case missing-p -r "$FX_ROOT" -n 431 -b "$FX_BRANCH"
usage_case unknown-option -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -z
usage_case value-r -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -r
usage_case value-x -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -x
usage_case value-P -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -P

# Case 32: origin/main has a second commit (later main) after the squash S. The runner merges S into its branch,
# so the branch tip H holds S and merge-base(origin/main, H) is S, while merge-base(S^, H) is S^. The squash and
# the branch diff from S^ are equal, so the patch is OK. A base taken from origin/main gives an empty diff and
# FAIL. The ancestry check is OK because S is a proper ancestor of origin/main.
new_case later-main
git_c "$FX_ROOT" fetch -q origin main || exit 2
git_c "$FX_WT" merge -q --no-edit "$FX_S" || exit 2
git_c "$FX_ROOT" push -q origin "$FX_BRANCH" || exit 2
printf '%s\n' later > "$TEST_TMP/later-main/upstream/other.txt" || exit 2
git_c "$TEST_TMP/later-main/upstream" add other.txt || exit 2
git_c "$TEST_TMP/later-main/upstream" commit -q -m "later main" || exit 2
git_c "$TEST_TMP/later-main/upstream" push -q origin main || exit 2
want_green later-main "OK worktree: $FX_WT clean"
std_run
assert_case later-main 0 later-main

# Case 33: the host deleted the branch on origin, the local branch and the runner worktree remain. The branch is
# not fetched, the NOTE says so, and the local tip still matches the squash, so every line is OK.
new_case origin-gone-local-kept
git -C "$FX_ORIGIN" update-ref -d "refs/heads/$FX_BRANCH" || exit 2
want origin-gone-local-kept "OK merged: $FX_S" "$NOTE_GONE" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "$PATCH_OK" "OK worktree: $FX_WT clean"
std_run
assert_case origin-gone-local-kept 0 origin-gone-local-kept

# Case 34: the branch is gone from origin and the local branch (with its runner worktree) is gone too. No tip exists,
# so the patch line says branch tip not found; ancestry is still OK.
new_case origin-gone-local-gone
git -C "$FX_ORIGIN" update-ref -d "refs/heads/$FX_BRANCH" || exit 2
git_c "$FX_ROOT" worktree remove --force "$FX_WT" || exit 2
git_c "$FX_ROOT" branch -q -D "$FX_BRANCH" || exit 2
want origin-gone-local-gone "OK merged: $FX_S" "$NOTE_GONE" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: branch tip not found" "OK worktree: $FX_WT absent"
std_run
assert_case origin-gone-local-gone 1 origin-gone-local-gone

# Case 35: the branch is gone from origin and -x is given, so the patch tip is origin/<branch>. The stale
# remote-tracking ref is removed here, as a prune would remove it, so the tip is not found; ancestry is OK.
new_case origin-gone-x
git -C "$FX_ORIGIN" update-ref -d "refs/heads/$FX_BRANCH" || exit 2
git_c "$FX_ROOT" update-ref -d "refs/remotes/origin/$FX_BRANCH" || exit 2
want origin-gone-x "OK merged: $FX_S" "$NOTE_GONE" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: branch tip not found" "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_RECON absent"
std_run -x "$FX_RECON"
assert_case origin-gone-x 1 origin-gone-x

# Case 36: origin still has the branch, but its main ref is gone, so the main fetch fails while the branch probe
# succeeds. The fetch failure is reported as before: ancestry and patch both say fetch failed.
new_case main-gone-on-origin
git -C "$FX_ORIGIN" update-ref -d refs/heads/main || exit 2
want main-gone-on-origin "OK merged: $FX_S" "$NOTE_FETCH" "FAIL ancestry: fetch failed" \
  "FAIL parents: cannot read the parent count of $S7; stop card for the owner." \
  "FAIL patch: fetch failed" "OK worktree: $FX_WT clean"
std_run
assert_case main-gone-on-origin 1 main-gone-on-origin

# Case 37: the branch was pushed to origin after the root clone, so the root has no origin/<branch> ref (simulated
# by deleting it). With -x the patch tip is origin/<branch>, so the branch fetch is needed; it succeeds and every
# line is OK.
new_case branch-fetch-needed
git_c "$FX_ROOT" update-ref -d "refs/remotes/origin/$FX_BRANCH" || exit 2
want branch-fetch-needed "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean" "OK worktree: $FX_ROOT/.worktrees/$FX_RECON absent"
std_run -x "$FX_RECON"
assert_case branch-fetch-needed 0 branch-fetch-needed

# Case 38: origin lists the branch, but its tip commit object is missing from origin, so the branch fetch fails
# while the probe says the branch is present. The tip is a new commit pushed from a clone (the root never has it)
# and its loose object is then removed from the bare origin. Ancestry and patch both say fetch failed.
new_case branch-fetch-fails
git clone -q "$FX_ORIGIN" "$TEST_TMP/branch-fetch-fails-up" || exit 2
git_c "$TEST_TMP/branch-fetch-fails-up" checkout -q -b "$FX_BRANCH" "origin/$FX_BRANCH" || exit 2
printf '%s\n' later >> "$TEST_TMP/branch-fetch-fails-up/file.txt" || exit 2
git_c "$TEST_TMP/branch-fetch-fails-up" commit -q -a -m later || exit 2
git_c "$TEST_TMP/branch-fetch-fails-up" push -q origin "HEAD:refs/heads/$FX_BRANCH" || exit 2
_bf_sha=$(git -C "$TEST_TMP/branch-fetch-fails-up" rev-parse HEAD) || exit 2
_bf_obj="$FX_ORIGIN/objects/$(printf '%s\n' "$_bf_sha" | sed 's/^\(..\)/\1\//')"
[ -f "$_bf_obj" ] || exit 2
rm "$_bf_obj" || exit 2
want branch-fetch-fails "OK merged: $FX_S" "$NOTE_FETCH" "FAIL ancestry: fetch failed" \
  "OK parents: $S7 has 1 parent" "FAIL patch: fetch failed" "OK worktree: $FX_WT clean"
std_run
assert_case branch-fetch-fails 1 branch-fetch-fails

# Case 39: origin has a branch y/<branch> and no branch <branch>, and the local branch is present with an equal
# patch. The probe must match the exact ref, so the branch is not on origin: the NOTE says so and every line is OK.
new_case origin-prefixed-branch
git -C "$FX_ORIGIN" update-ref "refs/heads/y/$FX_BRANCH" "$FX_H" || exit 2
git -C "$FX_ORIGIN" update-ref -d "refs/heads/$FX_BRANCH" || exit 2
want origin-prefixed-branch "OK merged: $FX_S" "$NOTE_GONE" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean"
std_run
assert_case origin-prefixed-branch 0 origin-prefixed-branch

# Case 40: -r with a trailing slash. The children are found and checked as with no slash, so the dirty child fails
# its own line with the normalized path (no double slash) and the runner line stays OK.
new_case check-root-slash
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-a" || exit 2
printf '%s\n' more >> "$FX_ROOT/.worktrees/$FX_PREFIX-a/file.txt" || exit 2
want check-root-slash "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean" "FAIL worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a has  M file.txt, ?? plan.md"
run_close -r "$FX_ROOT/" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX"
assert_case check-root-slash 1 check-root-slash

# Case 41: a relative -r is a usage error (exit 2, usage on stderr, nothing on stdout).
usage_case relative-root -r root -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX"

# Case 42: the ls-remote probe exits 128. A git wrapper first on PATH fails only ls-remote; the main fetch still runs.
# The NOTE names only the main fetch, the branch is not fetched, so ancestry and patch say fetch failed (exit 1).
new_case probe-fails
mkdir "$TEST_TMP/probe-bin" || exit 2
_rg=$(command -v git) || exit 2
# The real git path reaches the wrapper through CLOSEOUT_TEST_REAL_GIT in the environment, not in the wrapper text,
# so a path with spaces or quotes needs no quoting in the generated file.
# shellcheck disable=SC2016 # the single-quoted lines are wrapper source text; their $ expand when the wrapper runs.
printf '%s\n' '#!/bin/sh' 'for _a in "$@"; do' '  if [ "$_a" = ls-remote ]; then exit 128; fi' 'done' \
  'exec "$CLOSEOUT_TEST_REAL_GIT" "$@"' > "$TEST_TMP/probe-bin/git" || exit 2
chmod +x "$TEST_TMP/probe-bin/git" || exit 2
want probe-fails "OK merged: $FX_S" "NOTE fetch: ran git fetch origin main" "FAIL ancestry: fetch failed" \
  "OK parents: $S7 has 1 parent" "FAIL patch: fetch failed" "OK worktree: $FX_WT clean"
CLOSEOUT_TEST_REAL_GIT=$_rg PATH="$TEST_TMP/probe-bin:$PATH" sh "$SCRIPT" -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" \
  >"$TEST_TMP/out" 2>"$TEST_TMP/err" </dev/null
RC=$?
assert_case probe-fails 1 probe-fails

# Case 43: a --no-ff merge commit with two parents (the squash and one side commit) is the PR's merge commit. The
# parents line fails with the count and the stop card; the other lines read the merge commit as before.
new_case two-parents
make_merge "$TEST_TMP/two-parents/upstream" 1 || exit 2
write_merge MERGED "$FX_M" || exit 2
M7=$(short7 "$FX_M") || exit 2
want two-parents "OK merged: $FX_M" "$NOTE_FETCH" "OK ancestry: $M7 is in origin/main" \
  "FAIL parents: $M7 has 2 parents; stop card for the owner." "FAIL patch: squash differs from branch diff" \
  "OK worktree: $FX_WT clean"
std_run
assert_case two-parents 1 two-parents

# Case 44: an octopus merge commit with three parents (the squash and two side commits) fails the parents line.
new_case three-parents
make_merge "$TEST_TMP/three-parents/upstream" 2 || exit 2
write_merge MERGED "$FX_M" || exit 2
M7=$(short7 "$FX_M") || exit 2
want three-parents "OK merged: $FX_M" "$NOTE_FETCH" "OK ancestry: $M7 is in origin/main" \
  "FAIL parents: $M7 has 3 parents; stop card for the owner." "FAIL patch: squash differs from branch diff" \
  "OK worktree: $FX_WT clean"
std_run
assert_case three-parents 1 three-parents

# Case 45: the merge sha is not an object in the repository (a bogus sha), so the parent count cannot be read. The
# ancestry and patch lines also fail; the parents line says the count is unreadable.
new_case unreadable-merge
write_merge MERGED 0123456789abcdef0123456789abcdef01234567
want unreadable-merge "OK merged: 0123456789abcdef0123456789abcdef01234567" "$NOTE_FETCH" \
  "FAIL ancestry: 0123456 is not in origin/main" \
  "FAIL parents: cannot read the parent count of 0123456; stop card for the owner." \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case unreadable-merge 1 unreadable-merge

# Case 46: the merge sha is the root commit of origin/main, which has no parent field, so the parent count cannot be
# read. The root commit is in origin/main, so ancestry is OK; the patch has no first parent and fails.
new_case root-commit
_rc=$(git -C "$FX_ROOT" rev-list --max-parents=0 -n 1 refs/remotes/origin/main) || exit 2
_rs=$(short7 "$_rc") || exit 2
write_merge MERGED "$_rc" || exit 2
want root-commit "OK merged: $_rc" "$NOTE_FETCH" "OK ancestry: $_rs is in origin/main" \
  "FAIL parents: cannot read the parent count of $_rs; stop card for the owner." \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case root-commit 1 root-commit

# Case 47: -x and -P together on a clean two-worktree layout. The parents line for the one-parent squash prints
# between the ancestry line and the patch line; the reconcile worktree holds notes.md untracked, not plan.md.
new_case x-plan-parents
rm -f "$FX_WT/plan.md" || exit 2
printf '%s\n' notes > "$FX_WT/notes.md" || exit 2
add_reconcile || exit 2
rm -f "$FX_ROOT/.worktrees/$FX_RECON/plan.md" || exit 2
printf '%s\n' notes > "$FX_ROOT/.worktrees/$FX_RECON/notes.md" || exit 2
want x-plan-parents "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" \
  "OK parents: $S7 has 1 parent" "$PATCH_OK" "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_RECON clean"
std_run -x "$FX_RECON" -P notes.md
assert_case x-plan-parents 0 x-plan-parents

# Case shift-note: the branch hunk is @@ -7,7 +7,7 @@ and the squash hunk is @@ -9,7 +9,7 @@ (same body, the
# squash parent has two more lines above). The merge of the branch tip onto the squash parent gives the squash
# tree, so the patch passes and the NOTE patch line is printed directly before the OK patch line.
make_shift_fixture "$TEST_TMP/shift-note" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
want shift-note "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "NOTE patch: the patches differed only in hunk-header line numbers; merging the branch tip onto the squash parent gave the squash tree" \
  "$PATCH_OK" "OK worktree: $FX_WT clean"
std_run
assert_case shift-note 0 shift-note

# Case merge-differs: the branch changes block 1 line 10 and the squash changes block 2 line 10 of the same
# block_body file, with the squash parent equal to the base. The two patches are equal after the hunk start numbers
# are removed (@@ -7 against @@ -20), so the normalized comparison passes. Merging the branch tip onto the squash
# parent succeeds, but its tree changes block 1, not block 2, so it is not the squash tree. The patch fails with
# no NOTE patch line.
make_block_fixture "$TEST_TMP/merge-differs" 10 "10 changed" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
want merge-differs "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case merge-differs 1 merge-differs

# Case merge-conflict: the squash parent sets block 1 line 10 to "10 parent", which the branch also changes (to
# "10 changed"), so merging the branch tip onto the squash parent conflicts. The squash changes block 2 line 10 to
# "10 changed". The two patches are equal after the hunk start numbers are removed, so the normalized comparison
# passes, but the merge conflicts and the patch fails with no NOTE patch line.
make_block_fixture "$TEST_TMP/merge-conflict" "10 parent" "10 changed" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
want merge-conflict "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
# The run writes no object into the repository. The conflicting merge-tree call is the one that would write objects,
# so the object file names under the repository are compared before and after the run. The fixture fetches first:
# the check's own fetch writes the upstream objects into the repository, so after this fetch it writes none.
git_c "$FX_ROOT" fetch -q origin main || exit 2
git_c "$FX_ROOT" fetch -q origin "$FX_BRANCH" || exit 2
list_objects "$TEST_TMP/objects-before" || exit 2
assert_nonempty "merge-conflict lists the object names" "$TEST_TMP/objects-before"
std_run
list_objects "$TEST_TMP/objects-after" || exit 2
assert_case merge-conflict 1 merge-conflict
assert_file_eq "merge-conflict writes no object name" "$TEST_TMP/objects-before" "$TEST_TMP/objects-after"

# Case shim-no-merge-tree: a git without merge-tree --write-tree (older than 2.38) fails closed. A git wrapper first on
# PATH exits 128 for merge-tree only, printing `fatal: unknown rev --write-tree` to stderr as git 2.37 does: there
# merge-tree treats --write-tree as a revision and dies with exit 128. So the merge check fails and the patch
# line fails and names git 2.38 or later, with no NOTE patch line. The same fixture without the wrapper passes
# with the NOTE line, which shows the wrapper is the cause.
make_shift_fixture "$TEST_TMP/shim-no-merge-tree" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
mkdir "$TEST_TMP/shim-bin" || exit 2
_rg=$(command -v git) || exit 2
# The real git path reaches the wrapper through CLOSEOUT_TEST_REAL_GIT in the environment, not in the wrapper text.
# shellcheck disable=SC2016 # the single-quoted lines are wrapper source text; their $ expand when the wrapper runs.
printf '%s\n' '#!/bin/sh' 'for _a in "$@"; do' '  if [ "$_a" = merge-tree ]; then printf "%s\n" "fatal: unknown rev --write-tree" >&2; exit 128; fi' 'done' \
  'exec "$CLOSEOUT_TEST_REAL_GIT" "$@"' > "$TEST_TMP/shim-bin/git" || exit 2
chmod +x "$TEST_TMP/shim-bin/git" || exit 2
CLOSEOUT_TEST_REAL_GIT=$_rg PATH="$TEST_TMP/shim-bin:$PATH" sh "$SCRIPT" -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" \
  >"$TEST_TMP/out" 2>"$TEST_TMP/err" </dev/null
RC=$?
assert_exit "shim-no-merge-tree exit" 1 "$RC"
assert_grep "shim-no-merge-tree patch line names git 2.38" '^FAIL patch.*2\.38 or later' "$TEST_TMP/out"
grep '^NOTE patch' "$TEST_TMP/out" > "$TEST_TMP/shim-note" || true
assert_empty "shim-no-merge-tree no NOTE patch line" "$TEST_TMP/shim-note"
# Control: the same fixture without the wrapper passes with the NOTE line and the OK patch line.
want shim-control "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "NOTE patch: the patches differed only in hunk-header line numbers; merging the branch tip onto the squash parent gave the squash tree" \
  "$PATCH_OK" "OK worktree: $FX_WT clean"
std_run
assert_case shim-control 0 shim-control

# Case binary-patch: the branch adds bin.dat with one binary content and the squash adds bin.dat with other bytes
# (make_binary_fixture). Without --binary the two diffs are equal and the patch would pass. With --binary the bytes
# differ, and the hunk start number fallback cannot equal them either, so the patch fails with no NOTE patch line.
make_binary_fixture "$TEST_TMP/binary-patch" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
want binary-patch "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case binary-patch 1 binary-patch

# Case textconv-patch: the repository's textconv driver (.gitattributes and repo config, make_textconv_fixture) prints
# "same" for both the branch's and the squash's file.txt, so a textconv diff is equal while the contents differ. With
# --no-textconv the two diffs differ, so the patch fails; the merged tree is not the squash tree either.
make_textconv_fixture "$TEST_TMP/textconv-patch" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
want textconv-patch "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case textconv-patch 1 textconv-patch

# Case submodule-patch: .gitmodules sets ignore = all for sub, and the branch and the squash point sub at different
# commits (make_submodule_fixture). With --ignore-submodules=none the gitlink change shows in both diffs, so they
# differ and the patch fails; the merged tree holds the branch's gitlink, not the squash's.
make_submodule_fixture "$TEST_TMP/submodule-patch" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
want submodule-patch "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: squash differs from branch diff" "OK worktree: $FX_WT clean"
std_run
assert_case submodule-patch 1 submodule-patch

# Case relative-tmpdir: the shift fixture (the hunk start numbers differ and the merged tree is the squash tree), run
# with TMPDIR set to the relative folder rel-tmp from the folder cwd that holds it. The scratch folder is made
# absolute by the check, so the merge objects do not resolve against -r; the NOTE and OK patch lines are printed and
# the exit status is 0.
make_shift_fixture "$TEST_TMP/relative-tmpdir" || exit 2
S7=$(short7 "$FX_S") || exit 2
write_merge MERGED "$FX_S" || exit 2
gh_reset
want relative-tmpdir "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "NOTE patch: the patches differed only in hunk-header line numbers; merging the branch tip onto the squash parent gave the squash tree" \
  "$PATCH_OK" "OK worktree: $FX_WT clean"
mkdir "$TEST_TMP/relative-tmpdir/cwd" || exit 2
mkdir "$TEST_TMP/relative-tmpdir/cwd/rel-tmp" || exit 2
_rs=$(CDPATH='' cd -- "$(dirname -- "$SCRIPT")" && pwd)/$(basename -- "$SCRIPT") || exit 2
(cd "$TEST_TMP/relative-tmpdir/cwd" && TMPDIR=rel-tmp sh "$_rs" -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX") \
  >"$TEST_TMP/out" 2>"$TEST_TMP/err" </dev/null
RC=$?
assert_case relative-tmpdir 0 relative-tmpdir

# Group 2: closeout-steps.sh. CLOSEOUT_STEPS=<path> substitutes another steps script. The steps script runs
# closeout-check.sh next to itself unless CLOSEOUT_CHECK names another check; the cases marked stub name a stub
# that prints one OK line.
STEPS=${CLOSEOUT_STEPS:-$(dirname "$0")/../closeout-steps.sh}
STUBCHK=$TEST_TMP/check-stub
printf '%s\n' '#!/bin/sh' 'echo "OK check: stub"' 'exit 0' > "$STUBCHK" || exit 2
chmod +x "$STUBCHK" || exit 2
ZERO_SHA=0000000000000000000000000000000000000000

# run_steps [args]: run the steps script with the arguments and no stdin. Sets RC; stdout goes to
# $TEST_TMP/out and stderr to $TEST_TMP/err.
run_steps() {
  sh "$STEPS" "$@" >"$TEST_TMP/out" 2>"$TEST_TMP/err" </dev/null
  RC=$?
}

# steps_std [extra args]: the steps options for PR 431 on the fixture with issue 427, plus the extra arguments.
steps_std() {
  run_steps -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427 "$@"
}

# steps_stub: the standard steps options with CLOSEOUT_CHECK naming the stub check, so the check always passes.
steps_stub() {
  CLOSEOUT_CHECK=$STUBCHK sh "$STEPS" -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427 \
    >"$TEST_TMP/out" 2>"$TEST_TMP/err" </dev/null
  RC=$?
}

# steps_usage_case <name> [args]: usage_expect for closeout-steps.sh.
steps_usage_case() {
  _un=$1
  shift
  usage_expect "steps-usage-$_un" run_steps "$@"
}

# steps_prefetch: fetch the root's remote refs first, so the check's own fetch changes no ref in the snapshots.
steps_prefetch() {
  git_c "$FX_ROOT" fetch -q origin || exit 2
}

# steps_snapshot <file>: the root HEAD, the root and origin refs, the worktree list, the root status, every file
# under the root except .git with its content, and the status of each worktree under .worktrees. A detached root
# HEAD is recorded as "detached HEAD" (symbolic-ref fails there, and its error is discarded).
steps_snapshot() {
  {
    git -C "$FX_ROOT" symbolic-ref HEAD 2>/dev/null || printf 'detached HEAD\n'
    git -C "$FX_ROOT" for-each-ref
    git -C "$FX_ORIGIN" for-each-ref
    git -C "$FX_ROOT" worktree list --porcelain
    git -C "$FX_ROOT" status --short --ignored
    find "$FX_ROOT" -name .git -prune -o -type f -print | LC_ALL=C sort | while IFS= read -r _sf; do
      printf 'file %s\n' "$_sf"
      cat "$_sf"
    done
    find "$FX_ROOT/.worktrees" -mindepth 1 -maxdepth 1 -type d | LC_ALL=C sort | while IFS= read -r _sw; do
      printf 'status %s\n' "$_sw"
      git -C "$_sw" status --short --ignored
    done
  } > "$1" || exit 2
}

# steps_compare <name> <before file>: take the snapshot now and assert it equals the before snapshot.
steps_compare() {
  steps_snapshot "$TEST_TMP/after-$1" || exit 2
  assert_file_eq "$1 unchanged" "$2" "$TEST_TMP/after-$1"
}

# normalize_step_fail <step name> <actual file> <out file>: rewrite the FAIL line of the named step to
# `FAIL <step name>: <git error>` when its message after the prefix is non-empty. git words its own error
# text differently by version, so only the presence of that text is checked. An empty message is left as it
# is and fails the byte comparison that follows.
normalize_step_fail() {
  sed "s/^FAIL $1: .\{1,\}\$/FAIL $1: <git error>/" "$2" > "$3" || exit 2
}

# assert_case_step <name> <expected exit> <want name> <step name>: assert_case after normalize_step_fail on the
# actual stdout of the named step.
assert_case_step() {
  normalize_step_fail "$4" "$TEST_TMP/out" "$TEST_TMP/norm-$1" || exit 2
  assert_exit "$1 exit" "$2" "$RC"
  assert_file_eq "$1 lines" "$TEST_TMP/want-$3" "$TEST_TMP/norm-$1"
}

# refs_actual <file>: the local and origin branch refs, the root main sha and the registered worktrees.
refs_actual() {
  {
    git -C "$FX_ROOT" for-each-ref --format='local %(refname)' refs/heads
    git -C "$FX_ORIGIN" for-each-ref --format='origin %(refname)' refs/heads
    git -C "$FX_ROOT" rev-parse refs/heads/main | sed 's/^/main /'
    git -C "$FX_ROOT" worktree list --porcelain | grep '^worktree ' | LC_ALL=C sort
  } > "$1" || exit 2
}

# refs_want <file> <local branch 0|1> <origin branch 0|1> <main sha> <runner worktree 0|1>: the expected
# refs_actual lines for the fixture, the root worktree and the runner worktree when it is present.
refs_want() {
  {
    if [ "$2" = 1 ]; then
      printf 'local refs/heads/%s\n' "$FX_BRANCH"
    fi
    printf 'local refs/heads/main\n'
    if [ "$3" = 1 ]; then
      printf 'origin refs/heads/%s\n' "$FX_BRANCH"
    fi
    printf 'origin refs/heads/main\n'
    printf 'main %s\n' "$4"
    printf 'worktree %s\n' "$FX_ROOT"
    if [ "$5" = 1 ]; then
      printf 'worktree %s\n' "$FX_WT"
    fi
  } > "$1" || exit 2
}

# assert_refs <name> <local branch 0|1> <origin branch 0|1> <main sha> <runner worktree 0|1>: after a run, the refs
# and worktrees equal refs_want for those arguments.
assert_refs() {
  refs_want "$TEST_TMP/want-refs-$1" "$2" "$3" "$4" "$5"
  refs_actual "$TEST_TMP/got-refs-$1"
  assert_file_eq "$1 refs" "$TEST_TMP/want-refs-$1" "$TEST_TMP/got-refs-$1"
}

# check_alone <name>: run closeout-check.sh alone on the fixture with the standard options and keep its output.
check_alone() {
  std_run
  cp "$TEST_TMP/out" "$TEST_TMP/check-alone-$1" || exit 2
}

# check_prefix_eq <name>: the first lines of the steps output are exactly the lines check_alone kept.
check_prefix_eq() {
  _cn=$(wc -l < "$TEST_TMP/check-alone-$1" | tr -d ' ') || exit 2
  sed -n "1,${_cn}p" "$TEST_TMP/out" > "$TEST_TMP/prefix-$1" || exit 2
  assert_file_eq "$1 check lines first" "$TEST_TMP/check-alone-$1" "$TEST_TMP/prefix-$1"
}

# Step case 1: a clean runner worktree and two clean children. Every worktree is removed, the branch is deleted
# locally and on origin, main moves to origin/main, and the check lines are those closeout-check.sh prints alone.
new_case steps-all
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-a" || exit 2
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-b" || exit 2
check_alone steps-all
want steps-all \
  "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_PREFIX-b clean" \
  "OK remove-worktree: $FX_WT" \
  "OK remove-worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a" \
  "OK remove-worktree: $FX_ROOT/.worktrees/$FX_PREFIX-b" \
  "OK delete-branch-local: $FX_BRANCH" \
  "OK delete-branch-origin: $FX_BRANCH" \
  "OK fast-forward: main at $S7" \
  "OK issue: #427 CLOSED" \
  "OK flaky: 0"
steps_std
assert_case steps-all 0 steps-all
check_prefix_eq steps-all
assert_refs steps-all 0 0 "$FX_S" 0

# Step case 2: -e 400 names an epic whose body has an unchecked line for #427. One clean runner worktree, otherwise
# as case 1; the epic line follows the issue line.
new_case steps-epic
write_epic 400 "- [ ] #427 the story"
want_green steps-epic "OK worktree: $FX_WT clean" "OK remove-worktree: $FX_WT" \
  "OK delete-branch-local: $FX_BRANCH" "OK delete-branch-origin: $FX_BRANCH" "OK fast-forward: main at $S7" \
  "OK issue: #427 CLOSED" "OK epic: #400 [ ] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic 0 steps-epic

# Step case 3: a child holds an untracked scratch file. The check fails, so nothing is removed or deleted.
new_case steps-dirty-child
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-a" || exit 2
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-b" || exit 2
printf '%s\n' scratch > "$FX_ROOT/.worktrees/$FX_PREFIX-b/scratch.txt" || exit 2
steps_prefetch
check_alone steps-dirty-child
want_green steps-dirty-child \
  "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a clean" \
  "FAIL worktree: $FX_ROOT/.worktrees/$FX_PREFIX-b has ?? plan.md, ?? scratch.txt" \
  "FAIL steps: refused, close-out check failed"
steps_snapshot "$TEST_TMP/before-steps-dirty-child" || exit 2
steps_std
assert_case steps-dirty-child 1 steps-dirty-child
check_prefix_eq steps-dirty-child
steps_compare steps-dirty-child "$TEST_TMP/before-steps-dirty-child"

# Step case 4: the PR is OPEN. The check fails on the state and the missing merge commit, so the run is refused.
new_case steps-open
write_merge OPEN null
steps_prefetch
check_alone steps-open
want steps-open "FAIL merged: state is OPEN" "$NOTE_FETCH" "FAIL ancestry: no merge commit" "FAIL parents: no merge commit" \
  "FAIL patch: no merge commit" "OK worktree: $FX_WT clean" "FAIL steps: refused, close-out check failed"
steps_snapshot "$TEST_TMP/before-steps-open" || exit 2
steps_std
assert_case steps-open 1 steps-open
check_prefix_eq steps-open
steps_compare steps-open "$TEST_TMP/before-steps-open"

# Step case 5: the check passes, but the repo root is on side, not main. The run is refused before any step.
new_case steps-root-branch
git_c "$FX_ROOT" checkout -q -b side || exit 2
steps_prefetch
check_alone steps-root-branch
want_green steps-root-branch "OK worktree: $FX_WT clean" "FAIL steps: refused, repo root is on side, not main"
steps_snapshot "$TEST_TMP/before-steps-root-branch" || exit 2
steps_std
assert_case steps-root-branch 1 steps-root-branch
check_prefix_eq steps-root-branch
steps_compare steps-root-branch "$TEST_TMP/before-steps-root-branch"

# Step case 6: a second run on the fully closed-out state. The branch is gone from origin and locally, so the check
# does not fetch it (NOTE says so), ancestry is OK and the patch finds no branch tip; the run is refused and
# changes nothing.
new_case steps-second-run
steps_prefetch
steps_std
assert_exit "steps-second-run first exit" 0 "$RC"
want steps-second-run "OK merged: $FX_S" "$NOTE_GONE" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" \
  "FAIL patch: branch tip not found" "OK worktree: $FX_WT absent" "FAIL steps: refused, close-out check failed"
steps_snapshot "$TEST_TMP/before-steps-second-run" || exit 2
steps_std
assert_case steps-second-run 1 steps-second-run
steps_compare steps-second-run "$TEST_TMP/before-steps-second-run"

# Step case 7: with -x, the runner worktree and its branch are already gone. The check uses origin's branch tip,
# so it passes; the absent lines and the already gone line are printed and the rest runs.
new_case steps-x-local-gone
git_c "$FX_ROOT" worktree remove --force "$FX_WT" || exit 2
git_c "$FX_ROOT" branch -q -D "$FX_BRANCH" || exit 2
want steps-x-local-gone "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT absent" "OK worktree: $FX_ROOT/.worktrees/$FX_RECON absent" \
  "OK remove-worktree: $FX_WT absent" "OK remove-worktree: $FX_ROOT/.worktrees/$FX_RECON absent" \
  "OK delete-branch-local: $FX_BRANCH already gone" "OK delete-branch-local: reconcile-$FX_RECON already gone" \
  "OK delete-branch-origin: $FX_BRANCH" "OK fast-forward: main at $S7" "OK issue: #427 CLOSED" "OK flaky: 0"
steps_std -x "$FX_RECON"
assert_case steps-x-local-gone 0 steps-x-local-gone
assert_refs steps-x-local-gone 0 0 "$FX_S" 0

# Step case 8: with -x, a reconcile worktree on its own local branch and a reconcile child. The reconcile worktree,
# its child and the reconcile branch are removed after the runner side, then the branch on origin, then main.
new_case steps-x-full
git_c "$FX_ROOT" worktree add -q -b "reconcile-$FX_RECON" "$FX_ROOT/.worktrees/$FX_RECON" "origin/$FX_BRANCH" || exit 2
printf '%s\n' plan > "$FX_ROOT/.worktrees/$FX_RECON/plan.md" || exit 2
add_child "$FX_ROOT/.worktrees/$FX_RECON-c" || exit 2
want steps-x-full "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_RECON clean" \
  "OK worktree: $FX_ROOT/.worktrees/$FX_RECON-c clean" \
  "OK remove-worktree: $FX_WT" \
  "OK remove-worktree: $FX_ROOT/.worktrees/$FX_RECON" \
  "OK remove-worktree: $FX_ROOT/.worktrees/$FX_RECON-c" \
  "OK delete-branch-local: $FX_BRANCH" \
  "OK delete-branch-local: reconcile-$FX_RECON" \
  "OK delete-branch-origin: $FX_BRANCH" \
  "OK fast-forward: main at $S7" \
  "OK issue: #427 CLOSED" \
  "OK flaky: 0"
steps_std -x "$FX_RECON"
assert_case steps-x-full 0 steps-x-full
assert_refs steps-x-full 0 0 "$FX_S" 0

# Step case 9 (stub check): the branch is already gone from origin. The check is the stub, so the steps alone decide.
new_case steps-origin-gone
steps_prefetch
git_c "$FX_ROOT" push -q origin --delete "$FX_BRANCH" >/dev/null 2>&1 || exit 2
want steps-origin-gone "OK check: stub" "OK remove-worktree: $FX_WT" "OK delete-branch-local: $FX_BRANCH" \
  "OK delete-branch-origin: $FX_BRANCH already gone" "OK fast-forward: main at $S7" \
  "OK issue: #427 CLOSED" "OK flaky: 0"
steps_stub
assert_case steps-origin-gone 0 steps-origin-gone
assert_refs steps-origin-gone 0 0 "$FX_S" 0

# Step case 10 (stub check): a re-run after a partial run. The worktree, the local branch and the origin branch are
# all gone; the absent and already gone lines are printed and the fast-forward is still done.
new_case steps-rerun
steps_prefetch
git_c "$FX_ROOT" worktree remove --force "$FX_WT" || exit 2
git_c "$FX_ROOT" branch -q -D "$FX_BRANCH" || exit 2
git_c "$FX_ROOT" push -q origin --delete "$FX_BRANCH" >/dev/null 2>&1 || exit 2
want steps-rerun "OK check: stub" "OK remove-worktree: $FX_WT absent" \
  "OK delete-branch-local: $FX_BRANCH already gone" "OK delete-branch-origin: $FX_BRANCH already gone" \
  "OK fast-forward: main at $S7" "OK issue: #427 CLOSED" "OK flaky: 0"
steps_stub
assert_case steps-rerun 0 steps-rerun
assert_refs steps-rerun 0 0 "$FX_S" 0

# Step case 11: the runner worktree is locked, so its removal fails first. Nothing has changed and the run stops.
new_case steps-remove-fails
git_c "$FX_ROOT" worktree lock "$FX_WT" || exit 2
steps_prefetch
want_green steps-remove-fails "OK worktree: $FX_WT clean" \
  "FAIL remove-worktree: <git error>" "FAIL steps: stopped, later steps not run"
steps_snapshot "$TEST_TMP/before-steps-remove-fails" || exit 2
steps_std
assert_case_step steps-remove-fails 1 steps-remove-fails remove-worktree
steps_compare steps-remove-fails "$TEST_TMP/before-steps-remove-fails"

# Step case 12: a second worktree holds the branch, so the worktree is removed and the local branch delete fails.
new_case steps-local-fails
steps_prefetch
git_c "$FX_ROOT" worktree add -q -f "$FX_ROOT/held" "$FX_BRANCH" || exit 2
want_green steps-local-fails "OK worktree: $FX_WT clean" "OK remove-worktree: $FX_WT" \
  "FAIL delete-branch-local: <git error>" "FAIL steps: stopped, later steps not run"
refs_want "$TEST_TMP/want-refs-steps-local-fails" 1 1 "$(git -C "$FX_ROOT" rev-parse refs/heads/main)" 0
printf 'worktree %s\n' "$FX_ROOT/held" >> "$TEST_TMP/want-refs-steps-local-fails"
steps_std
assert_case_step steps-local-fails 1 steps-local-fails delete-branch-local
refs_actual "$TEST_TMP/got-refs-steps-local-fails"
assert_file_eq "steps-local-fails refs" "$TEST_TMP/want-refs-steps-local-fails" "$TEST_TMP/got-refs-steps-local-fails"

# Step case 13: origin refuses ref deletions (a pre-receive hook in the bare origin). The worktree and the local
# branch are already removed; origin keeps its branch and main is not fast-forwarded.
new_case steps-origin-refuses
steps_prefetch
# shellcheck disable=SC2016 # the single-quoted lines are hook source text; their $ names expand when git runs the hook.
printf '%s\n' '#!/bin/sh' \
  'while read -r _old _new _ref; do' \
  '  if [ "$_new" = '"$ZERO_SHA"' ]; then' \
  '    exit 1' \
  '  fi' \
  'done' \
  'exit 0' > "$FX_ORIGIN/hooks/pre-receive" || exit 2
chmod +x "$FX_ORIGIN/hooks/pre-receive" || exit 2
_main0=$(git -C "$FX_ROOT" rev-parse refs/heads/main) || exit 2
want_green steps-origin-refuses "OK worktree: $FX_WT clean" "OK remove-worktree: $FX_WT" \
  "OK delete-branch-local: $FX_BRANCH" "FAIL delete-branch-origin: <git error>" \
  "FAIL steps: stopped, later steps not run"
steps_std
assert_case_step steps-origin-refuses 1 steps-origin-refuses delete-branch-origin
assert_refs steps-origin-refuses 0 1 "$_main0" 0

# Step case 14: root main has a commit that origin/main lacks, so the fast-forward fails after the deletions.
new_case steps-ff-fails
git_c "$FX_ROOT" commit -q --allow-empty -m "local main commit" || exit 2
steps_prefetch
_main0=$(git -C "$FX_ROOT" rev-parse refs/heads/main) || exit 2
want_green steps-ff-fails "OK worktree: $FX_WT clean" "OK remove-worktree: $FX_WT" \
  "OK delete-branch-local: $FX_BRANCH" "OK delete-branch-origin: $FX_BRANCH" \
  "FAIL fast-forward: <git error>" "FAIL steps: stopped, later steps not run"
steps_std
assert_case_step steps-ff-fails 1 steps-ff-fails fast-forward
assert_refs steps-ff-fails 0 0 "$_main0" 0

# Step case 15: the real check (no stub). The host deleted the branch on origin; the local branch and the runner
# worktree remain. The check passes with the not-on-origin NOTE, then every step runs and the branch is already gone.
new_case steps-origin-gone-real
steps_prefetch
git -C "$FX_ORIGIN" update-ref -d "refs/heads/$FX_BRANCH" || exit 2
want steps-origin-gone-real "OK merged: $FX_S" "$NOTE_GONE" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean" "OK remove-worktree: $FX_WT" "OK delete-branch-local: $FX_BRANCH" \
  "OK delete-branch-origin: $FX_BRANCH already gone" "OK fast-forward: main at $S7" \
  "OK issue: #427 CLOSED" "OK flaky: 0"
steps_std
assert_case steps-origin-gone-real 0 steps-origin-gone-real
assert_refs steps-origin-gone-real 0 0 "$FX_S" 0

# Step case 16: the real check with origin holding y/<branch> and no <branch> (the same layout as check case 39).
# The check passes with the not-on-origin NOTE, the origin branch is already gone, and y/<branch> stays on origin.
new_case steps-origin-prefixed
git -C "$FX_ORIGIN" update-ref "refs/heads/y/$FX_BRANCH" "$FX_H" || exit 2
git -C "$FX_ORIGIN" update-ref -d "refs/heads/$FX_BRANCH" || exit 2
steps_prefetch
want steps-origin-prefixed "OK merged: $FX_S" "$NOTE_GONE" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean" "OK remove-worktree: $FX_WT" "OK delete-branch-local: $FX_BRANCH" \
  "OK delete-branch-origin: $FX_BRANCH already gone" "OK fast-forward: main at $S7" \
  "OK issue: #427 CLOSED" "OK flaky: 0"
steps_std
assert_case steps-origin-prefixed 0 steps-origin-prefixed
_yk=0
git -C "$FX_ORIGIN" show-ref -q --verify "refs/heads/y/$FX_BRANCH" || _yk=$?
assert_exit "steps-origin-prefixed y branch kept on origin" 0 "$_yk"

# want_done <name> <line>...: the expected output of a close-out that completes on the fixture with only the runner
# worktree: the check lines, the four step lines, then the given lines.
want_done() {
  _dn=$1
  shift
  want_green "$_dn" "OK worktree: $FX_WT clean" "OK remove-worktree: $FX_WT" "OK delete-branch-local: $FX_BRANCH" \
    "OK delete-branch-origin: $FX_BRANCH" "OK fast-forward: main at $S7" "$@"
}

# steps_flaky_case <name> <run list JSON> <count>: a complete close-out with the given run list and no -e. The issue
# is CLOSED and the flaky line must print the count.
steps_flaky_case() {
  new_case "$1"
  write_runs "$2"
  want_done "$1" "OK issue: #427 CLOSED" "OK flaky: $3"
  steps_std
  assert_case "$1" 0 "$1"
}

# Issue state: an OPEN issue prints its state as the document says; the run still completes with exit 0.
new_case steps-issue-open
write_issue 427 OPEN
want_done steps-issue-open "OK issue: #427 OPEN" "OK flaky: 0"
steps_std
assert_case steps-issue-open 0 steps-issue-open
assert_refs steps-issue-open 0 0 "$FX_S" 0

# Epic line: a checked line for #427 prints [x].
new_case steps-epic-checked
write_epic 400 "- [x] #427 something"
want_done steps-epic-checked "OK issue: #427 CLOSED" "OK epic: #400 [x] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-checked 0 steps-epic-checked

# Epic line: an upper-case X marker prints [x] too.
new_case steps-epic-upper
write_epic 400 "- [X] #427 something"
want_done steps-epic-upper "OK issue: #427 CLOSED" "OK epic: #400 [x] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-upper 0 steps-epic-upper

# Epic line: no line names #427 as a whole number (#4270, #42 and #1427 do not), so the epic line fails. The steps
# are already done, so the branch and worktree are gone and the run exits 1.
new_case steps-epic-missing
write_epic 400 "- [ ] #4270 other" "- [x] #42 more" "- [ ] #1427 extra"
want_done steps-epic-missing "OK issue: #427 CLOSED" "FAIL epic: #400 has no line naming #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-missing 1 steps-epic-missing
assert_refs steps-epic-missing 0 0 "$FX_S" 0

# Epic line: a line naming #427 without a checkbox is ignored, and the later unchecked line matches.
new_case steps-epic-no-box
write_epic 400 "Discussed #427 in the notes" "- [ ] #427 the story"
want_done steps-epic-no-box "OK issue: #427 CLOSED" "OK epic: #400 [ ] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-no-box 0 steps-epic-no-box

# Epic line: a checkbox-less line naming #427 takes no default box, so the later checked line prints [x].
new_case steps-epic-no-box-checked
write_epic 400 "Discussed #427 in the notes" "- [x] #427 the story"
want_done steps-epic-no-box-checked "OK issue: #427 CLOSED" "OK epic: #400 [x] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-no-box-checked 0 steps-epic-no-box-checked

# Epic line: when the only line naming #427 has no checkbox, no line matches and the epic line fails (exit 1).
new_case steps-epic-only-no-box
write_epic 400 "Discussed #427 in the notes"
want_done steps-epic-only-no-box "OK issue: #427 CLOSED" "FAIL epic: #400 has no line naming #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-only-no-box 1 steps-epic-only-no-box
assert_refs steps-epic-only-no-box 0 0 "$FX_S" 0

# Epic line: the first matching line wins, so the checked line above the unchecked one prints [x].
new_case steps-epic-first
write_epic 400 "- [x] #427 first" "- [ ] #427 second"
want_done steps-epic-first "OK issue: #427 CLOSED" "OK epic: #400 [x] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-first 0 steps-epic-first

# Epic line: the first #<number> after the box decides the line, so a checked line that names #430 first does not
# count and the later unchecked line for #427 prints [ ].
new_case steps-epic-other-first
write_epic 400 "- [x] #430 depends on #427" "- [ ] #427 the story"
want_done steps-epic-other-first "OK issue: #427 CLOSED" "OK epic: #400 [ ] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-other-first 0 steps-epic-other-first

# Epic line: the first number after the box is #4270, so the line does not name #427 even though #427 follows it.
new_case steps-epic-first-number
write_epic 400 "- [x] #4270 and #427" "- [ ] #427 the story"
want_done steps-epic-first-number "OK issue: #427 CLOSED" "OK epic: #400 [ ] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-first-number 0 steps-epic-first-number

# Epic line: the checkbox must start the line, so a box after other text does not count and the epic line fails.
new_case steps-epic-box-mid-line
write_epic 400 "Done: - [x] #427 the story"
want_done steps-epic-box-mid-line "OK issue: #427 CLOSED" "FAIL epic: #400 has no line naming #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-box-mid-line 1 steps-epic-box-mid-line
assert_refs steps-epic-box-mid-line 0 0 "$FX_S" 0

# Epic line: optional leading spaces before the box are allowed, so the indented line prints [x].
new_case steps-epic-indented
write_epic 400 "  - [x] #427 the story"
want_done steps-epic-indented "OK issue: #427 CLOSED" "OK epic: #400 [x] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-indented 0 steps-epic-indented

# Epic line: a tab is leading white space too, so a tab-indented box prints [x] (the old space-only anchor missed it).
new_case steps-epic-tab-indented
write_epic 400 "$(printf '\t- [x] #427 the story')"
want_done steps-epic-tab-indented "OK issue: #427 CLOSED" "OK epic: #400 [x] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-tab-indented 0 steps-epic-tab-indented

# Flaky count: distinct head SHAs with both a failure and a success run. Zero, one and two shas, and the runs of
# one sha counted once.
steps_flaky_case steps-flaky-success-only '[{"headSha":"a","conclusion":"success"},{"headSha":"b","conclusion":"success"}]' 0
steps_flaky_case steps-flaky-failure-only '[{"headSha":"a","conclusion":"failure"},{"headSha":"b","conclusion":"failure"}]' 0
steps_flaky_case steps-flaky-one '[{"headSha":"a","conclusion":"failure"},{"headSha":"a","conclusion":"success"}]' 1
steps_flaky_case steps-flaky-two '[{"headSha":"a","conclusion":"failure"},{"headSha":"a","conclusion":"success"},{"headSha":"b","conclusion":"success"},{"headSha":"b","conclusion":"failure"},{"headSha":"c","conclusion":"failure"}]' 2
steps_flaky_case steps-flaky-repeat '[{"headSha":"a","conclusion":"failure"},{"headSha":"a","conclusion":"failure"},{"headSha":"a","conclusion":"success"}]' 1
steps_flaky_case steps-flaky-cancelled '[{"headSha":"a","conclusion":"cancelled"},{"headSha":"a","conclusion":"success"}]' 0
steps_flaky_case steps-flaky-cancelled-failure '[{"headSha":"a","conclusion":"cancelled"},{"headSha":"a","conclusion":"failure"}]' 0
steps_flaky_case steps-flaky-skipped '[{"headSha":"a","conclusion":"skipped"},{"headSha":"a","conclusion":"failure"}]' 0
steps_flaky_case steps-flaky-empty '[]' 0
steps_flaky_case steps-flaky-startup-failure '[{"headSha":"a","conclusion":"startup_failure"},{"headSha":"a","conclusion":"success"}]' 0
steps_flaky_case steps-flaky-startup-mixed '[{"headSha":"a","conclusion":"startup_failure"},{"headSha":"a","conclusion":"success"},{"headSha":"b","conclusion":"failure"},{"headSha":"b","conclusion":"success"}]' 1

# gh failures: each read fails on its own (exit 1) while the other two read fine. The steps are done; exit 1.
new_case steps-issue-gh-fails
write_epic 400 "- [ ] #427 the story"
touch "$TEST_TMP/fail-issue" || exit 2
want_done steps-issue-gh-fails "FAIL issue: gh failed" "OK epic: #400 [ ] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-issue-gh-fails 1 steps-issue-gh-fails
assert_refs steps-issue-gh-fails 0 0 "$FX_S" 0

new_case steps-epic-gh-fails
write_epic 400 "- [ ] #427 the story"
touch "$TEST_TMP/fail-epic" || exit 2
want_done steps-epic-gh-fails "OK issue: #427 CLOSED" "FAIL epic: gh failed" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-gh-fails 1 steps-epic-gh-fails
assert_refs steps-epic-gh-fails 0 0 "$FX_S" 0

new_case steps-flaky-gh-fails
write_epic 400 "- [ ] #427 the story"
touch "$TEST_TMP/fail-flaky" || exit 2
want_done steps-flaky-gh-fails "OK issue: #427 CLOSED" "OK epic: #400 [ ] #427" "FAIL flaky: gh failed"
steps_std -e 400
assert_case steps-flaky-gh-fails 1 steps-flaky-gh-fails
assert_refs steps-flaky-gh-fails 0 0 "$FX_S" 0

# Invalid JSON from one read counts as a gh failure for that read only.
new_case steps-issue-bad-json
write_epic 400 "- [ ] #427 the story"
touch "$TEST_TMP/bad-issue" || exit 2
want_done steps-issue-bad-json "FAIL issue: gh failed" "OK epic: #400 [ ] #427" "OK flaky: 0"
steps_std -e 400
assert_case steps-issue-bad-json 1 steps-issue-bad-json

new_case steps-epic-bad-json
write_epic 400 "- [ ] #427 the story"
touch "$TEST_TMP/bad-epic" || exit 2
want_done steps-epic-bad-json "OK issue: #427 CLOSED" "FAIL epic: gh failed" "OK flaky: 0"
steps_std -e 400
assert_case steps-epic-bad-json 1 steps-epic-bad-json

new_case steps-flaky-bad-json
write_epic 400 "- [ ] #427 the story"
touch "$TEST_TMP/bad-flaky" || exit 2
want_done steps-flaky-bad-json "OK issue: #427 CLOSED" "OK epic: #400 [ ] #427" "FAIL flaky: gh failed"
steps_std -e 400
assert_case steps-flaky-bad-json 1 steps-flaky-bad-json

# Refused run with -e and a flaky run list: the check fails (the PR is OPEN), so none of the issue, epic or flaky lines
# print.
new_case steps-refused-new-lines
write_epic 400 "- [ ] #427 the story"
write_runs '[{"headSha":"a","conclusion":"failure"},{"headSha":"a","conclusion":"success"}]'
write_merge OPEN null
steps_prefetch
check_alone steps-refused-new-lines
want steps-refused-new-lines "FAIL merged: state is OPEN" "$NOTE_FETCH" "FAIL ancestry: no merge commit" "FAIL parents: no merge commit" \
  "FAIL patch: no merge commit" "OK worktree: $FX_WT clean" "FAIL steps: refused, close-out check failed"
steps_snapshot "$TEST_TMP/before-steps-refused-new-lines" || exit 2
steps_std -e 400
assert_case steps-refused-new-lines 1 steps-refused-new-lines
check_prefix_eq steps-refused-new-lines
steps_compare steps-refused-new-lines "$TEST_TMP/before-steps-refused-new-lines"

# Steps usage errors (exit 2): each missing required option, an unknown option, and each option with no value.
new_case steps-usage
steps_usage_case missing-i -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX"
steps_usage_case missing-r -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427
steps_usage_case missing-n -r "$FX_ROOT" -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427
steps_usage_case missing-b -r "$FX_ROOT" -n 431 -p "$FX_PREFIX" -i 427
steps_usage_case missing-p -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -i 427
steps_usage_case unknown-option -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427 -z
steps_usage_case value-r -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427 -r
steps_usage_case value-i -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i
steps_usage_case value-e -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427 -e
steps_usage_case value-x -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427 -x
steps_usage_case value-P -r "$FX_ROOT" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427 -P
steps_usage_case relative-root -r relative/root -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427

# Step case 17: -r with a trailing slash. The child is found, removed and checked with the normalized paths, and
# the run completes with the same lines as with no slash.
new_case steps-root-slash
add_child "$FX_ROOT/.worktrees/$FX_PREFIX-a" || exit 2
want steps-root-slash \
  "OK merged: $FX_S" "$NOTE_FETCH" "OK ancestry: $S7 is in origin/main" "OK parents: $S7 has 1 parent" "$PATCH_OK" \
  "OK worktree: $FX_WT clean" "OK worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a clean" \
  "OK remove-worktree: $FX_WT" "OK remove-worktree: $FX_ROOT/.worktrees/$FX_PREFIX-a" \
  "OK delete-branch-local: $FX_BRANCH" "OK delete-branch-origin: $FX_BRANCH" "OK fast-forward: main at $S7" \
  "OK issue: #427 CLOSED" "OK flaky: 0"
run_steps -r "$FX_ROOT/" -n 431 -b "$FX_BRANCH" -p "$FX_PREFIX" -i 427
assert_case steps-root-slash 0 steps-root-slash
assert_refs steps-root-slash 0 0 "$FX_S" 0

# Step case 18: -P notes.md with the runner worktree holding only notes.md untracked. The forwarded -P makes the
# worktree clean, so the run completes. Without the forward the check reads plan.md, sees notes.md as unexpected and
# refuses the run.
new_case steps-plan-name
rm -f "$FX_WT/plan.md" || exit 2
printf '%s\n' notes > "$FX_WT/notes.md" || exit 2
want_done steps-plan-name "OK issue: #427 CLOSED" "OK flaky: 0"
steps_std -P notes.md
assert_case steps-plan-name 0 steps-plan-name
assert_refs steps-plan-name 0 0 "$FX_S" 0

# Step case 19: the repo root is on a detached HEAD. The check passes, and the run is refused with the exact
# detached HEAD line before any step.
new_case steps-root-detached
git_c "$FX_ROOT" checkout -q --detach || exit 2
steps_prefetch
check_alone steps-root-detached
want_green steps-root-detached "OK worktree: $FX_WT clean" "FAIL steps: refused, repo root is on detached HEAD, not main"
steps_snapshot "$TEST_TMP/before-steps-root-detached" || exit 2
steps_std
assert_case steps-root-detached 1 steps-root-detached
check_prefix_eq steps-root-detached
steps_compare steps-root-detached "$TEST_TMP/before-steps-root-detached"

# Step case 20: the PR's merge commit has two parents. The check fails on the parents line, so the run is refused
# before any step: no worktree is removed, no branch is deleted and root main does not fast-forward.
new_case steps-two-parents
make_merge "$TEST_TMP/steps-two-parents/upstream" 1 || exit 2
write_merge MERGED "$FX_M" || exit 2
M7=$(short7 "$FX_M") || exit 2
steps_prefetch
_main0=$(git -C "$FX_ROOT" rev-parse refs/heads/main) || exit 2
check_alone steps-two-parents
want steps-two-parents "OK merged: $FX_M" "$NOTE_FETCH" "OK ancestry: $M7 is in origin/main" \
  "FAIL parents: $M7 has 2 parents; stop card for the owner." "FAIL patch: squash differs from branch diff" \
  "OK worktree: $FX_WT clean" "FAIL steps: refused, close-out check failed"
steps_snapshot "$TEST_TMP/before-steps-two-parents" || exit 2
steps_std
assert_case steps-two-parents 1 steps-two-parents
check_prefix_eq steps-two-parents
steps_compare steps-two-parents "$TEST_TMP/before-steps-two-parents"
assert_refs steps-two-parents 1 1 "$_main0" 1

test_summary
