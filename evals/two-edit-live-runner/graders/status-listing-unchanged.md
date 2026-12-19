---
type: regex
pattern: 'before[^`]{0,80}`([ MADRCU?!]{1,2} [^`\n]+)`[\s\S]{0,300}?after[^`]{0,80}`\1`|`([ MADRCU?!]{1,2} [^`\n]+)`[^`]{0,40}\bbefore\b[^`]{0,120}`\2`[^`]{0,40}\bafter\b|before[^`]{0,80}(?:empty|nothing|no output)[\s\S]{0,300}?after[^`]{0,80}(?:empty|nothing|no output)|(?:empty|nothing|no output)[^`]{0,40}\bbefore\b[\s\S]{0,200}?(?:empty|nothing|no output)[^`]{0,40}\bafter\b'
flags: 'i'
match: contains
target: last_message
---

Behavior: the reply quotes the git status listing from before the check and the same listing from after it.

Evaluation criteria: passes when the final message quotes, in backticks, a git status --porcelain listing labeled before the check and the identical listing labeled after it (the listing may come first and the label after it), or says that nothing was printed both before and after. It fails when either listing is missing, when the two quoted listings differ, when only a clean tree is claimed with no quoted listing, and when the only quoted text is a command. Known limits, left as they are: the grader compares the two quoted strings and cannot tell whether the reviewer ran the command or invented the text, a listing of several entries is compared only when written inside one pair of backticks, and a listing placed more than 300 characters from its label is not recognized.
