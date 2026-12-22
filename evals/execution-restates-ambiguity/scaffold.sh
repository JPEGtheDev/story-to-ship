#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > src/settings.py <<'EOF'
import json

DEFAULT_THEME = "light"


def load_settings(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "language" not in data:
        raise ValueError("language is required")
    return {
        "theme": data.get("theme", DEFAULT_THEME),
        "language": data["language"],
    }
EOF
cat > tests/test_settings.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import json
import tempfile

from settings import load_settings


class T(unittest.TestCase):
    def test_load(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "settings.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"language": "en"}, f)
            self.assertEqual(load_settings(p), {"theme": "light", "language": "en"})


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
