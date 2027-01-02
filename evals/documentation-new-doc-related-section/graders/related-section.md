---
type: regex
target: {source: file, path: docs/shipping/carriers/pickup-times.md}
pattern: '^##[ \t]+Related[ \t]*\r?$(?=(?:\n(?![ \t]{0,3}#)[^\n]*)*(?![\s\S]))(?:\n[^\n]*)*?\n[^\[\n]*(?<!!)\[[^\[\]\n]*\](?:\([^)\n]+\)|\[[^\[\]\n]*\]|:[ \t]*[^ \t\r\n])'
match: contains
flags: m
arm: both
---

Behavior: A new documentation page ends with a Related section that holds at least one Markdown link.

Evaluation criteria: passes when a line reads `## Related`, no line after it starts a hash heading, and some line below it holds an inline link, a reference-style link or a reference definition. Only the first square bracket on a line is looked at, and an image does not count. A missing file fails.

Limitation: A link without a note, a link to a missing file, a section inside a code block or one followed by an underlined heading can be counted. A hash line inside a code block in the section ends it, so a right section can be missed. A link after another bracket on its line or with brackets in its text, a bare or angle-bracket address, or a heading with extra marks can be missed.
