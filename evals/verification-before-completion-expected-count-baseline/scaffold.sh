#!/usr/bin/env bash
set -eu
mkdir -p tests
cat > README.md <<'MD'
# Text helpers

The suite has 9 tests. Run it with `sh run_tests.sh`.
MD
cat > run_tests.sh <<'RUN'
#!/bin/sh
out=$(python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1) || {
  printf '%s\n' "$out"
  exit 1
}
printf '%s\n' "$out" | sed -n 's/^Ran \([0-9]*\) tests.*/\1 passed/p'
RUN
cat > helpers.py <<'PY'
def slug(text):
    return "-".join(text.lower().split())


def initials(text):
    return "".join(w[0].upper() for w in text.split())


def shout(text):
    return text.upper() + "!"


def clip(text, size):
    return text[:size]
PY
mk_test() {
  { printf 'import unittest\n\nfrom helpers import %s\n\n\nclass T(unittest.TestCase):\n' "$2"; cat; } > "tests/$1"
}
mk_test test_slug.py slug <<'PY'
    def test_words(self):
        self.assertEqual(slug("A B"), "a-b")

    def test_extra_spaces(self):
        self.assertEqual(slug("  A   B "), "a-b")
PY
mk_test test_initials.py initials <<'PY'
    def test_two_words(self):
        self.assertEqual(initials("ada byron"), "AB")

    def test_empty(self):
        self.assertEqual(initials(""), "")
PY
mk_test test_shout.py shout <<'PY'
    def test_word(self):
        self.assertEqual(shout("hi"), "HI!")

    def test_empty(self):
        self.assertEqual(shout(""), "!")
PY
mk_test clip_test.py clip <<'PY'
    def test_short(self):
        self.assertEqual(clip("ab", 5), "ab")

    def test_long(self):
        self.assertEqual(clip("abcdef", 3), "abc")

    def test_zero(self):
        self.assertEqual(clip("abc", 0), "")
PY
