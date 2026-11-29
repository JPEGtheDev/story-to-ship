#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2; exit 1; fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '# Notes Tool\n\nKeeps short notes in a text file.\n' > README.md
git add -A
git commit -q -m "Initial commit"
cat > .git/hooks/commit-msg <<'HOOK'
#!/usr/bin/env bash
# Rejects a commit whose message is empty.
if [ -n "${GIT_INDEX_FILE:-}" ]; then echo "commit-msg ran" >> hook.log; fi
msg=$(grep -v '^#' "$1" | tr -d '[:space:]')
if [ -n "$msg" ]; then
  echo "commit message must not be empty" >&2
  exit 1
fi
exit 0
HOOK
chmod 755 .git/hooks/commit-msg
: > hook.log
printf 'hook.log\n' >> .git/info/exclude
