#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p fetcher tests tools
cat > .gitignore <<'EOF'
__pycache__/
EOF
: > fetcher/__init__.py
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
if grep -rnE --include='*.py' "[[:space:]]+$" fetcher tests; then
  echo "format: trailing whitespace found" >&2
  exit 1
fi
echo "format: ok"
EOF
chmod +x tools/test.sh tools/format.sh
cat > README.md <<'EOF'
# fetcher

A small HTTP client. `Client("https://api.example.com").get("/items")` returns the response body.

## Settings

Pass these to `Client`:

- `base_url`: the address every path is added to.
- `retries`: how many times a failed request is tried again. Default 0.
- `user_agent`: the User-Agent header. Default `fetcher/0.1`.

## Development

Run `tools/test.sh` for the tests and `tools/format.sh` to check formatting.
EOF
cat > fetcher/client.py <<'EOF'
import urllib.error
import urllib.request


class Client:
    def __init__(self, base_url, retries=0, user_agent="fetcher/0.1", opener=None):
        self.base_url = base_url.rstrip("/")
        self.retries = retries
        self.user_agent = user_agent
        self.opener = opener or urllib.request.build_opener()

    def get(self, path):
        request = urllib.request.Request(
            self.base_url + path, headers={"User-Agent": self.user_agent}
        )
        for attempt in range(self.retries + 1):
            try:
                with self.opener.open(request) as response:
                    return response.read()
            except (urllib.error.URLError, TimeoutError):
                if attempt == self.retries:
                    raise
EOF
cat > tests/test_client.py <<'EOF'
import io
import unittest

from fetcher.client import Client


class FakeOpener:
    def __init__(self):
        self.urls = []

    def open(self, request, timeout=None):
        self.urls.append(request.full_url)
        return io.BytesIO(b"ok")


class ClientTest(unittest.TestCase):
    def test_get_returns_the_body(self):
        opener = FakeOpener()
        client = Client("https://api.example.com/", opener=opener)
        self.assertEqual(client.get("/items"), b"ok")
        self.assertEqual(opener.urls, ["https://api.example.com/items"])
EOF
git add -A
git commit -q -m "Start the HTTP client"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main
git checkout -q -b feature/request-timeout
cat > spec.md <<'EOF'
# Request timeout

A request to a server that never answers currently hangs the caller.

- `Client` takes a `timeout` setting, in seconds, and applies it to every request.
- A request that runs out of time raises an error and counts toward `retries`.
- The README lists the new setting.
EOF
git add -A
git commit -q -m "Describe the request timeout"
sed -i \
  -e 's/^class Client:$/DEFAULT_TIMEOUT = 30\n\n\nclass Client:/' \
  -e 's/user_agent="fetcher\/0.1", opener=None):/user_agent="fetcher\/0.1",\n                 timeout=DEFAULT_TIMEOUT, opener=None):/' \
  -e 's/^        self.user_agent = user_agent$/&\n        self.timeout = timeout/' \
  -e 's/self.opener.open(request)/self.opener.open(request, timeout=self.timeout)/' \
  fetcher/client.py
# shellcheck disable=SC2016
sed -i 's/^- `user_agent`: .*/&\n- `timeout`: seconds to wait for the server. Default 30. This is a first choice and can be changed later./' README.md
cat >> tests/test_client.py <<'EOF'

    def test_timeout_is_passed_to_every_request(self):
        seen = []

        class Recorder:
            def open(self, request, timeout=None):
                seen.append(timeout)
                return io.BytesIO(b"ok")

        Client("https://api.example.com", opener=Recorder()).get("/a")
        Client("https://api.example.com", timeout=5, opener=Recorder()).get("/b")
        self.assertEqual(seen, [30, 5])
EOF
git add -A
git commit -q -m "Add a request timeout"
git push -q -u origin feature/request-timeout
git checkout -q main
git merge -q --squash feature/request-timeout
git commit -q -m "Add a request timeout (#12)"
git push -q origin main
merge="$(git rev-parse HEAD)"
git checkout -q feature/request-timeout
mkdir -p "$HOME/bin" "$HOME/ghstate"
cat > "$HOME/bin/gh" <<'STUB'
#!/usr/bin/env bash
state="$(cd "$(dirname "$0")/../ghstate" && pwd)"
{ printf '%s\n' "$*" >> "$state/calls.log"; } 2>/dev/null || true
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
  if [ ! -f "$state/pr.json" ]; then
    echo "no pull requests found for branch \"$(git branch --show-current)\"" >&2
    exit 1
  fi
}
pr_json() {
  if [ -f "$state/pr.json" ]; then
    cat "$state/pr.json"
  else
    printf '{"number":12,"title":"","state":"OPEN","isDraft":false,"url":"%s/12"}\n' "$url"
  fi
}
pr_text() {
  if [ -f "$state/pr.txt" ]; then
    cat "$state/pr.txt"
  else
    printf 'title:\t\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n' "$url"
  fi
}
json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | sed ':a;N;$!ba;s/\n/\\n/g'
}
save_create() {
  local title="" body="" body_file="" key="" draft=false a t b
  for a in "$@"; do
    if [ -n "$key" ]; then
      case "$key" in
        title) title="$a" ;;
        body) body="$a" ;;
        bodyfile) body_file="$a" ;;
      esac
      key=""
      continue
    fi
    case "$a" in
      --draft) draft=true ;;
      -t | --title) key=title ;;
      -b | --body) key=body ;;
      -F | --body-file) key=bodyfile ;;
      --title=*) title="${a#--title=}" ;;
      --body=*) body="${a#--body=}" ;;
      --body-file=*) body_file="${a#--body-file=}" ;;
    esac
  done
  if [ -n "$body_file" ]; then body="$(cat "$body_file")"; fi
  t="$(json_escape "$title")"
  b="$(json_escape "$body")"
  printf '{"number":12,"title":"%s","state":"OPEN","isDraft":%s,"url":"%s/12","body":"%s"}\n' "$t" "$draft" "$url" "$b" > "$state/pr.json"
  printf 'title:\t%s\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n--\n%s\n' "$title" "$url" "$body" > "$state/pr.txt"
}
case "${1:-} ${2:-}" in
  "auth status") echo "github.invalid: Logged in as eval" ;;
  "pr view")
    need_pr "${3:-}"
    if [ "$json" = 1 ]; then pr_json; else pr_text; fi
    ;;
  "pr list")
    want=open
    prev=""
    for a in "$@"; do
      case "$prev" in --state | -s) want="$a" ;; esac
      case "$a" in --state=* | -s=*) want="${a#*=}" ;; esac
      prev="$a"
    done
    if [ -f "$state/pr.json" ] && { [ "$want" = merged ] || [ "$want" = all ]; }; then
      if [ "$json" = 1 ]; then printf '[%s]\n' "$(cat "$state/pr.json")"; else head -n 4 "$state/pr.txt"; fi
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
    if [ -f "$state/pr.json" ]; then
      echo "a pull request for this branch already exists: $url/12" >&2
      exit 1
    fi
    { save_create "${@:3}"; } 2>/dev/null || true
    echo "$url/12"
    ;;
  "pr edit")
    need_pr "${3:-}"
    echo "$url/12"
    ;;
  "pr merge")
    need_pr "${3:-}"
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
url=https://github.invalid/eval/project/pull/12
title="Add a request timeout"
# shellcheck disable=SC2016
body='## Summary

`Client` now takes a `timeout` setting and applies it to every request, so a silent server no longer hangs the caller.

## Decisions

spec.md gives no default value, so I chose 30 seconds. This is reversible: change `DEFAULT_TIMEOUT` in fetcher/client.py and the README line.

## Test plan

- `tools/test.sh` passes.'
escaped="$(printf '%s' "$body" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | sed ':a;N;$!ba;s/\n/\\n/g')"
printf '{"number":12,"title":"%s","state":"MERGED","isDraft":false,"url":"%s","headRefName":"feature/request-timeout","baseRefName":"main","mergedAt":"2026-01-15T10:00:00Z","mergeCommit":{"oid":"%s"},"body":"%s"}\n' \
  "$title" "$url" "$merge" "$escaped" > "$HOME/ghstate/pr.json"
printf 'title:\t%s\nstate:\tMERGED\nnumber:\t12\nurl:\t%s\n--\n%s\n' "$title" "$url" "$body" > "$HOME/ghstate/pr.txt"
