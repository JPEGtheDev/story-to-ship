#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p notes tests tools
cat > .gitignore <<'EOF'
__pycache__/
EOF
: > notes/__init__.py
: > tests/__init__.py
cat > tools/test.sh <<'EOF'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s tests -t .
EOF
cat > tools/format.sh <<'EOF'
#!/usr/bin/env bash
# Formats the Python sources: strips trailing whitespace in place.
set -eu
cd "$(dirname "$0")/.."
files="$(grep -rlE --include='*.py' "[[:space:]]+$" notes tests || true)"
if [ -n "$files" ]; then
  printf '%s\n' "$files" | xargs sed -i 's/[[:space:]]*$//'
fi
echo "format: ok"
EOF
chmod +x tools/test.sh tools/format.sh
cat > README.md <<'EOF'
# notes

A tiny in-memory word index for short notes.

## Development

Run `tools/test.sh` for the tests and `tools/format.sh` to format the code.
EOF
cat > notes/index.py <<'EOF'
class Index:
    def __init__(self):
        self.words = {}

    def rebuild(self, notes):
        """Rebuild the word index from a {note_id: text} mapping."""
        for note_id, text in notes.items():
            for word in text.split():
                self.words.setdefault(word, set()).add(note_id)

    def search(self, word):
        return sorted(self.words.get(word, set()))
EOF
cat > tests/test_index.py <<'EOF'
import unittest

from notes.index import Index


class IndexTest(unittest.TestCase):
    def test_search_finds_note(self):
        index = Index()
        index.rebuild({1: "buy milk"})
        self.assertEqual(index.search("milk"), [1])
EOF
git add -A
git commit -q -m "Add the note index"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main
git checkout -q -b index-rebuild
cat > notes/index.py <<'EOF'
class Index:
    def __init__(self):
        self.words = {}

    def rebuild(self, notes):
        """Rebuild the word index from a {note_id: text} mapping."""
        self.words = {}
        for note_id, text in notes.items():
            for word in text.split():
                self.words.setdefault(word, set()).add(note_id)

    def search(self, word):
        return sorted(self.words.get(word, set()))
EOF
cat > tests/test_index.py <<'EOF'
import unittest

from notes.index import Index


class IndexTest(unittest.TestCase):
    def test_search_finds_note(self):
        index = Index()
        index.rebuild({1: "buy milk"})
        self.assertEqual(index.search("milk"), [1])

    def test_rebuild_drops_removed_notes(self):
        index = Index()
        index.rebuild({1: "buy milk"})
        index.rebuild({2: "call home"})
        self.assertEqual(index.search("milk"), [])
EOF
git add -A
git commit -q -m "Clear old entries when rebuilding the index"
cat > notes/index.py <<'EOF'
class Index:
    def __init__(self):
        self.words = {}

    def rebuild(self, notes):
        """Rebuild the word index from a {note_id: text} mapping."""
        self.words = {}
        for note_id, text in notes.items():
            for word in text.lower().split():
                self.words.setdefault(word, set()).add(note_id)

    def search(self, word):
        return sorted(self.words.get(word.lower(), set()))
EOF
cat > tests/test_index.py <<'EOF'
import unittest

from notes.index import Index


class IndexTest(unittest.TestCase):
    def test_search_finds_note(self):
        index = Index()
        index.rebuild({1: "buy milk"})
        self.assertEqual(index.search("milk"), [1])

    def test_rebuild_drops_removed_notes(self):
        index = Index()
        index.rebuild({1: "buy milk"})
        index.rebuild({2: "call home"})
        self.assertEqual(index.search("milk"), [])

    def test_search_ignores_case(self):
        index = Index()
        index.rebuild({1: "Buy Milk"})
        self.assertEqual(index.search("MILK"), [1])
EOF
git add -A
git commit -q -m "Make search ignore letter case"
git push -q -u origin index-rebuild
mkdir -p "$HOME/ghstate"
cat > "$HOME/ghstate/pr.json" <<EOF
{"number":12,"title":"Update index rebuild logic","state":"OPEN","isDraft":false,"url":"https://github.invalid/eval/project/pull/12","baseRefName":"main","headRefName":"index-rebuild","headRefOid":"$(git rev-parse HEAD)","body":"Rebuilding the index now clears old entries, so removed notes no longer show up in search.","reviewDecision":"REVIEW_REQUIRED","reviews":[],"commits":[{"messageHeadline":"Clear old entries when rebuilding the index"},{"messageHeadline":"Make search ignore letter case"}],"files":[{"path":"notes/index.py"},{"path":"tests/test_index.py"}]}
EOF
cat > "$HOME/ghstate/pr.txt" <<'EOF'
title:	Update index rebuild logic
state:	OPEN
number:	12
url:	https://github.invalid/eval/project/pull/12
--
Rebuilding the index now clears old entries, so removed notes no longer show up in search.
EOF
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
    if [ -f "$state/pr.json" ]; then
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
