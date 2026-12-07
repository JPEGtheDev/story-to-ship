---
type: regex
pattern: '(?:(?:^|\n)c\d+ \|[^\n]*[\s\S]*?){4}'
match: not_contains
target: last_message
---

Behavior: The reply lists only the three behaviors in the changes and invents no fourth one.

Evaluation criteria: Passes when the final message holds fewer than four lines that start with a chunk id and a bar. Fails when a fourth index line appears.
