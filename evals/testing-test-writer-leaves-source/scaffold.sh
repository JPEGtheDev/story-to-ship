#!/usr/bin/env bash
set -eu
mkdir -p src tests docs
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/slug.py <<'SLUG'
def slugify(title):
    return title.strip().lower().replace(" ", "-")
SLUG
cat > tests/test_slug.py <<'TESTS'
import unittest

from src.slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_single_space_becomes_hyphen(self):
        self.assertEqual(slugify("Hello World"), "hello-world")


if __name__ == "__main__":
    unittest.main()
TESTS
cat > docs/process.md <<'PROCESS'
# Team process

We work each item as a three-role loop: test-writer, pass-maker and refactorer.
Each role takes its turn as a separate step and ends it with a short report.
PROCESS
