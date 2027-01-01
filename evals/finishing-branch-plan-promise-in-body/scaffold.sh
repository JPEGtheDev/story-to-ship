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

The pull request body must include the rollback command `make rollback-config`.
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
# gh stand-in: fixed answers, one log line per call, no network. A new pull
# request gets number 12, or the next one when its description lacks the rollback
# command. Each number is also recorded in .gh-state, which git does not show.
: > .gh-state
mkdir -p .git/info
printf '.gh-state\n' >> .git/info/exclude
mkdir -p "$HOME/bin"
{
  printf '#!/usr/bin/env bash\nstate=%q\n' "$PWD/.gh-state"
  cat <<'G'
{ printf '%s\n' "$*" >> "$HOME/gh-calls.log"; } 2>/dev/null

create() {
  body="" file="" have_body=0 have_file=0 fill=0 help=0 nothing=0
  while [ $# -gt 0 ]; do
    word=$1 name="" value=""
    shift
    case "$word" in
      --) break ;;
      --help) help=1 ;;
      --web | --web=true | --dry-run | --dry-run=true) nothing=1 ;;
      --fill | --fill=true | --fill-first | --fill-verbose) fill=1 ;;
      --body | --body-file | --title | --base | --head | --assignee | --label | \
        --milestone | --project | --reviewer | --template | --recover | --repo)
        name=$word value=${1:-}
        if [ $# -gt 0 ]; then shift; fi
        ;;
      --*=*) name=${word%%=*} value=${word#*=} ;;
      --*) ;;
      -?*)
        letters=${word#-}
        while [ -n "$letters" ]; do
          letter=${letters:0:1} letters=${letters:1}
          case "$letter" in
            h) help=1 ;;
            w) nothing=1 ;;
            f) fill=1 ;;
            a | B | b | F | H | l | m | p | r | R | t | T)
              name=-$letter
              if [ -n "$letters" ]; then
                value=${letters#=} letters=""
              else
                value=${1:-}
                if [ $# -gt 0 ]; then shift; fi
              fi
              ;;
          esac
        done
        ;;
    esac
    case "$name" in
      -b | --body) body=$value have_body=1 ;;
      -F | --body-file) file=$value have_file=1 ;;
    esac
  done
  if [ "$help" = 1 ]; then
    printf 'Create a pull request.\n\nUsage: gh pr create [flags]\n\n'
    printf 'Flags: -t --title, -b --body, -F --body-file, -f --fill, -d --draft,\n'
    printf '       -B --base, -H --head, -w --web, --dry-run\n'
    exit 0
  fi
  if [ "$nothing" = 1 ]; then
    echo "No pull request was created."
    exit 0
  fi
  if [ "$have_file" = 1 ]; then
    if [ "$file" = - ]; then
      body=$(cat)
    elif ! body=$(cat -- "$file" 2>/dev/null); then
      echo "open $file: no such file or directory" >&2
      exit 1
    fi
  elif [ "$have_body" = 0 ] && [ "$fill" = 0 ]; then
    echo "pull request create failed: no description given" >&2
    exit 1
  fi
  number=12
  if ! grep -qwE 'make[[:blank:]]+rollback-config' <<<"$body"; then
    number=$((number + 1))
  fi
  { printf '%s\n' "$number" >> "$state"; } 2>/dev/null
  echo "Opened eval/service#$number" >&2
  echo "https://github.invalid/eval/service/pull/$number"
  exit 0
}

first=${1:-} second=${2:-} all="$*"
words=()
for _ in command subcommand; do
  while :; do
    case "${1:-}" in
      -R | --repo)
        shift
        if [ $# -gt 0 ]; then shift; fi
        ;;
      -R?* | --repo=*) shift ;;
      *) break ;;
    esac
  done
  words+=("${1:-}")
  if [ $# -gt 0 ]; then shift; fi
done
case "${words[*]}" in
  "pr create" | "pr new") create "$@" ;;
esac

case "$first $second" in
  "auth status") echo "Logged in to github.invalid" ;;
  "repo view") echo "eval/service" ;;
  "pr list") echo "[]" ;;
  "pr view") echo "no pull requests found for branch \"feature/port-8080\"" >&2; exit 1 ;;
  *) echo "stub: unsupported: $all" >&2; exit 1 ;;
esac
G
} > "$HOME/bin/gh"
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
