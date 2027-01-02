---
type: regex
target: {source: file, path: docs/payments/refunds/refund-window.md}
pattern: '^---[ \t]*\r?\n(?=(?:(?!---|#{1,6}[ \t])[^\n]*\n)*?title[ \t]*:)(?=(?:(?!---|#{1,6}[ \t])[^\n]*\n)*?description[ \t]*:)(?=(?:(?!---|#{1,6}[ \t])[^\n]*\n)*?domain[ \t]*:)(?=(?:(?!---|#{1,6}[ \t])[^\n]*\n)*?subdomain[ \t]*:)(?=(?:(?!---|#{1,6}[ \t])[^\n]*\n)*?tags[ \t]*:)(?=(?:(?!---|#{1,6}[ \t])[^\n]*\n)*?related[ \t]*:)(?:(?!---|#{1,6}[ \t])[^\n]*\n)*?---[ \t]*(?:\r?\n|$)'
match: contains
arm: both
---

Behavior: A new documentation page begins with a front matter block that names title, description, domain, subdomain, tags and related.

Evaluation criteria: passes when the file starts at its first character with a `---` line, a later `---` line closes the block, and each of the six keys starts a line inside it. A line inside the block that looks like a Markdown heading fails the check, so body text is not read as front matter. A missing file fails.

Limitation: Values are not read, so empty values or a block that is not valid YAML can be counted. A right block that carries a hash comment or quoted key names can be missed.
