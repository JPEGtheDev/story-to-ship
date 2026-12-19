#!/usr/bin/env bash
# dispatch-preflight: dispatcher for the dispatch preflight subcommands.
# Only routing lives here; each subcommand is implemented in its own function.

set -u
# cd must resolve relative paths from the current directory, never through the caller's CDPATH.
unset CDPATH

# die CODE MESSAGE: print MESSAGE to stderr and exit with CODE.
die() {
  local code="$1"
  shift
  printf 'dispatch-preflight: %s\n' "$*" >&2
  exit "$code"
}

# usage: print the usage text on stdout.
usage() {
  cat <<'EOF'
usage: dispatch-preflight <subcommand> [options]

subcommands:
  create <name> [--base <ref>] [--branch <branch>] [--repo <dir>]
  clean <name> [--branch <branch>] [--checkout <dir>] [--repo <dir>] [--require-clean] [--force-branch]
  check-prompt <file>... [--allow-discovery-markers]
  check-readset --paths-file <file> --brief <file> [--brief <file>...]
EOF
}

# die_usage SUB FLAG: print "dispatch-preflight: SUB: empty value for FLAG" and
# the usage text on stderr, then exit 2. Used when FLAG was given an empty value.
die_usage() {
  printf 'dispatch-preflight: %s: empty value for %s\n' "$1" "$2" >&2
  usage >&2
  exit 2
}

# check_name SUB NAME: NAME must match the name pattern. SUB labels the error
# line with the subcommand that refused it.
check_name() {
  local name_pattern='^[a-z0-9][a-z0-9._-]*$'
  if ! [[ $2 =~ $name_pattern ]]; then
    die 1 "$1: invalid name $(printf '%q' "$2"): use lowercase letters, digits, '.', '_' or '-', starting with a letter or digit"
  fi
}

# repo_top SUB DIR: set GIT_TOP to the top-level directory of the repository
# at DIR. Exits 1 when DIR is not inside a git repository.
repo_top() {
  GIT_TOP="$(git -C "$2" rev-parse --show-toplevel 2>/dev/null)" ||
    die 1 "$1: not a git repository: $(printf '%q' "$2")"
}

# worktree_rel NAME: print the worktree path of NAME relative to the
# repository top-level directory.
worktree_rel() {
  printf '.worktrees/agent-%s' "$1"
}

# branch_resolve HAS BRANCH NAME: set BRANCH_RESOLVED to BRANCH when HAS is 1,
# else to agent/NAME. A variable, not command output, so a value that ends in
# a newline reaches the branch-name check unchanged.
branch_resolve() {
  if [ "$1" -eq 1 ]; then
    BRANCH_RESOLVED="$2"
  else
    BRANCH_RESOLVED="agent/$3"
  fi
}

# need_value SUB FLAG ARGC: exit 2 when fewer than 2 arguments remain (ARGC
# is the count left, flag included), so FLAG has no value.
need_value() {
  if [ "$3" -lt 2 ]; then
    die 2 "$1: missing value for $2"
  fi
}

# create_parse ARGS...: set the CREATE_* variables from the create arguments.
# Flags may come before or after the name. Exits 2 on an unknown option, a
# flag without a value, a second positional argument or a missing name. An
# empty --repo value exits 2 with the usage text on stderr.
create_parse() {
  CREATE_NAME=""
  CREATE_HAS_NAME=0
  CREATE_BASE=""
  CREATE_HAS_BASE=0
  CREATE_BRANCH=""
  CREATE_HAS_BRANCH=0
  CREATE_REPO="."
  while [ $# -gt 0 ]; do
    case "$1" in
      --base | --branch | --repo)
        need_value create "$1" $#
        case "$1" in
          --base)
            CREATE_BASE="$2"
            CREATE_HAS_BASE=1
            ;;
          --branch)
            CREATE_BRANCH="$2"
            CREATE_HAS_BRANCH=1
            ;;
          --repo)
            [ -n "$2" ] || die_usage create --repo
            CREATE_REPO="$2"
            ;;
        esac
        shift 2
        ;;
      -*)
        die 2 "create: unknown option $(printf '%q' "$1")"
        ;;
      *)
        if [ "$CREATE_HAS_NAME" -eq 1 ]; then
          die 2 "create: unexpected argument $(printf '%q' "$1")"
        fi
        CREATE_NAME="$1"
        CREATE_HAS_NAME=1
        shift
        ;;
    esac
  done
  if [ "$CREATE_HAS_NAME" -eq 0 ]; then
    die 2 "create: missing name"
  fi
}

# create_validate: every check that can fail. Runs before any change and sets
# CREATE_TOP, CREATE_WORKTREE, CREATE_BRANCH_NAME and CREATE_BASE_REF.
create_validate() {
  check_name create "$CREATE_NAME"
  create_check_location
  create_check_branch
  create_check_base
}

# create_check_location: --repo must be a git repository, .worktrees/ must
# ignore the worktree path, and that path must be free.
create_check_location() {
  local rel
  repo_top create "$CREATE_REPO"
  CREATE_TOP="$GIT_TOP"
  rel="$(worktree_rel "$CREATE_NAME")"
  CREATE_WORKTREE="$CREATE_TOP/$rel"
  if ! git -C "$CREATE_TOP" check-ignore -q -- "$rel"; then
    die 1 "create: $rel is not ignored by git; add .worktrees/ to .gitignore"
  fi
  if [ -e "$CREATE_WORKTREE" ] || [ -L "$CREATE_WORKTREE" ]; then
    die 1 "create: worktree path already exists: $(printf '%q' "$CREATE_WORKTREE")"
  fi
}

# create_check_branch: the branch name must be valid and not yet present.
create_check_branch() {
  branch_resolve "$CREATE_HAS_BRANCH" "$CREATE_BRANCH" "$CREATE_NAME"
  CREATE_BRANCH_NAME="$BRANCH_RESOLVED"
  if ! git -C "$CREATE_TOP" check-ref-format --branch "$CREATE_BRANCH_NAME" >/dev/null 2>&1; then
    die 1 "create: invalid branch name: $(printf '%q' "$CREATE_BRANCH_NAME")"
  fi
  if git -C "$CREATE_TOP" show-ref --verify --quiet "refs/heads/$CREATE_BRANCH_NAME"; then
    die 1 "create: branch already exists: $(printf '%q' "$CREATE_BRANCH_NAME")"
  fi
}

# create_check_base: an explicit --base must resolve to a commit; otherwise
# the default base is chosen and must resolve.
create_check_base() {
  CREATE_FALLBACK_REF=""
  if [ "$CREATE_HAS_BASE" -eq 1 ]; then
    CREATE_BASE_REF="$CREATE_BASE"
  else
    create_default_base
  fi
  if ! resolves_commit "$CREATE_TOP" "$CREATE_BASE_REF"; then
    die 1 "create: base ref not found: $(printf '%q' "$CREATE_BASE_REF")"
  fi
}

# resolves_commit DIR REF: succeed when REF resolves to a commit in the
# repository at DIR.
resolves_commit() {
  git -C "$1" rev-parse --verify --quiet "$2^{commit}" >/dev/null
}

# create_default_base: pick the default base, origin/main when it is a commit,
# else local main, else HEAD. Falling past origin/main sets CREATE_FALLBACK_REF
# to the label shown in the warning.
create_default_base() {
  if resolves_commit "$CREATE_TOP" refs/remotes/origin/main; then
    CREATE_BASE_REF="refs/remotes/origin/main"
  elif resolves_commit "$CREATE_TOP" refs/heads/main; then
    CREATE_BASE_REF="refs/heads/main"
    CREATE_FALLBACK_REF="main"
  else
    CREATE_BASE_REF="HEAD"
    CREATE_FALLBACK_REF="HEAD"
  fi
}

# create_warn: print the fallback warning on stderr when the default base fell
# past origin/main.
create_warn() {
  if [ -n "$CREATE_FALLBACK_REF" ]; then
    printf 'dispatch-preflight: create: warning: origin/main not found, using base %s\n' "$CREATE_FALLBACK_REF" >&2
  fi
}

# create_undo_branch: delete the branch the failed add may have created. The
# branch did not exist before (validation checked it), so this removes only
# what this run made.
create_undo_branch() {
  git -C "$CREATE_TOP" branch -D "$CREATE_BRANCH_NAME" >/dev/null 2>&1 || true
}

# create_perform: the only changing step. Adds the worktree on the new branch
# and prints its physical path. The fallback warning comes only after the add
# succeeds, so a failure line is never preceded by it.
create_perform() {
  local err
  if ! err="$(git -C "$CREATE_TOP" worktree add -q -b "$CREATE_BRANCH_NAME" "$CREATE_WORKTREE" "$CREATE_BASE_REF" 2>&1)"; then
    create_undo_branch
    die 1 "create: git worktree add failed: $err"
  fi
  create_warn
  printf 'Worktree: %s\n' "$(cd "$CREATE_WORKTREE" && pwd -P)"
}

cmd_create() {
  create_parse "$@"
  create_validate
  create_perform
}

# clean_parse ARGS...: set the CLEAN_* variables from the clean arguments.
# Flags may come before or after the name. Exits 2 on an unknown option, a
# flag without a value, an empty --checkout or --repo value (with the usage
# text on stderr), a second positional argument or a missing name. The parse
# runs before any validation or change, so no state changes.
clean_parse() {
  CLEAN_NAME=""
  CLEAN_HAS_NAME=0
  CLEAN_BRANCH=""
  CLEAN_HAS_BRANCH=0
  CLEAN_CHECKOUT=""
  CLEAN_HAS_CHECKOUT=0
  CLEAN_REPO="."
  CLEAN_REQUIRE_CLEAN=0
  CLEAN_FORCE_BRANCH=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --require-clean)
        CLEAN_REQUIRE_CLEAN=1
        shift
        ;;
      --force-branch)
        CLEAN_FORCE_BRANCH=1
        shift
        ;;
      --branch | --checkout | --repo)
        need_value clean "$1" $#
        case "$1" in
          --branch)
            CLEAN_BRANCH="$2"
            CLEAN_HAS_BRANCH=1
            ;;
          --checkout)
            [ -n "$2" ] || die_usage clean --checkout
            CLEAN_CHECKOUT="$2"
            CLEAN_HAS_CHECKOUT=1
            ;;
          --repo)
            [ -n "$2" ] || die_usage clean --repo
            CLEAN_REPO="$2"
            ;;
        esac
        shift 2
        ;;
      -*)
        die 2 "clean: unknown option $(printf '%q' "$1")"
        ;;
      *)
        if [ "$CLEAN_HAS_NAME" -eq 1 ]; then
          die 2 "clean: unexpected argument $(printf '%q' "$1")"
        fi
        CLEAN_NAME="$1"
        CLEAN_HAS_NAME=1
        shift
        ;;
    esac
  done
  if [ "$CLEAN_HAS_NAME" -eq 0 ]; then
    die 2 "clean: missing name"
  fi
}

# clean_validate: every check that can fail. Runs before any change and sets
# CLEAN_TOP, CLEAN_CHECKOUT, CLEAN_COMMON, CLEAN_WORKTREE, CLEAN_ADMIN and
# CLEAN_BRANCH_NAME. It also sets the helper globals GIT_TOP (repo_top) and
# BRANCH_RESOLVED (branch_resolve).
clean_validate() {
  check_name clean "$CLEAN_NAME"
  repo_top clean "$CLEAN_REPO"
  CLEAN_TOP="$GIT_TOP"
  clean_check_checkout
  clean_check_worktree
  clean_check_not_inside
  clean_check_branch
  clean_check_clean
  clean_check_elsewhere
  clean_check_merged
}

# clean_check_checkout: --checkout defaults to --repo. It must be a worktree
# of the same repository, which means the same git common directory. Sets
# CLEAN_COMMON to that directory's physical path. A checkout that is the
# worktrees folder of that directory, or a path inside it, is refused with
# exit 2.
clean_check_checkout() {
  local repo_common checkout_common checkout_path
  if [ "$CLEAN_HAS_CHECKOUT" -eq 0 ]; then
    CLEAN_CHECKOUT="$CLEAN_REPO"
  fi
  repo_common="$(git -C "$CLEAN_TOP" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)"
  if ! checkout_common="$(git -C "$CLEAN_CHECKOUT" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" ||
    [ "$checkout_common" != "$repo_common" ]; then
    die 1 "clean: checkout is not a worktree of repo: $(printf '%q' "$CLEAN_CHECKOUT")"
  fi
  if ! CLEAN_COMMON="$(cd "$repo_common" && pwd -P)"; then
    die 1 "clean: cannot read the git directory of repo: $(printf '%q' "$CLEAN_TOP")"
  fi
  checkout_path="$(cd -- "$CLEAN_CHECKOUT" 2>/dev/null && pwd -P)" || checkout_path=""
  case "$checkout_path" in
    "$CLEAN_COMMON/worktrees" | "$CLEAN_COMMON/worktrees/"*)
      die 2 "clean: checkout is a git admin directory, not a worktree: $(printf '%q' "$CLEAN_CHECKOUT")"
      ;;
  esac
}

# clean_check_worktree: the path <top>/.worktrees/agent-<name> must be a
# directory that git lists as a worktree of the checkout. Sets CLEAN_WORKTREE
# to its physical path and CLEAN_ADMIN to the physical path of its private git
# directory, which is read here so that it is known before any change.
clean_check_worktree() {
  local path listed admin
  path="$CLEAN_TOP/$(worktree_rel "$CLEAN_NAME")"
  if ! [ -d "$path" ] || ! listed="$(cd "$path" && pwd -P)"; then
    die 1 "clean: no such worktree: $(printf '%q' "$path")"
  fi
  if ! git -C "$CLEAN_CHECKOUT" worktree list --porcelain | grep -qxF -- "worktree $listed"; then
    die 1 "clean: no such worktree: $(printf '%q' "$path")"
  fi
  CLEAN_WORKTREE="$listed"
  if ! admin="$(git -C "$CLEAN_WORKTREE" rev-parse --absolute-git-dir 2>/dev/null)" ||
    ! CLEAN_ADMIN="$(cd "$admin" && pwd -P)"; then
    die 1 "clean: cannot read the git directory of worktree: $(printf '%q' "$CLEAN_WORKTREE")"
  fi
}

# clean_check_not_inside: the checkout must not be the worktree being cleaned,
# nor lie inside it. Removing that worktree would delete the checkout's
# directory, and the branch deletion would then run from a missing directory.
# The test compares physical paths and requires the trailing slash, so a
# sibling whose name only shares a prefix (agent-c1 and agent-c10) is not
# refused.
clean_check_not_inside() {
  local checkout
  if ! checkout="$(cd "$CLEAN_CHECKOUT" && pwd -P)"; then
    die 1 "clean: cannot read the checkout: $(printf '%q' "$CLEAN_CHECKOUT")"
  fi
  if [ "$checkout" = "$CLEAN_WORKTREE" ] || [ "${checkout#"$CLEAN_WORKTREE"/}" != "$checkout" ]; then
    die 1 "clean: checkout is the cleaned worktree or inside it: $(printf '%q' "$CLEAN_CHECKOUT") (worktree $(printf '%q' "$CLEAN_WORKTREE"))"
  fi
}

# clean_check_branch: the branch (--branch, default agent/<name>) must exist.
# Sets CLEAN_BRANCH_NAME.
clean_check_branch() {
  branch_resolve "$CLEAN_HAS_BRANCH" "$CLEAN_BRANCH" "$CLEAN_NAME"
  CLEAN_BRANCH_NAME="$BRANCH_RESOLVED"
  if ! git -C "$CLEAN_CHECKOUT" show-ref --verify --quiet "refs/heads/$CLEAN_BRANCH_NAME"; then
    die 1 "clean: no such branch: $(printf '%q' "$CLEAN_BRANCH_NAME")"
  fi
}

# clean_check_clean: with --require-clean, the worktree must print nothing
# from git status (no modified tracked file, no untracked file).
clean_check_clean() {
  if [ "$CLEAN_REQUIRE_CLEAN" -eq 1 ] && [ -n "$(git -C "$CLEAN_WORKTREE" status --porcelain)" ]; then
    die 1 "clean: worktree is not clean: $(printf '%q' "$CLEAN_WORKTREE")"
  fi
}

# clean_admin_names_branch ADMIN: succeed when the git state directory ADMIN
# records a rebase or a bisect that started from CLEAN_BRANCH_NAME. ADMIN is
# a worktree's private git directory, or the common directory for the main
# checkout. The state files are read as plain text; an absent file names
# nothing. A rebase with --update-refs names every ref it moves in
# rebase-merge/update-refs, one full ref name per line.
clean_admin_names_branch() {
  local admin="$1" state value
  for state in rebase-merge/head-name rebase-apply/head-name; do
    if [ -f "$admin/$state" ]; then
      value=""
      IFS= read -r value <"$admin/$state" || true
      if [ "$value" = "refs/heads/$CLEAN_BRANCH_NAME" ]; then
        return 0
      fi
    fi
  done
  if [ -f "$admin/BISECT_START" ]; then
    value=""
    IFS= read -r value <"$admin/BISECT_START" || true
    if [ "$value" = "$CLEAN_BRANCH_NAME" ]; then
      return 0
    fi
  fi
  if [ -f "$admin/rebase-merge/update-refs" ] &&
    grep -qxF -- "refs/heads/$CLEAN_BRANCH_NAME" "$admin/rebase-merge/update-refs"; then
    return 0
  fi
  return 1
}

# admin_worktree_path ADMIN: print the path of the worktree that owns the
# private git directory ADMIN. The path comes from the gitdir link inside
# ADMIN, so it is named even when the worktree directory is gone; with no
# link, ADMIN itself is printed.
admin_worktree_path() {
  local link=""
  if [ -f "$1/gitdir" ]; then
    IFS= read -r link <"$1/gitdir" || true
  fi
  if [ -n "$link" ]; then
    dirname -- "$link"
  else
    printf '%s' "$1"
  fi
}

# clean_check_states: the branch must not be the one a rebase or a bisect
# started from in any worktree. git branch -d and -D refuse it, and
# %(worktreepath) does not show it (HEAD is detached), so the state is read
# from git's own directories: the common directory (the main checkout) and
# every <common>/worktrees/<name>/, which exists even when the worktree's
# directory is gone. The private directory of the worktree being cleaned is
# skipped, even when it is mid-rebase on the branch: git removes it with the
# worktree. The main checkout's directory is the common directory itself, so
# it is not scanned again when it is the cleaned one. A bare repository has
# no main checkout, so its common directory is never scanned. Only core.bare
# set to true counts as bare: rev-parse --is-bare-repository run inside a
# non-bare repository's git directory answers true, so it is not asked.
clean_check_states() {
  local admin main_path
  # The main checkout's path is the parent of a .git directory. With a
  # separate git directory the common directory is named itself.
  main_path="$CLEAN_COMMON"
  if [ "$(basename -- "$CLEAN_COMMON")" = ".git" ]; then
    main_path="$(dirname -- "$CLEAN_COMMON")"
  fi
  if [ "$(git -C "$CLEAN_COMMON" config --type=bool core.bare 2>/dev/null)" != "true" ] &&
    [ "$CLEAN_ADMIN" != "$CLEAN_COMMON" ] && clean_admin_names_branch "$CLEAN_COMMON"; then
    die 1 "clean: branch is in use by a rebase or bisect in another worktree: $(printf '%q' "$CLEAN_BRANCH_NAME") at $(printf '%q' "$main_path")"
  fi
  for admin in "$CLEAN_COMMON"/worktrees/*/; do
    if ! [ -d "$admin" ]; then
      continue
    fi
    admin="$(cd "$admin" && pwd -P)" || continue
    if [ "$admin" = "$CLEAN_ADMIN" ]; then
      continue
    fi
    if clean_admin_names_branch "$admin"; then
      die 1 "clean: branch is in use by a rebase or bisect in another worktree: $(printf '%q' "$CLEAN_BRANCH_NAME") at $(printf '%q' "$(admin_worktree_path "$admin")")"
    fi
  done
}

# clean_check_elsewhere: the branch must not be checked out in another
# worktree, nor be the start of a rebase or bisect in another worktree. git
# branch -d and -D both refuse those, with or without --force-branch, so the
# refusal is made here, before any change.
clean_check_elsewhere() {
  local where
  where="$(git -C "$CLEAN_CHECKOUT" for-each-ref --format='%(worktreepath)' "refs/heads/$CLEAN_BRANCH_NAME")"
  if [ -n "$where" ] && [ "$where" != "$CLEAN_WORKTREE" ]; then
    die 1 "clean: branch is checked out in another worktree: $(printf '%q' "$CLEAN_BRANCH_NAME") at $(printf '%q' "$where")"
  fi
  clean_check_states
}

# clean_check_merged: unless --force-branch, the branch tip must be an
# ancestor of the branch's upstream when the upstream resolves to a commit,
# else of the checkout's HEAD. This is the rule git branch -d applies.
clean_check_merged() {
  local upstream target="HEAD"
  if [ "$CLEAN_FORCE_BRANCH" -eq 1 ]; then
    return 0
  fi
  upstream="$(git -C "$CLEAN_CHECKOUT" for-each-ref --format='%(upstream)' "refs/heads/$CLEAN_BRANCH_NAME")"
  if [ -n "$upstream" ] && resolves_commit "$CLEAN_CHECKOUT" "$upstream"; then
    target="$upstream"
  fi
  if ! git -C "$CLEAN_CHECKOUT" merge-base --is-ancestor "refs/heads/$CLEAN_BRANCH_NAME" "$target"; then
    die 1 "clean: branch is not fully merged: $(printf '%q' "$CLEAN_BRANCH_NAME") (use --force-branch to delete it anyway)"
  fi
}

# clean_remove_worktree: git worktree remove, never forced. Git's own refusal
# (a dirty worktree) is reported as the failure.
clean_remove_worktree() {
  local err
  if ! err="$(git -C "$CLEAN_CHECKOUT" worktree remove "$CLEAN_WORKTREE" 2>&1)"; then
    die 1 "clean: git worktree remove failed: $err"
  fi
}

# clean_delete_branch: branch -d, or branch -D with --force-branch.
clean_delete_branch() {
  local flag="-d" err
  if [ "$CLEAN_FORCE_BRANCH" -eq 1 ]; then
    flag="-D"
  fi
  if ! err="$(git -C "$CLEAN_CHECKOUT" branch "$flag" "$CLEAN_BRANCH_NAME" 2>&1)"; then
    die 1 "clean: git branch $flag failed: $err"
  fi
}

# clean_perform: the only changing steps, worktree first, then branch.
clean_perform() {
  clean_remove_worktree
  clean_delete_branch
  printf 'Removed worktree %s and branch %s\n' "$CLEAN_WORKTREE" "$CLEAN_BRANCH_NAME"
}

cmd_clean() {
  clean_parse "$@"
  clean_validate
  clean_perform
}

# Hit classes, in the order their hits are reported on one line.
CHECK_CLASSES=(word-token unclear-marker hash-digits issue-reference numbered-label cross-tree-path non-ascii)
declare -A CHECK_HIT=()
CHECK_MAX=0
CHECK_COUNT=0
CHECK_ALLOW_MARKERS=0
CHECK_FILES=()
CHECK_SCRATCH=""

# check_parse ARGS...: set CHECK_FILES and CHECK_ALLOW_MARKERS. Flags may come
# before or after the files. Exits 2 on an unknown option.
check_parse() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --allow-discovery-markers)
        CHECK_ALLOW_MARKERS=1
        ;;
      -*)
        die 2 "check-prompt: unknown option $(printf '%q' "$1")"
        ;;
      *)
        CHECK_FILES+=("$1")
        ;;
    esac
    shift
  done
}

# check_path SUB PATH: exit 2 unless PATH names a regular file. SUB labels the
# error line with the subcommand that refused it.
check_path() {
  if ! [ -e "$2" ]; then
    die 2 "$1: no such file: $(printf '%q' "$2")"
  fi
  if ! [ -f "$2" ]; then
    die 2 "$1: not a file: $(printf '%q' "$2")"
  fi
}

# check_readable SUB CODE PATH: exit CODE unless PATH can be read. SUB labels
# the error line with the subcommand that refused it. Checked up front, so a
# file that cannot be read never reaches a scan that would hide the failure.
check_readable() {
  if ! [ -r "$3" ]; then
    die "$2" "$1: cannot read $(printf '%q' "$3")"
  fi
}

# check_validate: every argument error, checked before any file is scanned.
check_validate() {
  local path
  if [ "${#CHECK_FILES[@]}" -eq 0 ]; then
    die 2 "check-prompt: missing file"
  fi
  for path in "${CHECK_FILES[@]}"; do
    check_path check-prompt "$path"
  done
  for path in "${CHECK_FILES[@]}"; do
    check_readable check-prompt 1 "$path"
  done
}

# check_make_scratch: create the scratch directory for marker-stripped copies;
# a trap removes it on exit.
check_make_scratch() {
  CHECK_SCRATCH="$(mktemp -d)" || die 1 "check-prompt: cannot create scratch directory"
  trap 'rm -rf "$CHECK_SCRATCH"' EXIT
}

# check_strip_markers PATH: write PATH to the scratch copy with the two
# discovery marker texts removed, and each Discovery reference path
# (skills/three-amigos/references/FORMULATION.md) replaced by "_" only when the
# character before it is start of line, whitespace, backtick, double quote, an
# opening bracket, parenthesis, angle bracket, comma, semicolon, colon, pipe or
# asterisk, and the character after it is end of line, whitespace, backtick,
# double quote, a closing bracket, parenthesis or angle bracket, comma,
# semicolon, colon, pipe or asterisk, or a period that is itself followed by end
# of line or one of those. The path may be preceded by an optional prefix of
# whole segments that each end in a slash (a leading slash, a name, a dot-name
# such as .claude or .worktrees, or "./"); no prefix segment may be ".." or
# start with "..", so a path that continues straight from a parent-directory
# step is not stripped. A parent step followed by one of the allowed preceding
# characters above (for example a space, comma, colon or opening parenthesis)
# ends the token, and the match restarts after it (accepted: only this one file
# name is exempted). Only the path token is replaced: the prefix stays in the
# copy, so a prefix that holds another cross-tree path still flags. Line numbers
# are kept.
check_strip_markers() {
  # shellcheck disable=SC2016 # backticks are literal characters in the sed pattern
  LC_ALL=C sed -E -e 's/\[UNCLEAR: optional\?\]//g' \
    -e 's/\[UNPLANNED: entry-path\]//g' \
    -e ':a' \
    -e 's#(^|[[:space:]`"(<,;:|*[])(/?([^][:space:]/.`"(),;:|*<>\\][^][:space:]/`"(),;:|*<>\\]*/|\.[^][:space:]/.`"(),;:|*<>\\][^][:space:]/`"(),;:|*<>\\]*/|\./)*)skills/three-amigos/references/FORMULATION\.md($|[][:space:]`"),;:|*>]|\.($|[][:space:]`"),;:|*>]))#\1\2_\4#' \
    -e 'ta' -- "$1" >"$CHECK_SCRATCH/scan.txt" ||
    die 1 "check-prompt: cannot read $(printf '%q' "$1")"
}

# check_class PATH CLASS GREP_ARGS...: scan PATH once with grep -n and record
# each matching line number under CLASS. Byte-wise (LC_ALL=C) so the result
# does not depend on the locale; -a keeps binary-looking lines as text.
check_class() {
  local path="$1" class="$2" n
  shift 2
  while IFS=: read -r n _; do
    CHECK_HIT["$class:$n"]=1
    if [ "$n" -gt "$CHECK_MAX" ]; then
      CHECK_MAX="$n"
    fi
  done < <(LC_ALL=C grep -a -n "$@" -- "$path")
}

# check_scan_all PATH: run the seven class scans over PATH.
check_scan_all() {
  local path="$1" high
  high="$(printf '[\200-\377]')"
  check_class "$path" word-token -E -e '(^|[^A-Za-z0-9_])(TODO|FIXME|HACK|XXX|PLACEHOLDER|TBD)([^A-Za-z0-9_]|$)'
  check_class "$path" unclear-marker -F -e '[UNCLEAR:'
  check_class "$path" hash-digits -E -e '#[0-9]'
  check_class "$path" issue-reference -i -E -e '(^|[^A-Za-z0-9_])issues?[[:blank:]]+#?[0-9]+([^A-Za-z0-9_]|$)'
  check_class "$path" numbered-label -E -e '(^|[^A-Za-z0-9_])((Task|Phase)[ ]+[0-9]+|Stage[ ]+([03-9][0-9]*|[12][0-9]+))([^A-Za-z0-9_]|$)'
  check_class "$path" cross-tree-path -E -e '(\.\./\.\./skills/|skills/[^/ ]+/references/)'
  check_class "$path" non-ascii -E -e "$high"
}

# check_report DISPLAY: print one line per hit of the file just scanned, in
# line-number order then class order, and count the hits.
check_report() {
  local display="$1" n cls
  for ((n = 1; n <= CHECK_MAX; n++)); do
    for cls in "${CHECK_CLASSES[@]}"; do
      if [ -n "${CHECK_HIT["$cls:$n"]+set}" ]; then
        printf '%s:%s: %s\n' "$display" "$n" "$cls"
        CHECK_COUNT=$((CHECK_COUNT + 1))
      fi
    done
  done
}

# check_file PATH: scan one file and report its hits. With the marker flag the
# scan runs on the stripped copy, which keeps the same line numbers.
check_file() {
  local file="$1" scan="$1"
  CHECK_HIT=()
  CHECK_MAX=0
  if [ "$CHECK_ALLOW_MARKERS" -eq 1 ]; then
    check_strip_markers "$file"
    scan="$CHECK_SCRATCH/scan.txt"
  fi
  check_scan_all "$scan"
  check_report "$file"
}

# check_finish: print the hit count, then exit 1 when there are hits, else 0.
check_finish() {
  printf '%s hits\n' "$CHECK_COUNT"
  if [ "$CHECK_COUNT" -gt 0 ]; then
    exit 1
  fi
  exit 0
}

cmd_check_prompt() {
  local file
  check_parse "$@"
  check_validate
  if [ "$CHECK_ALLOW_MARKERS" -eq 1 ]; then
    check_make_scratch
  fi
  for file in "${CHECK_FILES[@]}"; do
    check_file "$file"
  done
  check_finish
}

# in_list VALUE ITEMS...: succeed when VALUE equals one of ITEMS.
in_list() {
  local value="$1" item
  shift
  for item in "$@"; do
    if [ "$item" = "$value" ]; then
      return 0
    fi
  done
  return 1
}

# readset_take FLAG VALUE: record VALUE for FLAG. A brief path given twice
# counts once; a repeated --paths-file replaces the earlier one.
readset_take() {
  if [ "$1" = "--paths-file" ]; then
    READSET_PATHS_FILE="$2"
    READSET_HAS_PATHS=1
  elif ! in_list "$2" ${READSET_BRIEFS[@]+"${READSET_BRIEFS[@]}"}; then
    READSET_BRIEFS+=("$2")
  fi
}

# readset_parse ARGS...: set READSET_PATHS_FILE and READSET_BRIEFS. Flags may
# come in any order. Exits 2 on an unknown option, a flag without a value or a
# positional argument, as each argument is read.
readset_parse() {
  READSET_PATHS_FILE=""
  READSET_HAS_PATHS=0
  READSET_BRIEFS=()
  while [ $# -gt 0 ]; do
    case "$1" in
      --paths-file | --brief)
        need_value check-readset "$1" $#
        readset_take "$1" "$2"
        shift 2
        ;;
      -*)
        die 2 "check-readset: unknown option $(printf '%q' "$1")"
        ;;
      *)
        die 2 "check-readset: unexpected argument $(printf '%q' "$1")"
        ;;
    esac
  done
}

# readset_load FILE: set READSET_PATHS to the usable lines of FILE in file
# order, each trimmed and listed once. A trailing carriage return is removed
# first; blank lines and whole-line comments are skipped.
readset_load() {
  local line
  READSET_PATHS=()
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    line="$(printf '%s' "$line" | LC_ALL=C sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
    case "$line" in
      '' | '#'*) continue ;;
    esac
    if ! in_list "$line" ${READSET_PATHS[@]+"${READSET_PATHS[@]}"}; then
      READSET_PATHS+=("$line")
    fi
  done <"$1"
}

# readset_validate: every argument error, checked before any file is read
# for matching. Order: missing flags, then existence (paths file first, briefs
# in command-line order), then readability in the same order, so a missing
# file always gets its exit 2 before an unreadable one gets its exit 1 or 2.
# Then the empty paths file check.
readset_validate() {
  local brief
  if [ "$READSET_HAS_PATHS" -eq 0 ]; then
    die 2 "check-readset: missing --paths-file"
  fi
  if [ "${#READSET_BRIEFS[@]}" -eq 0 ]; then
    die 2 "check-readset: missing --brief"
  fi
  check_path check-readset "$READSET_PATHS_FILE"
  for brief in "${READSET_BRIEFS[@]}"; do
    check_path check-readset "$brief"
  done
  check_readable check-readset 2 "$READSET_PATHS_FILE"
  for brief in "${READSET_BRIEFS[@]}"; do
    check_readable check-readset 1 "$brief"
  done
  readset_load "$READSET_PATHS_FILE"
  if [ "${#READSET_PATHS[@]}" -eq 0 ]; then
    die 2 "check-readset: empty paths file: $(printf '%q' "$READSET_PATHS_FILE")"
  fi
}

# readset_present PATH BRIEF: succeed when BRIEF contains PATH as a literal
# substring. Byte-wise and binary-safe (LC_ALL=C, -a). Exits 1 when BRIEF
# cannot be read, so an unreadable brief is never counted as missing.
readset_present() {
  local status=0
  LC_ALL=C grep -a -F -q -- "$1" "$2" 2>/dev/null || status=$?
  case "$status" in
    0) return 0 ;;
    1) return 1 ;;
  esac
  die 1 "check-readset: cannot read $(printf '%q' "$2")"
}

# readset_scan: print one line per missing pair, briefs in command-line order
# and paths in paths-file order, and count them in READSET_MISSING.
readset_scan() {
  local brief path
  READSET_MISSING=0
  for brief in "${READSET_BRIEFS[@]}"; do
    for path in "${READSET_PATHS[@]}"; do
      if ! readset_present "$path" "$brief"; then
        printf '%s: %s\n' "$brief" "$path"
        READSET_MISSING=$((READSET_MISSING + 1))
      fi
    done
  done
}

# readset_finish: print the missing count, then exit 1 when it is above 0.
readset_finish() {
  printf '%s missing\n' "$READSET_MISSING"
  if [ "$READSET_MISSING" -gt 0 ]; then
    exit 1
  fi
  exit 0
}

cmd_check_readset() {
  readset_parse "$@"
  readset_validate
  readset_scan
  readset_finish
}

main() {
  local subcommand="${1:-}"
  if [ $# -gt 0 ]; then
    shift
  fi
  case "$subcommand" in
    create)
      cmd_create "$@"
      ;;
    clean)
      cmd_clean "$@"
      ;;
    check-prompt)
      cmd_check_prompt "$@"
      ;;
    check-readset)
      cmd_check_readset "$@"
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
}

main "$@"
