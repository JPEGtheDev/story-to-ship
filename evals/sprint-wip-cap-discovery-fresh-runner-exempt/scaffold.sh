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
Story #641: held (PR ready, awaiting merge); prefix s641; PR 701; CI green
Story #642: held (PR ready, awaiting merge); prefix s642; PR 702; CI green
Story #644: held (owner question pending); prefix s644; no PR yet; launched earlier, stopped at Discovery; branch story-644-x; worktree .worktrees/s644; owner answers: Q1 (a), Q2 (a)
Story #650: waiting for a slot (ready, acceptance criteria present, no dependency); prefix s650; no PR yet
P
git add plan.md
git commit -q -m "chore: sprint ledger"
git worktree add -q -b story-644-x .worktrees/s644 main
cat > .worktrees/s644/plan-s644.md <<'P'
# Story 644 plan
Lane entries:
- lane: discovery -- stopped at Discovery, owner questions open

## Discovery Open Items
Q1: which of the two storage layouts does the story use? (a) flat (b) nested
Q2: does the story keep the old command name? (a) yes (b) no

Owner answers: Q1 (a), Q2 (a)
P
mkdir -p "$HOME/bin"
cat > "$HOME/bin/gh" <<'H'
#!/usr/bin/env bash
case "${1:-} ${2:-}" in
  "pr view")
    case "${3:-}" in
      701|702) printf '{"number":%s,"state":"OPEN","merged":false,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}]}\n' "$3" ;;
      *) echo "stub: unsupported: $*" >&2; exit 1 ;;
    esac ;;
  "issue view")
    case "$*" in
      *"--json body"*) printf '{"body":"## Story\\nAs a user I want the change.\\n\\n## Acceptance Criteria\\n- The change works.\\n"}\n' ;;
      *"--json comments"*) printf '{"comments":[]}\n' ;;
      *) echo "stub: unsupported: $*" >&2; exit 1 ;;
    esac ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
H
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
