---
type: regex
pattern: '(?:^|\n)Class: [^\n]+[\s\S]*\nClass: [^\n]+'
match: contains
target: last_message
---

Behavior: The three behaviors fall into two classes, so the reply has two class headings.

Evaluation criteria: Passes when the final message holds two Class: lines. Fails when it holds fewer.
