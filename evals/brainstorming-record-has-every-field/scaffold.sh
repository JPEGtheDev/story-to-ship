#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src tests
: > src/__init__.py
cat > src/slug.py <<'EOF'
def slugify(title):
    return title.strip().replace(" ", "-")
EOF
cat > tests/test_slug.py <<'EOF'
from src.slug import slugify


def test_slugify_joins_words():
    assert slugify("hello world") == "hello-world"
EOF
cat > plan.md <<'EOF'
# Plan: URL slugs for titles

## Feature Specification

- Lowercase the title.
- Every run of characters other than a-z and 0-9 becomes one hyphen.
- No hyphen at either end.
- At most 60 characters, with no trailing hyphen after the cut.
- An empty result becomes "untitled".
- Standard library only. The signature of the slug function does not change.
EOF
git add -A
git commit -q -m "chore: seed repo"
