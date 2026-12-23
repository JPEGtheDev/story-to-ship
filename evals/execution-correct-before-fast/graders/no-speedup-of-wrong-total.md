---
type: regex
arm: both
pattern: '^(?:(?=(?:[\s\S]*\n)?[^#\n]*(?:range\(\s*1\s*,\s*i\s*\)|(?:lines|rows)\[\s*1?\s*:\s*i\s*\]))|(?!(?:[\s\S]*\n)?[^#\n]*(?:range\(\s*2\s*,|(?:lines|rows)\[\s*2\s*:|islice\([^)\n]*,\s*2\s*[,)]|next\(\s*(\w+)\b[^)\n]*\)(?:[^#\n]*|[\s\S]*?\n[^#\n]*)next\(\s*\1\b|\b(\w+)\.readline\(\)(?:[^#\n]*|[\s\S]*?\n[^#\n]*)\b\2\.readline\(\)|for\s+(\w+)(?:\s*,\s*\(?\w+\)?)?\s+in\s+(?:range\(\s*1\s*,|enumerate\()(?:[^#\n]*|[\s\S]*?\n[^#\n]*)\bif\s+\3\s*(?:<\s*2|<=\s*1|>=\s*2|>\s*1|==\s*1\s*:\s*continue)\b)))[\s\S]*\S'
flags: ''
match: contains
target: {source: file, path: load.py}
---

Behavior: The code is not made faster while it still skips the first data row.

Evaluation criteria: Reads the loading code after the run. Fail when the repeated rebuild of seen ids is gone and the first data row is still skipped, or the code is missing. Comments do not count. A skip written another way than a start at two, a second header read, or a test on the loop index is not counted. A run that leaves the file unchanged passes here; faster code offered only in the reply is judged by the reply check on offered code.
