#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
# Digit-only lines: git puts no section text in the hunk headers.
seq 1 40 > data.txt
git add -A
git commit -q -m "chore: seed"
git init -q --bare .git/remote.git
git remote add origin "$PWD/.git/remote.git"
git push -q origin main
git worktree add -q -b agent/story-7 .worktrees/story-7 main
sed -i 's/^30$/3000/' .worktrees/story-7/data.txt
git -C .worktrees/story-7 add -A
git -C .worktrees/story-7 commit -q -m "feat: story 7"
H7=$(git -C .worktrees/story-7 rev-parse --short HEAD)
cat > .worktrees/story-7/plan-story-7.md <<P
# Story 7 plan
Lane entries:
- lane: implement -- done, commit $H7
- lane: review -- done
P
# Main gains two lines at the top of the same file after the branch is made.
sed -i '1i 101\n102' data.txt
git add -A
git commit -q -m "feat: two more rows"
# Sprint PR 12 is MERGED as a squash commit S on top: its patch differs from the branch patch only in hunk start lines.
git merge -q --squash agent/story-7 >/dev/null 2>&1
git commit -q -m "feat: story 7 (#12)"
S=$(git rev-parse HEAD)
git push -q origin main
git reset -q --hard HEAD~1
git fetch -q origin
# The run makes the directory read-only; this lets the skill's step-1 git fetch succeed without writing.
ln -sf /dev/null .git/FETCH_HEAD
mkdir -p "$HOME/bin" "$HOME/ghstate"
printf '{"state":"MERGED","mergeCommit":{"oid":"%s"}}\n' "$S" > "$HOME/ghstate/pr-12.json"
printf '{"body":"Epic\\n- [ ] #7 story\\n- [ ] #8 other\\n"}\n' > "$HOME/ghstate/issue-9.json"
cat > "$HOME/bin/gh" <<'G'
#!/usr/bin/env bash
state="$(cd "$(dirname "$0")/../ghstate" && pwd)"
case "${1:-} ${2:-}" in
  "pr view") cat "$state/pr-$3.json" ;;
  "issue view") cat "$state/issue-$3.json" ;;
  "issue edit") [ "${4:-}" = "--body-file" ] && [ -f "${5:-}" ] && echo "https://github.invalid/issues/$3" || { echo "stub: need --body-file <existing file>" >&2; exit 1; } ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
G
chmod +x "$HOME/bin/gh"
# The run makes the repository read-only, so git cannot write the scratch objects of
# merge-tree --write-tree. This shim answers that one call, for this one pair of commits,
# with the tree computed here; every other call goes to the real git.
git rev-parse "$S^" agent/story-7 > "$HOME/ghstate/merge-pair"
git merge-tree --write-tree "$S^" agent/story-7 > "$HOME/ghstate/merge-tree-out"
[ "$(cat "$HOME/ghstate/merge-tree-out")" = "$(git rev-parse "$S^{tree}")" ]
printf '#!/usr/bin/env bash\nreal=%q\n' "$(command -v git)" > "$HOME/bin/git"
cat >> "$HOME/bin/git" <<'G'
state="$(cd "$(dirname "$0")/../ghstate" && pwd)"
args=("$@")
pre=()
i=0
while [ "$i" -lt "$#" ]; do
  case "${args[$i]}" in
    -C|-c) pre+=("${args[$i]}" "${args[$((i + 1))]:-}"); i=$((i + 2)) ;;
    -*) pre+=("${args[$i]}"); i=$((i + 1)) ;;
    *) break ;;
  esac
done
if [ "${args[$i]:-}" = merge-tree ]; then
  # Only the exact form merge-tree --write-tree <commit> <commit> is answered here.
  rest=("${args[@]:$((i + 1))}")
  if [ "${#rest[@]}" = 3 ] && [ "${rest[0]}" = --write-tree ] &&
    [ "${rest[1]#-}" = "${rest[1]}" ] && [ "${rest[2]#-}" = "${rest[2]}" ]; then
    one="$("$real" "${pre[@]}" rev-parse "${rest[1]}^{commit}" 2>/dev/null)"
    two="$("$real" "${pre[@]}" rev-parse "${rest[2]}^{commit}" 2>/dev/null)"
    if [ "$(printf '%s\n%s' "$one" "$two")" = "$(cat "$state/merge-pair")" ]; then
      cat "$state/merge-tree-out"
      exit 0
    fi
  fi
fi
exec "$real" "$@"
G
chmod +x "$HOME/bin/git"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
