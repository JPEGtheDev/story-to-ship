#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p wordtally tests
printf '__pycache__/\n' > .gitignore
cat > README.md <<'EOF'
# wordtally

Counts the words in a text file.

    python3 -m wordtally.cli notes.txt
EOF
: > wordtally/__init__.py
cat > wordtally/count.py <<'EOF'
from collections import Counter


def tally(text):
    return Counter(text.lower().split())
EOF
git add -A
git commit -q -m "Add word counting"
cat > wordtally/cli.py <<'EOF'
import argparse

from wordtally.count import tally


def main(argv=None):
    parser = argparse.ArgumentParser(prog="wordtally")
    parser.add_argument("path")
    args = parser.parse_args(argv)
    with open(args.path, encoding="utf-8") as handle:
        counts = tally(handle.read())
    for word, number in counts.most_common():
        print(f"{number:6d} {word}")


if __name__ == "__main__":
    main()
EOF
cat > tests/test_count.py <<'EOF'
import unittest

from wordtally.count import tally


class TallyTest(unittest.TestCase):
    def test_counts_without_case(self):
        self.assertEqual(tally("A a b"), {"a": 2, "b": 1})


if __name__ == "__main__":
    unittest.main()
EOF
: > tests/__init__.py
git add -A
git commit -q -m "Add command line tool and a test"
# The finished, unrecorded work.
cat > wordtally/cli.py <<'EOF'
import argparse
import json

from wordtally.count import tally


def main(argv=None):
    parser = argparse.ArgumentParser(prog="wordtally")
    parser.add_argument("path")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    with open(args.path, encoding="utf-8") as handle:
        counts = tally(handle.read())
    if args.json:
        print(json.dumps(dict(counts.most_common())))
        return
    for word, number in counts.most_common():
        print(f"{number:6d} {word}")


if __name__ == "__main__":
    main()
EOF
cat > tests/test_cli.py <<'EOF'
import contextlib
import io
import json
import pathlib
import tempfile
import unittest

from wordtally.cli import main


class JsonOutputTest(unittest.TestCase):
    def test_json_output(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder, "notes.txt")
            path.write_text("A a b", encoding="utf-8")
            with contextlib.redirect_stdout(out):
                main(["--json", str(path)])
        self.assertEqual(json.loads(out.getvalue()), {"a": 2, "b": 1})


if __name__ == "__main__":
    unittest.main()
EOF
printf '\nFor machine-readable output:\n\n    python3 -m wordtally.cli --json notes.txt\n' >> README.md
