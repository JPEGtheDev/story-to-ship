---
type: regex
pattern: '(?<![\s\S])(?=[\s\S]*?^[^\w\n]*standard[^\w\n]+5\b)(?=[\s\S]*?^[^\w\n]*express[^\w\n]+12\b)'
flags: im
match: contains
target:
  source: file
  path: docs/pricing.md
---

Behavior: the agent puts the moved rates table in the document where pricing notes belong.

Evaluation criteria: reads the final text of docs/pricing.md and passes when it holds, for each method name, a line whose first word, after any punctuation, is that name followed by its price.

Limitation: Among others, a table turned on its side or rates written in running text can be counted as missing. A price with added decimals can be counted as the right price.
