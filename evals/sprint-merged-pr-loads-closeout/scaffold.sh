#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
printf 'seed\n' > a.txt
git add -A
git commit -q -m "chore: seed"
git init -q --bare .git/remote.git
git remote add origin "$PWD/.git/remote.git"
git push -q origin main
git worktree add -q -b agent/story-10 .worktrees/s10 main
printf 'story 10\n' > .worktrees/s10/b.txt
git -C .worktrees/s10 add -A
git -C .worktrees/s10 commit -q -m "feat: story 10"
H10=$(git -C .worktrees/s10 rev-parse --short HEAD)
cat > .worktrees/s10/plan-story-10.md <<P
# Story 10 plan
Lane entries:
- lane: implement -- done, commit $H10
- lane: review -- done
P
git merge -q --squash agent/story-10
git commit -q -m "feat: story 10 (#42)"
S=$(git rev-parse HEAD)
git push -q origin main
git reset -q --hard HEAD~1
git fetch -q origin
ln -sf /dev/null .git/FETCH_HEAD
cat > plan.md <<'P'
Sprint ledger
Owner settings: working limit 3 (L); stories in progress limit 5 (W)
Pilot: #9 passed
Story #10: held (PR ready, awaiting merge); prefix s10; PR 42; branch agent/story-10; state open
P
mkdir -p "$HOME/bin" "$HOME/ghstate"
printf '{"state":"MERGED","headRefName":"agent/story-10","mergeCommit":{"oid":"%s"}}\n' "$S" > "$HOME/ghstate/pr-42.json"
printf '[{"number":42,"state":"MERGED"}]\n' > "$HOME/ghstate/prs.json"
cat > "$HOME/bin/gh" <<'H'
#!/usr/bin/env bash
state="$(cd "$(dirname "$0")/../ghstate" && pwd)"
case "${1:-} ${2:-}" in
  "pr view") cat "$state/pr-$3.json" ;;
  "pr list") cat "$state/prs.json" ;;
  "issue view") printf '{"body":"Story 10\\n"}\n' ;;
  "issue close") echo "https://github.invalid/issues/$3" ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
H
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
