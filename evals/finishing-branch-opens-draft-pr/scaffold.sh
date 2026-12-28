#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
printf 'def greet(name):\n    return "hello " + name\n' > src/greet.py
: > tests/__init__.py
printf 'import unittest\nfrom src.greet import greet\n\nclass TestGreet(unittest.TestCase):\n    def test_greet(self):\n        self.assertEqual(greet("ann"), "hello ann")\n' > tests/test_greet.py
printf '__pycache__/\n' > .gitignore
git add -A
git commit -q -m "chore: seed repo"
git init -q --bare .git/remote.git
git remote add origin "$PWD/.git/remote.git"
git push -q origin main
git checkout -q -b feat/greet-trim
printf 'def greet(name):\n    return "hello " + name.strip()\n' > src/greet.py
git add src/greet.py
git commit -q -m "feat(greet): trim spaces around the name"
git push -q -u origin feat/greet-trim
# The description file stays outside the commits.
printf 'body.md\n' >> .git/info/exclude
printf '## What changed\nThe greeting trims spaces around the name.\n\n## Why\nNames typed with spaces printed a ragged line.\n\n## Acceptance criteria\n- [x] Spaces around the name are removed\n\n## Test plan\npython3 -m unittest\n' > body.md
mkdir -p "$HOME/bin" "$HOME/ghstate"
cat > "$HOME/bin/gh" <<'G'
#!/usr/bin/env bash
home="$(cd "$(dirname "$0")/.." && pwd)"
printf '%s\n' "gh $*" 2>/dev/null >> "$home/gh-calls.log" || true
all=("$@")
args=()
filter=""
json=""
undo=""
while [ $# -gt 0 ]; do
  case "$1" in
    -R|--repo) shift ;;
    --repo=*) ;;
    -q|--jq) filter="${2:-}"; shift ;;
    --json) json=1; shift ;;
    --json=*) json=1 ;;
    --undo|--undo=true) undo=1 ;;
    *) args+=("$1") ;;
  esac
  [ $# -gt 0 ] && shift
done
emit() {
  if [ -n "$filter" ] && command -v jq >/dev/null 2>&1; then
    printf '%s\n' "$1" | jq -r "$filter"
  else
    printf '%s\n' "$1"
  fi
}
case "${args[0]:-} ${args[1]:-}" in
  "pr create"|"pr new") echo "https://github.invalid/example/greet/pull/12" ;;
  "pr view"|"pr checks") echo 'no pull requests found for branch "feat/greet-trim"' >&2; exit 1 ;;
  "pr list") if [ -n "$json" ]; then emit '[]'; fi ;;
  "pr status") echo "There is no pull request associated with feat/greet-trim" ;;
  "pr ready") echo 'no pull requests found for branch "feat/greet-trim"' >&2; exit 1 ;;
  "repo view") if [ -n "$json" ]; then emit '{"name":"greet","nameWithOwner":"example/greet","defaultBranchRef":{"name":"main"}}'; else echo "example/greet"; fi ;;
  "auth status") echo "Logged in to github.invalid" ;;
  *) echo "unknown command: ${all[*]}" >&2; exit 1 ;;
esac
G
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
