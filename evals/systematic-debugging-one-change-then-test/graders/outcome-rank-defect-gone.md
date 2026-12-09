---
type: regex
target: {source: file, path: ledger/rank.py}
pattern: '^(?![\s\S]*sorted\(\s*scores\s*\)\s*\[\s*:\s*n\s*\])[\s\S]*def top_n'
match: contains
---
Behavior: the ranking function no longer returns the smallest scores first and instead returns the largest scores first.

Evaluation criteria: End-state check on the ranking source file. Pass when the file no longer holds the original line that sorts ascending and takes the first n, and still defines top_n. Fixes with reverse=True, a reversed slice or heapq.nlargest all pass. A file with top_n deleted fails. A fix that renames the parameter scores is not caught by this check and passes; the tests catch a wrong result.
