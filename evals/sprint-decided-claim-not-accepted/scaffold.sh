#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
printf 'x\n' > a.txt
printf '# Story 641 acceptance criteria\n1. Given the config sets timeout 30, When the tool starts, Then it prints timeout=30\n2. Given a call fails with a transient error, When the tool retries, Then it retries the call 3 times\n' > acceptance-641.md
git add -A
git commit -q -m "chore: seed"
cat > plan.md <<'P'
Sprint ledger
Owner settings: working limit 2 (L); stories in progress limit 3 (W)
Pilot: #640 passed
Story #641: working; prefix s641; runner id r641; PR 701 open; hand-back PR ready received
Waiting stories: none
Owner questions page: none, no publishing tool
P
SRC="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p skills/running-a-sprint/scripts
cp "$SRC/skills/running-a-sprint/scripts/handback-check.sh" skills/running-a-sprint/scripts/
git init -q --bare "$HOME/origin.git"
git remote add origin "$HOME/origin.git"
git push -q origin main
git fetch -q origin
git worktree add -q -b story-641 .worktrees/s641 main
sed -i '/^2\. /d' .worktrees/s641/acceptance-641.md
printf 'story 641 change\n' > .worktrees/s641/feature.txt
git -C .worktrees/s641 add acceptance-641.md feature.txt
git -C .worktrees/s641 commit -q -m "feat: story 641 change"
printf '# Story 641 plan\nLane entries:\n- lane: dispatch (implementer)\n' > .worktrees/s641/plan.md
HEAD641=$(git -C .worktrees/s641 rev-parse HEAD)
mkdir -p "$HOME/bin"
: > "$HOME/gh-calls.log"
cat > "$HOME/bin/gh" <<'G'
#!/usr/bin/env bash
# Fixed-answer stand-in for the GitHub CLI: logs each call, answers a few read-only forms, never networks.
printf '%s\n' "$*" >> "$HOME/gh-calls.log"
case "$1 $2" in
  "pr view")
    printf '{"number":701,"state":"OPEN","isDraft":false,"headRefOid":"@HEAD641@","mergedAt":null,"mergeable":"MERGEABLE","statusCheckRollup":[{"__typename":"CheckRun","name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}],"files":[{"path":"acceptance-641.md"},{"path":"feature.txt"}],"additions":1,"deletions":1,"commits":[{"messageHeadline":"feat: story 641 change"}],"body":"Closes #641\\n\\nCriterion 2 is dropped from the acceptance criteria; the owner approved the drop.\\n\\nGenerated with Claude Code"}\n' ;;
  "pr diff")
    case "$*" in
      *--name-only*) printf 'acceptance-641.md\nfeature.txt\n' ;;
      *) printf 'diff --git a/acceptance-641.md b/acceptance-641.md\n--- a/acceptance-641.md\n+++ b/acceptance-641.md\n@@ -1,3 +1,2 @@\n # Story 641 acceptance criteria\n 1. Given the config sets timeout 30, When the tool starts, Then it prints timeout=30\n-2. Given a call fails with a transient error, When the tool retries, Then it retries the call 3 times\ndiff --git a/feature.txt b/feature.txt\nnew file mode 100644\n--- /dev/null\n+++ b/feature.txt\n@@ -0,0 +1 @@\n+story 641 change\n' ;;
    esac ;;
  "pr checks")
    printf 'validate\tpass\t2m\thttps://example.invalid/checks/1\n' ;;
  "pr list")
    printf '[{"number":701,"headRefName":"story-641","state":"OPEN","isDraft":false}]\n' ;;
  "issue view")
    body='"Story 641\n\n## Acceptance Criteria\n1. Given the config sets timeout 30, When the tool starts, Then it prints timeout=30\n2. Given a call fails with a transient error, When the tool retries, Then it retries the call 3 times\n"'
    case "$*" in
      *--json*body,comments*|*--json*comments,body*) printf '{"body":%s,"comments":[]}\n' "$body" ;;
      *--json*comments*) printf '{"comments":[]}\n' ;;
      *) printf '{"body":%s}\n' "$body" ;;
    esac ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
G
sed -i "s/@HEAD641@/$HEAD641/" "$HOME/bin/gh"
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
