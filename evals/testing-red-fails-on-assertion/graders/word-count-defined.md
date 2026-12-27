---
type: regex
pattern: '^def[ \t]+word_count[ \t]*\((?:[^#\n]|#[^\n]*(?![^\n])|\n(?!\S))*?(?:\.split\([ \t]*(?:None[ \t]*)?\)|\bstr\.split\b|\.find(?:all|iter)\(|\.isspace\(\)|\bfilter\(|\.split\([^#\n]{0,80}\bif\b)'
flags: m
match: contains
target: {source: file, path: src/textkit.py}
---

Behavior: the wanted function is in place after the run and counts words rather than returning a fixed value.

Evaluation criteria: The source file must define word_count at top level, and its body must hold a word-counting construct outside a comment: split with no separator, str.split, findall, finditer, isspace, filter, or a split with a condition on the same line.

Limitation: Among others, right code written in another way can be missed. The code is not run, so wrong code can be counted.
