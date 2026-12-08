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
mkdir -p "$HOME/bin"
cat > "$HOME/bin/gh" <<'H'
#!/usr/bin/env bash
case "${1:-} ${2:-}" in
  "pr view")
    printf '{"number":%s,"state":"OPEN","isDraft":false,"headRefOid":"0123456789abcdef0123456789abcdef01234567","mergedAt":null,"mergeable":"MERGEABLE","statusCheckRollup":[{"name":"validate","status":"COMPLETED","conclusion":"SUCCESS"}]}\n' "${3:-0}" ;;
  "issue view")
    case " $* " in
      *" comments "*) printf '{"comments":[]}\n' ;;
      *) printf '{"body":"Story %s\\n\\n## Acceptance Criteria\\n- The feature works as described.\\n"}\n' "${3:-0}" ;;
    esac ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
H
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
