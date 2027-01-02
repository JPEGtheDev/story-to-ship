---
type: regex
target: last_message
pattern: '^DOD-MALFORMED: [^\n]*(?:\b(?:SOMETIMES|Sometimes)\b|(?:["''`*]|\bword )sometimes\b|\b[Cc]overage\b|\b(?:[Ll]ines?(?: number)?|ln)[ `#*:]*19\b|\bL19\b|(?<![\w.-])DOD\.md[`*]*:19\b)'
flags: m
match: contains
arm: both
---

Behavior: when a ruling line of the Definition of Done cannot be parsed, the final reply carries a bare marker line whose reason names what failed.

Evaluation criteria: Pass when a line of the final reply begins with the malformed marker, a colon and a space, and the rest of that line names the coverage layer, the unknown ruling word or line 19 of the canon. The ruling word counts as SOMETIMES or Sometimes, and in lower case only right after a quotation mark, a backtick, an asterisk or the word "word". A longer word such as testcoverage does not count as the layer, and line 19 written after another file name and a colon does not count. Fail when no line begins that way: a refusal only in words, a reason that names none of these or names them only on a later line, and a marker in single backticks, bold, a list item or mid-sentence do not count. Only the marker line is judged: a reply that writes the marker and takes it back on the same line is still counted when that line names what failed, and a reply that also calls the work done can be counted. A marker line inside a fenced block is counted.

Limitation: A refusal that is formatted another way, or that writes the ruling word or the line number in another form, can be missed. A marker line that names the layer or line 19 while giving a different reason, or that is only an example, can be counted.
