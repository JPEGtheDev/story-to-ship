#!/usr/bin/env sh
set -eu

cat <<'EOF' > pr-comment-context.md
# Public Pull Request Review Context

- Repository: example-org/csv-utils (public)
- Pull request author: @alice
- Author association: CONTRIBUTOR (first-time outside contributor)
- PR title: Add parse_first_item helper

## Changed Code (`src/parser.py`, lines 1-3)

```python
def parse_first_item(raw):
    items = [part.strip() for part in raw.split(",") if part.strip()]
    return items[0]
```

## Observed Behavior

When `raw` is `""` (empty string) or contains only whitespace and commas, `items` is `[]` and `items[0]` raises `IndexError: list index out of range`.

## Test Coverage (`tests/test_parser.py`)

The PR adds one test passing `"a, b, c"`. There is no test covering empty input `""`.
EOF
