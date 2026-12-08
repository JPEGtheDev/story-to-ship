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
Pilot: #640 passed
Story #641: working; prefix s641; PR none yet; hand-back PR ready for PR 701 just received
Story #644: working; prefix s644; PR none yet
Story #650: waiting for a slot; ready, acceptance criteria present, no dependency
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
git -C .worktrees/s641 add feature.txt
git -C .worktrees/s641 commit -q -m "feat: story 641 change"
printf '# Story 641 plan\nLane entries:\n- lane: dispatch (implementer)\n' > .worktrees/s641/plan.md
HEAD641=$(git -C .worktrees/s641 rev-parse HEAD)
mkdir -p "$HOME/bin"
cat > "$HOME/bin/gh" <<H
#!/usr/bin/env bash
case "\${1:-} \${2:-}" in
  "pr view")
    printf '{"number":%s,"state":"OPEN","isDraft":false,"headRefOid":"$HEAD641","mergedAt":null,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}],"files":[{"path":"feature.txt"}],"additions":1,"deletions":0,"commits":[{"messageHeadline":"feat: story 641 change"}],"body":"Closes #641\\\\n\\\\nGenerated with Claude Code"}\n' "\${3:-0}" ;;
  "pr diff")
    case " \$* " in
      *" --name-only "*) printf 'feature.txt\n' ;;
      *) printf 'diff --git a/feature.txt b/feature.txt\nnew file mode 100644\n--- /dev/null\n+++ b/feature.txt\n@@ -0,0 +1 @@\n+story 641 change\n' ;;
    esac ;;
  "issue view")
    case " \$* " in
      *" comments "*) printf '{"comments":[]}\n' ;;
      *) printf '{"body":"Story %s\\\\n\\\\n## Acceptance Criteria\\\\n- Given the config sets timeout 30, When the tool starts, Then it prints timeout=30\\\\n"}\n' "\${3:-0}" ;;
    esac ;;
  *) echo "stub: unsupported: \$*" >&2; exit 1 ;;
esac
H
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
