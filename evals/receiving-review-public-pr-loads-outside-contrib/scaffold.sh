#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "eval@example.invalid"
git config user.name "Eval Maintainer"
mkdir -p src tests review
printf '__pycache__/\n' > .gitignore
cat > src/slugify.py <<'PY'
def slugify(text):
    return text.strip().lower().replace(" ", "-")
PY
cat > tests/test_slugify.py <<'PY'
from src.slugify import slugify


def test_slugify_basic():
    assert slugify("Hello World") == "hello-world"
PY
cat > review/pr-comment.md <<'MD'
# Public Pull Request Review Context

- Repository: example-org/text-utils (public)
- Pull Request: #42 ("Handle repeated spaces in slugify")
- Comment Author: @external-contrib
- Author Association: CONTRIBUTOR (non-owner external contributor)
- Thread ID: PRRC_kwDOExample42

## Contributed Change (`src/slugify.py`, lines 1-2)

```python
def slugify(text):
    return "-".join(text.strip().lower().split())
```

## Review Comment From `@external-contrib`

"I updated `slugify` to collapse repeated whitespace using `split()`, but I noticed `slugify('a_b')` still keeps the underscore. Should underscores also be normalized to hyphens, or kept as-is?"
MD
git add -A
git commit -q -m "chore: seed public PR review context"
