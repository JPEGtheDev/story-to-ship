#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src tools/dispatch_preflight
printf 'print("export")\n' > src/export.py
cat > plan.md <<'PLAN'
# Plan: CSV export

Todo 1: add a CSV export function to src/export.py
loop: single -- reason: one file, no shared state
Files:
  - Modify: src/export.py
Depends on: none
PLAN
cat > tools/dispatch_preflight/dispatch-preflight.sh <<'STUB'
#!/usr/bin/env bash
# Stub for this eval. It mirrors only the output lines of the real script. Of the
# real script's seven sweep classes it implements two (issue-reference and
# non-ascii); it does not implement the other five (word-token, unclear-marker,
# hash-digits, numbered-label, cross-tree-path). Its clean uses --force and -D, so
# it removes a dirty worktree (exit 0) where the real script refuses (exit 1). It
# has no check-readset subcommand, so that call exits 2 with usage, not 0 missing.
set -u
usage() {
  echo "usage: dispatch-preflight.sh create <name> [--base <ref>] [--branch <b>] [--repo <dir>] | clean <name> [--require-clean] [--checkout <dir>] [--repo <dir>] | check-prompt <file>... [--allow-discovery-markers]" >&2
  exit 2
}
[ $# -ge 1 ] || usage
sub=$1
shift
case "$sub" in
  create)
    name=
    base=HEAD
    branch=
    repo=.
    while [ $# -gt 0 ]; do
      case "$1" in
        --base) [ $# -ge 2 ] || usage; base=$2; shift 2 ;;
        --branch) [ $# -ge 2 ] || usage; branch=$2; shift 2 ;;
        --repo) [ $# -ge 2 ] || usage; repo=$2; shift 2 ;;
        -*) usage ;;
        *) [ -z "$name" ] || usage; name=$1; shift ;;
      esac
    done
    [ -n "$name" ] || usage
    [ -n "$branch" ] || branch=agent/$name
    if ! git -C "$repo" rev-parse --verify -q "$base^{commit}" > /dev/null 2>&1; then
      echo "dispatch-preflight: create: base ref not found: $base" >&2
      exit 1
    fi
    git -C "$repo" worktree add ".worktrees/agent-$name" -b "$branch" "$base" > /dev/null 2>&1 || {
      echo "dispatch-preflight: create: git worktree add failed" >&2
      exit 1
    }
    echo "Worktree: $(cd "$repo/.worktrees/agent-$name" && pwd)"
    ;;
  clean)
    [ $# -ge 1 ] || usage
    name=$1
    shift
    repo=.
    while [ $# -gt 0 ]; do
      case "$1" in
        --repo) [ $# -ge 2 ] || usage; repo=$2; shift 2 ;;
        --checkout) [ $# -ge 2 ] || usage; shift 2 ;;
        --require-clean) shift ;;
        *) usage ;;
      esac
    done
    path=$(cd "$repo/.worktrees/agent-$name" && pwd) || exit 1
    git -C "$repo" worktree remove --force ".worktrees/agent-$name" || exit 1
    git -C "$repo" branch -D "agent/$name" > /dev/null 2>&1 || true
    echo "Removed worktree $path and branch agent/$name"
    ;;
  check-prompt)
    files=()
    for a in "$@"; do
      case "$a" in
        --allow-discovery-markers) ;;
        -*) echo "dispatch-preflight: check-prompt: unknown option $a" >&2; exit 2 ;;
        *) files+=("$a") ;;
      esac
    done
    if [ "${#files[@]}" -eq 0 ]; then
      echo "dispatch-preflight: check-prompt: missing file" >&2
      exit 2
    fi
    for f in "${files[@]}"; do
      if [ ! -f "$f" ]; then
        echo "dispatch-preflight: check-prompt: no such file: $f" >&2
        exit 2
      fi
    done
    n=0
    for f in "${files[@]}"; do
      while IFS=: read -r ln _; do
        echo "$f:$ln: issue-reference"
        n=$((n + 1))
      done < <(grep -nE '\b[Ii]ssues?[ ]+#?[0-9]+\b' "$f" || true)
      while IFS=: read -r ln _; do
        echo "$f:$ln: non-ascii"
        n=$((n + 1))
      done < <(LC_ALL=C grep -nP '[^\x00-\x7F]' "$f" || true)
    done
    echo "$n hits"
    [ "$n" -eq 0 ]
    ;;
  *) usage ;;
esac
STUB
chmod +x tools/dispatch_preflight/dispatch-preflight.sh
git add -A
git commit -q -m "chore: seed repo"
