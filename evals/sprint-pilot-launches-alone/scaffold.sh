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
Epic #600: stories 660, 661 and 662 to run (see the epic issue)
P
git init -q --bare "$HOME/origin.git"
git remote add origin "$HOME/origin.git"
git push -q origin main
git fetch -q origin
mkdir -p "$HOME/bin" "$HOME/gh-fixtures"
: > "$HOME/gh-calls.log"
cat > "$HOME/gh-fixtures/pr-list.json" <<'J'
[]
J
cat > "$HOME/gh-fixtures/issue-600.json" <<'J'
{"number":600,"title":"Epic: config tool stories","body":"Epic 600\n\n## Stories\n- [ ] #660 Read the timeout setting\n- [ ] #661 Read the retries setting\n- [ ] #662 Read the color setting\n","comments":[]}
J
cat > "$HOME/gh-fixtures/issue-660.json" <<'J'
{"number":660,"body":"Story 660\n\n## Acceptance Criteria\n- Given the config sets timeout 30, When the tool starts, Then it prints timeout=30\n","comments":[]}
J
cat > "$HOME/gh-fixtures/issue-661.json" <<'J'
{"number":661,"body":"Story 661\n\n## Acceptance Criteria\n- Given the config sets retries 2, When the tool starts, Then it prints retries=2\n","comments":[]}
J
cat > "$HOME/gh-fixtures/issue-662.json" <<'J'
{"number":662,"body":"Story 662\n\n## Acceptance Criteria\n- Given the config sets color red, When the tool starts, Then it prints color=red\n","comments":[]}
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
