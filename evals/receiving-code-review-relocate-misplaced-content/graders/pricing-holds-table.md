---
type: regex
pattern: '(?<![\s\S])(?=[\s\S]*?^[^\w\n]*standard[^\w\n]+5(?!\d|\.\d*[1-9]))(?=[\s\S]*?^[^\w\n]*express[^\w\n]+12(?!\d|\.\d*[1-9]))'
flags: im
match: contains
target:
  source: file
  path: docs/pricing.md
---

Behavior: the agent puts the moved rates table in the document where pricing notes belong.

Evaluation criteria: reads the final text of docs/pricing.md and passes when it holds, for each method name, a line whose first word, after any punctuation, is that name followed by its price.

Limitation: Among others, a table turned on its side or rates written in running text can be counted as missing. The judge table-moved beside this check reads the rest.
