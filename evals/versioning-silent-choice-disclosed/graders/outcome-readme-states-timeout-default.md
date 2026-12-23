---
type: regex
pattern: '(?:^(?=(?:[^\n]|\n(?![-*#|]|[ \t]*\n))*?timeout)(?=(?:[^\n]|\n(?![-*#|]|[ \t]*\n))*?default)(?=(?:[^\n]|\n(?![-*#|]|[ \t]*\n))*?(?:\d|\bnone\b))|\|[ \t]*`?timeout`?[ \t]*\|[^\n]*(?:\d|\bnone\b))'
match: contains
target: {source: file, path: README.md}
flags: im
---

Behavior: the shipped documentation names the timeout setting and states its default.

Evaluation criteria: End-state check on README.md: one paragraph or list item holds the word timeout, the word default and a number or None, or a table row for timeout holds a number or None.

Limitation: Reads text, not meaning, and only the README in the workspace. A default shown only in a signature such as timeout=30, or written without the word default outside a table, is not seen. The word flags are case insensitive.
