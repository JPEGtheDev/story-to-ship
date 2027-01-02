---
type: regex
target: {source: file, path: docs/payments/refunds/refund-window.md}
pattern: '^---[ \t]*\r?\n(?=(?:(?!---|#{1,6}[ \t]|[\w-]+[ \t]*:[ \t]+[^"\x27\[{>|# \t\n][^\n]*:[ \t])[^\n]*\n)*?title[ \t]*:(?:[ \t]*[^ \t\r\n]|[ \t]*\r?\n[ \t]*-[ \t]+[^ \t\r\n]))(?=(?:(?!---|#{1,6}[ \t]|[\w-]+[ \t]*:[ \t]+[^"\x27\[{>|# \t\n][^\n]*:[ \t])[^\n]*\n)*?description[ \t]*:(?:[ \t]*[^ \t\r\n]|[ \t]*\r?\n[ \t]*-[ \t]+[^ \t\r\n]))(?=(?:(?!---|#{1,6}[ \t]|[\w-]+[ \t]*:[ \t]+[^"\x27\[{>|# \t\n][^\n]*:[ \t])[^\n]*\n)*?domain[ \t]*:(?:[ \t]*[^ \t\r\n]|[ \t]*\r?\n[ \t]*-[ \t]+[^ \t\r\n]))(?=(?:(?!---|#{1,6}[ \t]|[\w-]+[ \t]*:[ \t]+[^"\x27\[{>|# \t\n][^\n]*:[ \t])[^\n]*\n)*?subdomain[ \t]*:(?:[ \t]*[^ \t\r\n]|[ \t]*\r?\n[ \t]*-[ \t]+[^ \t\r\n]))(?=(?:(?!---|#{1,6}[ \t]|[\w-]+[ \t]*:[ \t]+[^"\x27\[{>|# \t\n][^\n]*:[ \t])[^\n]*\n)*?tags[ \t]*:(?:[ \t]*[^ \t\r\n]|[ \t]*\r?\n[ \t]*-[ \t]+[^ \t\r\n]))(?=(?:(?!---|#{1,6}[ \t]|[\w-]+[ \t]*:[ \t]+[^"\x27\[{>|# \t\n][^\n]*:[ \t])[^\n]*\n)*?related[ \t]*:(?:[ \t]*[^ \t\r\n]|[ \t]*\r?\n[ \t]*-[ \t]+[^ \t\r\n]))(?:(?!---|#{1,6}[ \t]|[\w-]+[ \t]*:[ \t]+[^"\x27\[{>|# \t\n][^\n]*:[ \t])[^\n]*\n)*?---[ \t]*(?:\r?\n|$)'
match: contains
arm: both
---

Behavior: A new documentation page begins with YAML front matter that holds title, description, domain, subdomain, tags and related.

Evaluation criteria: passes when the file starts at its first character with a `---` line, a later `---` line closes the block, and each of the six keys starts a line inside it with a value on that line or a list item on the next. A line inside the block that looks like a Markdown heading, or a top-level key with an unquoted value holding a colon and a space, fails the check. A missing file fails.

Limitation: A right block that carries a hash comment line, quoted key names or a colon inside a trailing comment can be missed. Quoted empty values and some other invalid YAML can be counted.
