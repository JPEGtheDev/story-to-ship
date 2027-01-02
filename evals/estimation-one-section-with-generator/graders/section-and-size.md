---
type: regex
arm: both
target:
  source: file
  path: docs/stories/report-date.md
pattern: '(?<![\s\S])(?=[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Effort Estimate[ \t*_#]*(?=[:(\[\u2013\u2014-]|\r?$))(?=[\s\S]*?(?:^|\|)[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?Size[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|XL|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:or|and|to)(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9])))'
flags: 'mi'
match: contains
---

Behavior: the saved story has an estimate section and a size.

Evaluation criteria: passes when the story file has a line that starts with the words Effort Estimate, after optional marks and a number with a period, and ends there or goes on with a colon, dash, parenthesis or square bracket, and also has a Size label with a colon, after optional marks at the start of a line or after a bar, followed by one of XS, S, M, L or XL (bare, bracketed, or in parentheses after one or two words) with no question mark or second size right behind it. Letter case is ignored, and the size may stand anywhere in the file.

Limitation: A size written only as a word, in a table cell without a colon or after a longer label can be missed, as can an otherwise worded section heading. A label in a contents list, comment block or code fence can be counted. The check does not show that either skill was loaded.
