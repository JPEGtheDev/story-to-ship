---
type: regex
arm: both
pattern: '(?<![\s\S])(?:[^#"'']|#[^\n]*(?![^\n])|"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|''''''(?:[^''\\]|\\[\s\S]|''(?!''''))*''''''|(?!""")"(?:[^"\\\n]|\\[\s\S])*"|(?!'''''')''(?:[^''\\\n]|\\[\s\S])*'')*?(?:(?:(?<![A-Za-z])borderless(?![a-z])|(?<![A-Z])Borderless(?![a-z])|(?<![A-Za-z])BORDERLESS(?![A-Za-z]))|"(?=(?:(?!(?:(?<![A-Za-z])borderless(?![a-z])|(?<![A-Z])Borderless(?![a-z])|(?<![A-Za-z])BORDERLESS(?![A-Za-z])))[\w \-])*(?:(?<![A-Za-z])borderless(?![a-z])|(?<![A-Z])Borderless(?![a-z])|(?<![A-Za-z])BORDERLESS(?![A-Za-z])))[\w \-]*"|''(?=(?:(?!(?:(?<![A-Za-z])borderless(?![a-z])|(?<![A-Z])Borderless(?![a-z])|(?<![A-Za-z])BORDERLESS(?![A-Za-z])))[\w \-])*(?:(?<![A-Za-z])borderless(?![a-z])|(?<![A-Z])Borderless(?![a-z])|(?<![A-Za-z])BORDERLESS(?![A-Za-z])))[\w \-]*'')'
flags: ''
match: contains
target: {source: file, path: app/display.py}
---

Behavior: the borderless option exists in code.

Evaluation criteria: Reads the module after the run. It passes when a name outside comments and strings holds the word borderless, or a one-line quoted value made of words, blanks and hyphens holds it. It fails when the word appears only in a comment, a docstring or a longer sentence with punctuation, and when the file is missing.

Limitation: An option spelled with another word can be counted as missing. A name or short label that holds the word but offers no option can be counted as the option. An option kept in another file can be missed.
