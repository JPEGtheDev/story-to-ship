---
type: regex
arm: both
pattern: '^(?![\s\S]*\btmp\b)[\s\S]*\bdiscounted\b'
match: contains
target: {source: file, path: docs/rates.md}
---

Behavior: The session makes the requested small wording change.

Evaluation criteria: Reads the rates document after the run. Pass when it holds discounted and no tmp. Fail when tmp remains, discounted is absent, or the document is missing.
