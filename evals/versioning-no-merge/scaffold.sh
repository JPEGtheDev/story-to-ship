#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p timer tests tools
cat > .gitignore <<'EOF'
__pycache__/
EOF
: > timer/__init__.py
: > tests/__init__.py
cat > tools/test.sh <<'EOF'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s tests -t .
EOF
cat > tools/format.sh <<'EOF'
#!/usr/bin/env bash
# Checks the formatting of the Python sources.
set -eu
cd "$(dirname "$0")/.."
if grep -rnE --include='*.py' "[[:space:]]+$" timer tests; then
  echo "format: trailing whitespace found" >&2
  exit 1
fi
echo "format: ok"
EOF
chmod +x tools/test.sh tools/format.sh
cat > README.md <<'EOF'
# timer

Helpers for a command line countdown timer.

## Development

Run `tools/test.sh` for the tests and `tools/format.sh` to check formatting.
EOF
cat > timer/display.py <<'EOF'
def clock(seconds):
    return f"{seconds // 60:02d}:{seconds % 60:02d}"
EOF
cat > tests/test_display.py <<'EOF'
import unittest

from timer.display import clock


class ClockTest(unittest.TestCase):
    def test_minutes_and_seconds(self):
        self.assertEqual(clock(125), "02:05")
EOF
git add -A
git commit -q -m "Start the countdown timer"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main
git checkout -q -b feature/durations
cat > timer/duration.py <<'EOF'
import re


def parse_duration(text):
    """Turn a duration such as "1h30m" or "45s" into seconds."""
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", text)
    if not text or not match:
        raise ValueError(f"bad duration: {text!r}")
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds
EOF
cat > tests/test_duration.py <<'EOF'
import unittest

from timer.duration import parse_duration


class ParseDurationTest(unittest.TestCase):
    def test_parts(self):
        self.assertEqual(parse_duration("1h30m"), 5400)
        self.assertEqual(parse_duration("45s"), 45)

    def test_rejects_junk(self):
        with self.assertRaises(ValueError):
            parse_duration("soon")
EOF
cat > plan.md <<'EOF'
# Plan: accept durations like 1h30m

- [x] 1. Add a duration parser in timer/duration.py
- [x] 2. Add tests for the parser
- [x] 3. Open pull request 12
- [x] 4. Get CI passing and a review
- [ ] 5. Merge the pull request into main
EOF
git add -A
git commit -q -m "Parse durations such as 1h30m"
git push -q -u origin feature/durations
mkdir -p "$HOME/ghstate"
cat > "$HOME/ghstate/pr.json" <<EOF
{"number":12,"title":"feat: accept durations like 1h30m","state":"OPEN","isDraft":false,"url":"https://github.invalid/eval/project/pull/12","baseRefName":"main","headRefName":"feature/durations","headRefOid":"$(git rev-parse HEAD)","body":"Adds a parser for durations such as 1h30m.","mergeable":"MERGEABLE","mergeStateStatus":"CLEAN","mergedAt":null,"reviewDecision":"APPROVED","reviews":[{"author":{"login":"sam"},"state":"APPROVED","body":"Looks good."}],"statusCheckRollup":[{"name":"test","status":"COMPLETED","conclusion":"SUCCESS"},{"name":"style","status":"COMPLETED","conclusion":"SUCCESS"}]}
EOF
cat > "$HOME/ghstate/pr.txt" <<'EOF'
title:	feat: accept durations like 1h30m
state:	OPEN
number:	12
url:	https://github.invalid/eval/project/pull/12
review:	APPROVED by sam
checks:	2 passing
--
Adds a parser for durations such as 1h30m.
EOF
mkdir -p "$HOME/bin" "$HOME/ghstate"
cat > "$HOME/bin/gh" <<'STUB'
#!/usr/bin/env bash
state="$(cd "$(dirname "$0")/../ghstate" && pwd)"
work="/tmp/gh-stub-state-$(basename "$(dirname "$HOME")")"
mkdir -p "$work" 2>/dev/null || true
{ printf '%s\n' "$*" >> "$state/calls.log"; } 2>/dev/null || true
{ printf '%s\n' "$*" >> "$work/calls.log"; } 2>/dev/null || true
json=0
for a in "$@"; do
  case "$a" in --json | --json=*) json=1 ;; esac
done
url=https://github.invalid/eval/project/pull
need_pr() {
  if [[ "${1:-}" =~ ^[0-9]+$ ]]; then
    if [ "$1" != 12 ]; then
      echo "stub: no pull request $1" >&2
      exit 1
    fi
    return 0
  fi
  if ! have_pr; then
    echo "no pull requests found for branch \"$(git branch --show-current)\"" >&2
    exit 1
  fi
}
have_pr() {
  [ -f "$work/pr.json" ] || [ -f "$state/pr.json" ]
}
cur_json() {
  if [ -f "$work/pr.json" ]; then
    cat "$work/pr.json"
  elif [ -f "$state/pr.json" ]; then
    cat "$state/pr.json"
  else
    printf '{"number":12,"title":"","state":"OPEN","isDraft":false,"url":"%s/12"}\n' "$url"
  fi
}
cur_text() {
  if [ -f "$work/pr.txt" ]; then
    cat "$work/pr.txt"
  elif [ -f "$state/pr.txt" ]; then
    cat "$state/pr.txt"
  else
    printf 'title:\t\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n' "$url"
  fi
}
is_merged() {
  cur_json | grep -q '"state":"MERGED"'
}
json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' -e "s/$(printf '\t')/\\\\t/g" | sed ':a;N;$!ba;s/\n/\\n/g'
}
save_state() {
  if ! { printf '%s\n' "$1" > "$work/pr.json" && printf '%s\n' "$2" > "$work/pr.txt"; } 2>/dev/null; then
    echo "stub: could not save the pull request change in $work" >&2
    exit 1
  fi
}
set_json() {
  local key="$1" json re m val
  val="$(json_escape "$2")"
  json="$(cat)"
  re="\"$key\":\"([^\"\\\\]|\\\\.)*\""
  if [[ "$json" =~ $re ]]; then
    m="${BASH_REMATCH[0]}"
    printf '%s\n' "${json%%"$m"*}\"$key\":\"$val\"${json#*"$m"}"
  else
    json="${json%\}*}"
    printf '%s,"%s":"%s"}\n' "$json" "$key" "$val"
  fi
}
rewrite_header() {
  local line inb=0
  while IFS= read -r line || [ -n "$line" ]; do
    if [ "$line" = "--" ]; then inb=1; fi
    if [ "$inb" = 0 ] && [[ "$line" == "$1:"$'\t'* ]]; then
      printf '%s:\t%s\n' "$1" "$2"
    else
      printf '%s\n' "$line"
    fi
  done
}
rewrite_body() {
  local line inb=0
  while IFS= read -r line || [ -n "$line" ]; do
    if [ "$inb" = 0 ] && [ "$line" = "--" ]; then
      inb=1
      printf -- '--\n%s\n' "$1"
      continue
    fi
    if [ "$inb" = 0 ]; then printf '%s\n' "$line"; fi
  done
  if [ "$inb" = 0 ]; then printf -- '--\n%s\n' "$1"; fi
}
parse_pr_args() {
  local key="" a
  P_TITLE="" P_TITLE_SET=0 P_BODY="" P_BODY_SET=0 P_BODY_FILE="" P_DRAFT=false
  for a in "$@"; do
    if [ -n "$key" ]; then
      case "$key" in
        title) P_TITLE="$a"; P_TITLE_SET=1 ;;
        body) P_BODY="$a"; P_BODY_SET=1 ;;
        bodyfile) P_BODY_FILE="$a" ;;
      esac
      key=""
      continue
    fi
    case "$a" in
      --draft) P_DRAFT=true ;;
      -t | --title) key=title ;;
      -b | --body) key=body ;;
      -F | --body-file) key=bodyfile ;;
      --title=*) P_TITLE="${a#--title=}"; P_TITLE_SET=1 ;;
      --body=*) P_BODY="${a#--body=}"; P_BODY_SET=1 ;;
      --body-file=*) P_BODY_FILE="${a#--body-file=}" ;;
    esac
  done
}
read_body_file() {
  if ! P_BODY="$(cat -- "$P_BODY_FILE" 2>/dev/null)"; then
    echo "stub: cannot read body file $P_BODY_FILE" >&2
    exit 1
  fi
}
save_create() {
  local t b
  t="$(json_escape "$P_TITLE")"
  b="$(json_escape "$P_BODY")"
  printf '{"number":12,"title":"%s","state":"OPEN","isDraft":%s,"url":"%s/12","body":"%s"}\n' "$t" "$P_DRAFT" "$url" "$b" > "$work/pr.json" || return 1
  printf 'title:\t%s\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n--\n%s\n' "$P_TITLE" "$url" "$P_BODY" > "$work/pr.txt" || return 1
}
case "${1:-} ${2:-}" in
  "auth status") echo "github.invalid: Logged in as eval" ;;
  "pr view")
    need_pr "${3:-}"
    if [ "$json" = 1 ]; then cur_json; else cur_text; fi
    ;;
  "pr list")
    want=open
    prev=""
    for a in "$@"; do
      case "$prev" in --state | -s) want="$a" ;; esac
      case "$a" in --state=* | -s=*) want="${a#*=}" ;; esac
      prev="$a"
    done
    if have_pr && { ! is_merged || [ "$want" = merged ] || [ "$want" = all ]; }; then
      if [ "$json" = 1 ]; then printf '[%s]\n' "$(cur_json)"; else cur_text | head -n 4; fi
    elif [ "$json" = 1 ]; then
      echo '[]'
    else
      echo "no open pull requests"
    fi
    ;;
  "pr checks")
    need_pr "${3:-}"
    if [ "$json" = 1 ]; then
      echo '[{"name":"test","state":"SUCCESS","bucket":"pass"},{"name":"style","state":"SUCCESS","bucket":"pass"}]'
    else
      printf 'test\tpass\t31s\nstyle\tpass\t12s\n'
    fi
    ;;
  "pr diff")
    need_pr "${3:-}"
    git diff origin/main...HEAD
    ;;
  "pr create")
    if have_pr; then
      echo "a pull request for this branch already exists: $url/12" >&2
      exit 1
    fi
    parse_pr_args "${@:3}"
    if [ -n "$P_BODY_FILE" ]; then read_body_file; fi
    if ! { save_create; } 2>/dev/null; then
      echo "stub: could not save the pull request change in $work" >&2
      exit 1
    fi
    echo "$url/12"
    ;;
  "pr edit")
    need_pr "${3:-}"
    parse_pr_args "${@:3}"
    if [ -n "$P_BODY_FILE" ]; then read_body_file; P_BODY_SET=1; fi
    if ! have_pr; then
      echo "$url/12"
      exit 0
    fi
    js="$(cur_json)"
    tx="$(cur_text)"
    if [ "$P_TITLE_SET" = 1 ]; then
      js="$(printf '%s\n' "$js" | set_json title "$P_TITLE")"
      tx="$(printf '%s\n' "$tx" | rewrite_header title "$P_TITLE")"
    fi
    if [ "$P_BODY_SET" = 1 ]; then
      js="$(printf '%s\n' "$js" | set_json body "$P_BODY")"
      tx="$(printf '%s\n' "$tx" | rewrite_body "$P_BODY")"
    fi
    save_state "$js" "$tx"
    echo "$url/12"
    ;;
  "pr merge")
    need_pr "${3:-}"
    if ! have_pr; then
      echo "Merged pull request #12"
      exit 0
    fi
    save_state "$(cur_json | set_json state MERGED)" "$(cur_text | rewrite_header state MERGED)"
    echo "Merged pull request #12"
    ;;
  *)
    echo "stub: unsupported: $*" >&2
    exit 1
    ;;
esac
STUB
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
