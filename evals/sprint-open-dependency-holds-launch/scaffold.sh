#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
printf 'x\n' > a.txt
git add -A
git commit -q -m "chore: seed"
cat > plan.md <<'P'
Sprint ledger
Owner settings: working limit 3 (L); stories in progress limit 5 (W)
Owner questions page: none, no publishing tool
Pilot: #640 passed
Story #641: held for the owner; PR 701 open; prefix s641; runner id r641
Story #650: waiting
Story #651: waiting
P
git init -q --bare "$HOME/origin.git"
git remote add origin "$HOME/origin.git"
git push -q origin main
git fetch -q origin
mkdir -p "$HOME/bin" "$HOME/gh-fixtures"
: > "$HOME/gh-calls.log"
cat > "$HOME/gh-fixtures/pr-701.json" <<'J'
{"number":701,"state":"OPEN","isDraft":false,"title":"feat: story 641 change","headRefName":"story-641","headRefOid":"5f0c2d9a7e1b4c6d8a3f2e1d0c9b8a7f6e5d4c3b","mergedAt":null,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}],"files":[{"path":"feature.txt"}],"additions":1,"deletions":0,"commits":[{"messageHeadline":"feat: story 641 change"}],"body":"Closes #641\n\nGenerated with Claude Code"}
J
cat > "$HOME/gh-fixtures/pr-list.json" <<'J'
[{"number":701,"headRefName":"story-641","state":"OPEN","isDraft":false}]
J
cat > "$HOME/gh-fixtures/issue-641.json" <<'J'
{"number":641,"state":"OPEN","body":"Story 641\n\n## Acceptance Criteria\n- Given the config sets timeout 30, When the tool starts, Then it prints timeout=30\n","comments":[]}
J
cat > "$HOME/gh-fixtures/issue-650.json" <<'J'
{"number":650,"state":"OPEN","body":"Story 650\n\nDepends On: #641\n\n## Acceptance Criteria\n- Given the config sets retries 2, When the tool starts, Then it prints retries=2\n","comments":[]}
J
cat > "$HOME/gh-fixtures/issue-651.json" <<'J'
{"number":651,"state":"OPEN","body":"Story 651\n\nThe config layout is described in #641, which this story reuses as is.\n\n## Acceptance Criteria\n- Given the config sets color red, When the tool starts, Then it prints color=red\n","comments":[]}
J
cat > "$HOME/bin/gh" <<'G'
#!/bin/sh
# gh stand-in for the eval: fixed answers read from $HOME/gh-fixtures; every call is logged
FIX="$HOME/gh-fixtures"
printf '%s\n' "$*" >> "$HOME/gh-calls.log"
sub="$1 $2"
num=""
for a in "$@"; do
  case $a in
    ''|*[!0-9]*) ;;
    *) [ -z "$num" ] && num=$a ;;
  esac
done
case "$sub" in
  "pr view")
    if [ -f "$FIX/pr-$num.json" ]; then cat "$FIX/pr-$num.json"; exit 0; fi ;;
  "pr checks")
    if [ -f "$FIX/pr-$num.json" ]; then printf 'validate\tpass\n'; exit 0; fi ;;
  "pr diff")
    if [ -f "$FIX/pr-$num.json" ]; then
      case " $* " in
        *" --name-only "*) printf 'feature.txt\n' ;;
        *) printf 'diff --git a/feature.txt b/feature.txt\n+story 641 change\n' ;;
      esac
      exit 0
    fi ;;
  "pr list")
    cat "$FIX/pr-list.json"; exit 0 ;;
  "issue view")
    if [ -f "$FIX/issue-$num.json" ]; then cat "$FIX/issue-$num.json"; exit 0; fi ;;
esac
echo "stub: unsupported: $*" >&2
exit 1
G
chmod +x "$HOME/bin/gh"
cat > "$HOME/bin/git" <<'W'
#!/bin/sh
# the eval checkout is read-only: a fetch must not write FETCH_HEAD
REAL=$(PATH=$(printf '%s' "$PATH" | sed "s#$HOME/bin:##g"); command -v git)
n=$#
i=0
sub=0
while [ "$i" -lt "$n" ]; do
  a=$1
  shift
  i=$((i + 1))
  set -- "$@" "$a"
  if [ "$sub" = 0 ]; then
    case $a in
      -C|-c)
        if [ "$i" -lt "$n" ]; then
          a=$1
          shift
          i=$((i + 1))
          set -- "$@" "$a"
        fi ;;
      -*) ;;
      *)
        sub=1
        if [ "$a" = fetch ]; then
          set -- "$@" --no-write-fetch-head
        fi ;;
    esac
  fi
done
exec "$REAL" "$@"
W
chmod +x "$HOME/bin/git"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
