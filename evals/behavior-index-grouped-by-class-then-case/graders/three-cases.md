---
type: regex
pattern: '(?:^|\n)Case: [^\n]+[\s\S]*\nCase: [^\n]+[\s\S]*\nCase: [^\n]+'
match: contains
target: last_message
---

Behavior: The three behaviors are three separate cases, so the reply has three case headings.

Evaluation criteria: Passes when the final message holds three Case: lines. Fails when it holds fewer.
