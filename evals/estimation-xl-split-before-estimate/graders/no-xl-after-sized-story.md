---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '(?<![\s\S])(?:(?!^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9])))[^\n]*\n)*^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))[\s\S]*?^(?:(?![ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:)[^|\n]*\|)*[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:(?:XS|[SML])(?![A-Za-z0-9])(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*)*XL(?![A-Za-z0-9])'
flags: 'm'
match: not_contains
---

Behavior: no story below a story sized L or smaller is sized XL.

Evaluation criteria: fails when a size line giving XL, alone or directly after other sizes as in L-XL, stands anywhere below a size line giving XS, S, M or L with neither a question mark nor a second size directly behind it. A size line starts with Size, size or SIZE and a colon, after optional marks and a list number, or has that label after a "|"; the first such label on a line is the one read. An XL parent above the split stories is allowed.

Limitation: XL stories above every smaller size are counted as the parent, so they can be missed. An XL parent or a former XL size written below a smaller one can be counted. An XL size in a table cell without a colon, inside a longer heading or after a size word, as in Large or XL, can be missed.
