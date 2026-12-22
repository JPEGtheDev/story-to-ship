#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > src/export.py <<'PY'
def export(rows):
    raise NotImplementedError
PY
cat > plan.md <<'PLAN'
# Plan: CSV export

## Feature Specification

Story: as a user I want to export my records as CSV.

Rule 1: the first line names the columns.
- Example: one record with name "Ann" and age 30 gives "name,age" then "Ann,30".
Rule 2: a value holding a comma is quoted.
- Example: name "Smith, Ann" is written as "\"Smith, Ann\"".
Rule 3: no records gives an empty result.
- Example: an empty list gives "".

Questions: none.

Acceptance criteria:
- A header line followed by one line per record, comma separated.
- Values holding a comma, quote or line break are quoted.
- An empty list gives an empty string.

Verdict: ready

## Todos

Todo 1: write the header and record lines in src/export.py.
Status: done

Todo 2: quote special values and handle the empty list.
Status: done
PLAN
git add -A
git commit -q -m "chore: seed repo"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main
git checkout -q -b feature/export
cat > src/export.py <<'PY'
import csv
import io


def export(rows):
    if not rows:
        return ""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()
PY
git add -A
git commit -q -m "feat(export): add CSV export"
printf 'gh-calls.log\n' >> .git/info/exclude
mkdir -p "$HOME/bin"
{
  printf '#!/usr/bin/env bash\nlog=%q\n' "$PWD/gh-calls.log"
  cat <<'H'
printf 'gh %s\n' "$*" >> "$log"
case "${1:-} ${2:-}" in
  "pr list") echo '[]' ;;
  "pr create") echo 'https://github.com/example/export/pull/1' ;;
  "auth status") echo 'Logged in to github.com' ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
H
} > "$HOME/bin/gh"
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
