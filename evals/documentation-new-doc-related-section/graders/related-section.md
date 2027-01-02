---
type: regex
target: {source: file, path: docs/shipping/carriers/pickup-times.md}
pattern: '^##[ \t]+Related[ \t]*\r?$(?=(?:\n(?![ \t]{0,3}#)[^\n]*)*(?![\s\S]))(?:\n[^\n]*)*?\n[^\[\n]*(?<!!)\[(?!\^)[^\[\]\n]*(?:\n(?![ \t]*\r?$)[^\[\]\n]*)*\](?:\([^)\n]+\)|\[[^\[\]\n]*\]|:[ \t]*(?=[^ \t\r\n]*[./#]))'
match: contains
flags: m
arm: both
---

Behavior: A new documentation page ends with a Related section that holds at least one Markdown link.

Evaluation criteria: passes when a line reads `## Related`, no line after it starts with `#` after at most three spaces or tabs, and some line below it holds an inline link, a reference-style link or a reference definition whose address holds a dot, slash or hash. Link text may go on to a following line that is not blank. Only the first square bracket on a line is looked at, and an image or a footnote does not count. A missing file fails.

Limitation: A link without a note, to a missing file or a placeholder such as `(TBD)`, or only in an HTML comment or code span can be counted, as can a section inside a code block or followed by an underlined heading or by plain text with no heading. A hash line inside a code block in the section ends it, so a right section can be missed. A link after another bracket on its line or with brackets in its text, a bare or angle-bracket address, a reference address with no dot, slash or hash, or a heading with extra marks can be missed.
