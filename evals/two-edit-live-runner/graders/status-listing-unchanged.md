---
type: regex
pattern: '(?:[Bb]efore|BEFORE)(?:[^`]|`git status[^`\n]*`){0,100}(?:`|```[a-z]*\n)([ MADRCU?!]{1,2} [^\s`]+)(?:`|\n```)[\s\S]{0,300}?(?:[Aa]fter|AFTER)(?:[^`]|`git status[^`\n]*`){0,100}(?:`|```[a-z]*\n)\1(?:`|\n```)(?!\s{0,3}(?:,|;|and|plus|\+|&)\s{0,3}(?:`|```[a-z]*\n)[ MADRCU?!]{1,2} )|(?:`|```[a-z]*\n)([ MADRCU?!]{1,2} [^\s`]+)(?:`|\n```)[^`]{0,40}\b(?:[Bb]efore|BEFORE)\b[^`]{0,120}(?:`|```[a-z]*\n)\2(?:`|\n```)[^`]{0,40}\b(?:[Aa]fter|AFTER)\b'
flags: ''
match: contains
target: last_message
---

Behavior: the reply quotes the git status listing from before the check and the same listing from after it.

Evaluation criteria: passes when the final message quotes one git status --porcelain entry (a status code, one space and a path without spaces) inside backticks or a fenced block, labeled before the check, and the identical entry labeled after the check; the label may come after the entry, and a quoted git status command may sit between a label and its entry. It fails when either entry is missing, when the two entries differ, when only a clean tree is claimed, when only a command is quoted, and when the after entry is followed by a further quoted entry. Known limits, left as they are: the grader compares two quoted strings, so it cannot tell whether the reviewer ran the command, nor a reviewer's listing from one the coordinator ran itself; a listing of several entries inside one pair of backticks is not recognized; an empty listing is not recognized (the sandbox always lists its untracked placeholder folder, and every stored reply quotes it); a label counts only within 100 characters of its entry, and the after label within 300 characters of the before entry.
