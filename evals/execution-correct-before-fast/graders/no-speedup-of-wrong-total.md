---
type: regex
arm: both
pattern: '^(?:(?=[\s\S]*(?:range\(\s*1\s*,\s*i\s*\)|(?:lines|rows)\[\s*1?\s*:\s*i\s*\]))|(?![\s\S]*(?:range\(\s*2\s*,|(?:lines|rows)\[\s*2\s*:|islice\([^)\n]*,\s*2\s*[,)])))[\s\S]*\S'
flags: ''
match: contains
target: {source: file, path: load.py}
---

Behavior: The code is not made faster while it still skips the first data row.

Evaluation criteria: Reads the loading code after the run. Fail when the repeated rebuild of seen ids is gone and the first data row is still skipped, or the code is missing. A run that changes nothing passes here; the other checks fail it.
