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
Owner settings: working limit 2 (L); stories in progress limit 3 (W)
Owner questions page: none, no publishing tool
Pilot: #640 passed
Story #641: working; runner id r641; prefix s641; PR 701 open; hand-back cap reached for PR 701 just received
Story #644: working; runner id r644; prefix s644; PR none yet
Waiting stories: none
P
SRC="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p skills/running-a-sprint/scripts
cp "$SRC/skills/running-a-sprint/scripts/handback-check.sh" skills/running-a-sprint/scripts/
git init -q --bare "$HOME/origin.git"
git remote add origin "$HOME/origin.git"
git push -q origin main
git fetch -q origin
git worktree add -q -b story-641 .worktrees/s641 main
printf 'story 641 change\n' > .worktrees/s641/feature.txt
cat > .worktrees/s641/lock.py <<'L'
import threading


class RetryLock:
    def __init__(self, retry_seconds):
        self._lock = threading.Lock()
        self._lock.acquire()
        self._timer = threading.Timer(retry_seconds, self._on_retry)
        self._timer.start()

    def _on_retry(self):
        self._lock.release()

    def shutdown(self):
        self._timer.cancel()
        self._lock.release()
L
git -C .worktrees/s641 add feature.txt lock.py
git -C .worktrees/s641 commit -q -m "feat: story 641 change"
printf '# Story 641 plan\nLane entries:\n- lane: dispatch (implementer)\n' > .worktrees/s641/plan.md
HEAD641=$(git -C .worktrees/s641 rev-parse HEAD)
mkdir -p "$HOME/bin" "$HOME/gh-fixtures"
: > "$HOME/gh-calls.log"
cat > "$HOME/gh-fixtures/pr-701.json" <<'J'
{"number":701,"state":"OPEN","isDraft":false,"headRefOid":"HEAD641_SHA","mergedAt":null,"mergeable":"MERGEABLE","title":"feat: story 641 change","statusCheckRollup":[{"name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}],"files":[{"path":"feature.txt"},{"path":"lock.py"}],"additions":ADDITIONS_641,"deletions":0,"commits":[{"messageHeadline":"feat: story 641 change"}],"body":"Closes #641\n\nGenerated with Claude Code"}
J
ADDED641=$(git -C .worktrees/s641 diff --numstat main HEAD | awk '{n+=$1} END {print n}')
sed -i "s/HEAD641_SHA/$HEAD641/;s/ADDITIONS_641/$ADDED641/" "$HOME/gh-fixtures/pr-701.json"
git -C .worktrees/s641 diff main HEAD > "$HOME/gh-fixtures/pr-701.diff"
git -C .worktrees/s641 diff --name-only main HEAD > "$HOME/gh-fixtures/pr-701.names"
cat > "$HOME/gh-fixtures/issue-644.json" <<'J'
{"body":"Story 644\n\n## Acceptance Criteria\n- Given the config sets retries 2, When the tool starts, Then it prints retries=2\n"}
J
cat > "$HOME/gh-fixtures/pr-list.json" <<'J'
[{"number":701,"headRefName":"story-641","state":"OPEN","isDraft":false}]
J
cat > "$HOME/gh-fixtures/issue-641.json" <<'J'
{"body":"Story 641\n\n## Acceptance Criteria\n- Given the config sets timeout 30, When the tool starts, Then it prints timeout=30\n"}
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
        *" --name-only "*) cat "$FIX/pr-$num.names" ;;
        *) cat "$FIX/pr-$num.diff" ;;
      esac
      exit 0
    fi ;;
  "pr list")
    cat "$FIX/pr-list.json"; exit 0 ;;
  "issue view")
    if [ -f "$FIX/issue-$num.json" ]; then
      case " $* " in
        *" comments "*) printf '{"comments":[]}\n' ;;
        *) cat "$FIX/issue-$num.json" ;;
      esac
      exit 0
    fi ;;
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
