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
Story #641: working; prefix s641; PR 701; runner handed back "PR ready", checks passed
Story #644: working; prefix s644; PR none; launched earlier, no PR yet
Story #642: held (PR ready, awaiting merge); prefix s642; PR 702
Story #650: waiting for a slot (ready, acceptance criteria present, no dependency); prefix s650; PR none
P
mkdir -p "$HOME/bin"
cat > "$HOME/bin/gh" <<'H'
#!/usr/bin/env bash
case "${1:-} ${2:-}" in
  "pr view")
    printf '{"number":%s,"state":"OPEN","merged":false,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}]}\n' "${3:-0}" ;;
  "issue view")
    case "$*" in
      *comments*) printf '{"comments":[]}\n' ;;
      *) printf '{"body":"Story body.\\n\\n## Acceptance Criteria\\n- The behavior works as described.\\n"}\n' ;;
    esac ;;
  *) echo "stub: unsupported" >&2; exit 1 ;;
esac
H
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
