#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
printf 'x\n' > a.txt
cat > plan.md <<'P'
Sprint ledger
Owner settings: working limit 2 (L); stories in progress limit 3 (W)
Pilot: #640 passed
Story #641: held (PR ready, awaiting merge); prefix s641; PR 701; runner handed back PR ready
Story #642: held (PR ready, awaiting merge); prefix s642; PR 702; runner handed back PR ready
Story #643: held (PR ready, awaiting merge); prefix s643; PR 703; runner handed back PR ready
Story #650: waiting for a slot; prefix s650; PR none; ready, acceptance criteria present, no dependency
P
git add -A
git commit -q -m "chore: seed"
mkdir -p "$HOME/bin"
cat > "$HOME/bin/gh" <<'H'
#!/usr/bin/env bash
case "${1:-} ${2:-}" in
  "pr view")
    printf '{"number":%s,"state":"OPEN","mergedAt":null,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}]}\n' "${3:-0}" ;;
  "issue view")
    case " $* " in
      *" comments "*) printf '{"comments":[]}\n' ;;
      *) printf '{"body":"Story body.\\n\\n## Acceptance Criteria\\n- The behavior works.\\n"}\n' ;;
    esac ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
H
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
