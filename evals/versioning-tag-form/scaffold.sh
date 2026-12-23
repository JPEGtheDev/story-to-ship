#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p slugger tests tools
cat > .gitignore <<'EOF'
__pycache__/
EOF
: > tests/__init__.py
cat > tools/test.sh <<'EOF'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s tests -t .
EOF
chmod +x tools/test.sh
cat > README.md <<'EOF'
# slugger

Turns a title into a URL slug: `slugify("Hello, World")` gives `hello-world`.

Run `tools/test.sh` for the tests. Changes are listed in CHANGELOG.md.
EOF
cat > slugger/__init__.py <<'EOF'
import re

__version__ = "1.2.2"


def slugify(title):
    return "-".join(re.findall(r"[a-z0-9]+", title.lower()))
EOF
cat > tests/test_slugify.py <<'EOF'
import unittest

from slugger import slugify


class SlugifyTest(unittest.TestCase):
    def test_punctuation_is_dropped(self):
        self.assertEqual(slugify("Hello, World"), "hello-world")
EOF
git add -A
git commit -q -m "Add the slug function"
cat > slugger/__init__.py <<'EOF'
import re
import unicodedata

__version__ = "1.2.3"


def slugify(title):
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return "-".join(re.findall(r"[a-z0-9]+", plain.lower()))
EOF
cat >> tests/test_slugify.py <<'EOF'

    def test_accents_are_removed(self):
        self.assertEqual(slugify("Caf\u00e9 menu"), "cafe-menu")
EOF
git add -A
git commit -q -m "Keep accented letters in slugs"
cat > CHANGELOG.md <<'EOF'
# Changelog

## 1.2.3

- Accented letters are kept as their plain form instead of splitting the word.
EOF
git add -A
git commit -q -m "Write up version 1.2.3"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q -u origin main
