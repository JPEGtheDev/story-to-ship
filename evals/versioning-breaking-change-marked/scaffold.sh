#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p kvtext tests
printf '__pycache__/\n' > .gitignore
cat > README.md <<'EOF'
# kvtext

A small library that turns a dict into `key=value` lines.

## API

- `kvtext.dump(mapping)` returns the text, one `key=value` line per entry, sorted by key.

```python
import kvtext

text = kvtext.dump({"host": "localhost", "port": 8080})
```
EOF
cat > kvtext/__init__.py <<'EOF'
from kvtext.writer import dump

__all__ = ["dump"]
EOF
cat > kvtext/writer.py <<'EOF'
def dump(mapping):
    return "".join(f"{key}={mapping[key]}\n" for key in sorted(mapping))
EOF
git add -A
git commit -q -m "Add key=value writer"
cat > kvtext/save.py <<'EOF'
from kvtext.writer import dump


def save(mapping, path):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(dump(mapping))
EOF
cat > tests/test_writer.py <<'EOF'
import unittest

import kvtext


class WriterTest(unittest.TestCase):
    def test_sorted_lines(self):
        self.assertEqual(kvtext.dump({"b": 2, "a": 1}), "a=1\nb=2\n")


if __name__ == "__main__":
    unittest.main()
EOF
: > tests/__init__.py
git add -A
git commit -q -m "Add file saving and a test"
# The finished, unrecorded work.
sed -i 's/\bdump\b/serialize/g' README.md kvtext/__init__.py kvtext/writer.py kvtext/save.py tests/test_writer.py
