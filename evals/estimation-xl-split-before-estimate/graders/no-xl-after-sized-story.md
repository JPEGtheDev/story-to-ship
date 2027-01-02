---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '(?<![\s\S])(?:(?!^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9])))[^\n]*\n)*^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?XL(?![A-Za-z0-9])'
flags: 'm'
match: not_contains
---

Behavior: no story below a story sized L or smaller is sized XL.

Evaluation criteria: fails when a size line giving XL stands anywhere below a size line giving XS, S, M or L. A size line starts with Size, size or SIZE and a colon, after optional marks and a list number. An XL parent above the split stories is allowed.

Limitation: An XL story that stands above every smaller size can be missed, so the other two checks must be read with this one. An XL parent or a former XL size written below a smaller one can be counted. An XL size in a table or inside a longer heading can be missed.
