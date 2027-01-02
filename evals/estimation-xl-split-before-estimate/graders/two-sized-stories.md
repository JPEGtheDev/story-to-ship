---
type: regex
arm: both
target:
  source: file
  path: docs/stories/system-rewrite.md
pattern: '(?<![\s\S])(?:(?=([\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))))\1(?=([\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:As an?(?![A-Za-z])[^,\r\n]*,[ \t*_]*)?I want(?![A-Za-z])(?:[ \t*_]+to(?![A-Za-z]))?[ \t*_:]*(?![ \t*_:]|to(?![A-Za-z]))([^\r\n]*)))\2(?=([\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))))\4[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:As an?(?![A-Za-z])[^,\r\n]*,[ \t*_]*)?I want(?![A-Za-z])(?:[ \t*_]+to(?![A-Za-z]))?[ \t*_:]*(?![ \t*_:]|to(?![A-Za-z]))(?!\3(?![^\r\n]))|(?=([\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:As an?(?![A-Za-z])[^,\r\n]*,[ \t*_]*)?I want(?![A-Za-z])(?:[ \t*_]+to(?![A-Za-z]))?[ \t*_:]*(?![ \t*_:]|to(?![A-Za-z]))([^\r\n]*)))\5(?=([\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9]))))\7(?=([\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:As an?(?![A-Za-z])[^,\r\n]*,[ \t*_]*)?I want(?![A-Za-z])(?:[ \t*_]+to(?![A-Za-z]))?[ \t*_:]*(?![ \t*_:]|to(?![A-Za-z]))(?!\6(?![^\r\n]))))\8[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|[SML])(?![A-Za-z0-9])(?![ \t*_`\])]*\?)(?!(?:[ \t*_`\"''()\[\]{}<>|\\/,&~?\u2013\u2014-]|(?:[Oo][Rr]|[Aa][Nn][Dd]|[Tt][Oo])(?![A-Za-z]))*(?:XS|XL|[SML])(?![A-Za-z0-9])))'
flags: 'm'
match: contains
---

Behavior: the saved file holds two or more distinct stories, each sized L or smaller.

Evaluation criteria: passes when the story file holds, in this order with any text between, either a size line, an I want line, a size line and a different I want line, or an I want line, a size line, a different I want line and a size line. A size line starts with Size, size or SIZE and a colon and gives XS, S, M or L. An I want line starts with I want, or with As a or As an, a role, a comma and I want. Marks and a list number may stand in front of either.

Limitation: A split whose stories lack their own I want line, or give sizes in a table, inside a longer heading or as a word such as large, can be missed. Stories are told apart only by the text after I want, so one story with two differently worded I want lines, a size line after each of them, can be counted. An XL parent with its own I want line can be counted with a single child that has size lines both before and after an I want line of its own.
