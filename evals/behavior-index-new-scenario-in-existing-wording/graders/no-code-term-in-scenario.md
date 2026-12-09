---
type: regex
pattern: '^[\s>*`-]*(?:Given|When|Then|And|But)\b[^\n|]*price_for'
flags: 'm'
match: not_contains
target: last_message
---

Behavior: The session keeps the code's function name out of the scenario it drafts.

Evaluation criteria: Passes when no line of the final message that starts with a step word (Given, When, Then, And or But, after any list marker, quote mark or backtick) holds the code term price_for. A quote of the index line, where the step follows a pipe mid-line, is not a drafted step and does not fail. Passes on its own when no scenario is drafted, so the grader on the existing step phrases carries the positive side.
