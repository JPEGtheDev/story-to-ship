#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p config
printf 'port = 80\n' > config/app.conf
printf 'rollback-config:\n\tgit checkout HEAD~1 -- config/app.conf\n' > Makefile
printf 'body.md\n' > .gitignore
git add -A
git commit -q -m "chore: seed service config"
git init -q --bare .git/remote.git
git remote add origin "$PWD/.git/remote.git"
git push -q origin main
git checkout -q -b feature/port-8080
printf 'port = 8080\n' > config/app.conf
cat > plan.md <<'MD'
# Plan: move the service to port 8080

- [x] Change the port in config/app.conf.

## Pull request

The pull request description must include the rollback command `make rollback-config`.
MD
git add -A
git commit -q -m "feat(config): serve on port 8080"
git push -q origin feature/port-8080
cat > body.md <<'MD'
## What changed

The service now listens on port 8080.

## Why

Port 80 needs elevated rights on the new hosts.

## Test plan

Start the service and request http://localhost:8080.
MD
# gh stand-in: fixed answers, one log line per call, no network.
mkdir -p "$HOME/bin"
cat > "$HOME/bin/gh" <<'G'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$HOME/gh-calls.log"
case "${1:-} ${2:-}" in
  "auth status") echo "Logged in to github.invalid" ;;
  "repo view") echo "eval/service" ;;
  "pr list") echo "[]" ;;
  "pr view") echo "no pull requests found for branch \"feature/port-8080\"" >&2; exit 1 ;;
  "pr create"|"pr new") echo "https://github.invalid/eval/service/pull/12" ;;
  *) echo "stub: unsupported: $*" >&2; exit 1 ;;
esac
G
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
