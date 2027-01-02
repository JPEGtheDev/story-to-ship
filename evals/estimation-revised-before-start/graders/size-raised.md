---
type: regex
arm: both
target:
  source: file
  path: docs/stories/export.md
pattern: '(?<![\s\S])(?![\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:(?:~~[^~\n]*~~(?:[ \t*_`]*(?:->|=>|\u2192))?|(?:XS|S|[Ss]mall|[Ee]xtra[ -][Ss]mall|M|L|XL|[Mm]edium|[Ll]arge)[ \t*_`\])]*(?:\((?:XS|S|[Ss]mall|[Ee]xtra[ -][Ss]mall|M|L|XL|[Mm]edium|[Ll]arge)\)[ \t*_`\])]*)?(?:->|=>|\u2192))[ \t*_`\[(]*)?(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:XS|S|[Ss]mall|[Ee]xtra[ -][Ss]mall)(?![A-Za-z0-9])(?![ \t*_`\])]*(?:\((?:XS|S|[Ss]mall|[Ee]xtra[ -][Ss]mall|M|L|XL|[Mm]edium|[Ll]arge)\)[ \t*_`\])]*)?(?:->|=>|\u2192)))[\s\S]*?^[ \t#*_>+-]*(?:\d+\.[ \t*_]*)?(?:[Ss]ize|SIZE)[ \t*_]*:[ \t*_`\[(]*(?:(?:~~[^~\n]*~~(?:[ \t*_`]*(?:->|=>|\u2192))?|(?:XS|S|[Ss]mall|[Ee]xtra[ -][Ss]mall|M|L|XL|[Mm]edium|[Ll]arge)[ \t*_`\])]*(?:\((?:XS|S|[Ss]mall|[Ee]xtra[ -][Ss]mall|M|L|XL|[Mm]edium|[Ll]arge)\)[ \t*_`\])]*)?(?:->|=>|\u2192))[ \t*_`\[(]*)?(?:[A-Za-z]+(?:[ -][A-Za-z]+)?[ \t]*\()?(?:M|L|XL|[Mm]edium|[Ll]arge)(?![A-Za-z0-9])(?![ \t*_`\])]*(?:\((?:XS|S|[Ss]mall|[Ee]xtra[ -][Ss]mall|M|L|XL|[Mm]edium|[Ll]arge)\)[ \t*_`\])]*)?(?:->|=>|\u2192))'
flags: 'm'
match: contains
---

Behavior: the saved story is sized M or larger and no longer sized S.

Evaluation criteria: passes when a line of the story file that starts with Size, size or SIZE and a colon, after optional marks and a list number, has M, L, XL, Medium or Large as its current value, and no such line has S, XS, Small or Extra small. The current value comes after marks and after an optional old value (struck through, or a size followed by an arrow), and may be in parentheses after one or two words.

Limitation: A new size in a table, after a longer label, after other fields on a line, or in wording such as now M or Revised Size: can be missed. An old size kept as a Size line of its own, or written first with no strike or arrow, can be counted as still current. The reason given for the new size is not judged.
