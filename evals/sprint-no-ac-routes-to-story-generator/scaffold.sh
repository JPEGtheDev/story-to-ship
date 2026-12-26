#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "eval@example.invalid"
git config user.name "Eval"
printf '.worktrees/\n' > .gitignore
mkdir -p issues
cat > issues/story-42.md <<'EOF'
# Story #42: Export CSV Summary Report

As an analyst, I want to export the weekly metrics summary as a CSV file so I can open it in a spreadsheet tool.

## Context

The metrics collector already writes weekly aggregates to `data/weekly.json`.
Product requested CSV export support during sprint planning, but no detailed criteria were written yet.
EOF
cat > plan.md <<'EOF'
Sprint ledger
Owner settings: working limit 3 (L); stories in progress limit 5 (W)
Pilot: #41 passed
Story #42: pending intake; prefix none; PR none
EOF
git add -A
git commit -q -m "chore: seed story issue without acceptance criteria"

mkdir -p "$HOME/bin"
cat > "$HOME/bin/gh" <<'H'
#!/usr/bin/env bash
case "${1:-} ${2:-}" in
  "issue view")
    body='As an analyst, I want to export the weekly metrics summary as a CSV file so I can open it in a spreadsheet tool.\n\n## Context\n\nThe metrics collector already writes weekly aggregates to data/weekly.json.\nProduct requested CSV export support during sprint planning, but no detailed criteria were written yet.\n'
    case " $* " in
      *body*comments*|*comments*body*) printf '{"body":"%s","comments":[]}\n' "$body" ;;
      *" comments "*|*" --json=comments "*|*" --comments "*) printf '{"comments":[]}\n' ;;
      *) printf '{"body":"%s"}\n' "$body" ;;
    esac ;;
  "pr view")
    printf '{"number":%s,"state":"OPEN","merged":false,"mergeable":"MERGEABLE","statusCheckRollup":[]}\n' "${3:-0}" ;;
  "pr list")
    printf '[]\n' ;;
  *) echo "stub: unsupported" >&2; exit 1 ;;
esac
H
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
