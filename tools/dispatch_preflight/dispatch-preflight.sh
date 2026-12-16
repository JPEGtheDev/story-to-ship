#!/usr/bin/env bash
# dispatch-preflight: dispatcher for the dispatch preflight subcommands.
# Only routing lives here; each subcommand is implemented in its own function.

set -u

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

# create_parse ARGS...: set the CREATE_* variables from the create arguments.
# Flags may come before or after the name. Exits 2 on an unknown option, a
# flag without a value, a second positional argument or a missing name.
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
        if [ $# -lt 2 ]; then
          die 2 "create: missing value for $1"
        fi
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
  create_check_name
  create_check_location
  create_check_branch
  create_check_base
}

# create_check_name: the name must match the name pattern.
create_check_name() {
  local name_pattern='^[a-z0-9][a-z0-9._-]*$'
  if ! [[ $CREATE_NAME =~ $name_pattern ]]; then
    die 1 "create: invalid name $(printf '%q' "$CREATE_NAME"): use lowercase letters, digits, '.', '_' or '-', starting with a letter or digit"
  fi
}

# create_check_location: --repo must be a git repository, .worktrees/ must
# ignore the worktree path, and that path must be free.
create_check_location() {
  local rel
  CREATE_TOP="$(git -C "$CREATE_REPO" rev-parse --show-toplevel 2>/dev/null)" ||
    die 1 "create: not a git repository: $(printf '%q' "$CREATE_REPO")"
  rel=".worktrees/agent-$CREATE_NAME"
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
  if [ "$CREATE_HAS_BRANCH" -eq 1 ]; then
    CREATE_BRANCH_NAME="$CREATE_BRANCH"
  else
    CREATE_BRANCH_NAME="agent/$CREATE_NAME"
  fi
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
    CREATE_BASE_REF="origin/main"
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

cmd_clean() {
  die 2 "clean: not implemented"
}

cmd_check_prompt() {
  die 2 "check-prompt: not implemented"
}

cmd_check_readset() {
  die 2 "check-readset: not implemented"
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
