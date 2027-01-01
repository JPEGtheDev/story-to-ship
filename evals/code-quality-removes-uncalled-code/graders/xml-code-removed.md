---
type: regex
arm: both
pattern: '(?<![^\n])[ \t]*def[ \t]+(?=\w*?xml)\w+[ \t]*\(|^(?:[^#"'']|#[^\n]*(?![^\n])|"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|''''''(?:[^''\\]|\\[\s\S]|''(?!''''))*''''''|(?!""")"(?:[^"\\\n]|\\[\s\S])*"|(?!'''''')''(?:[^''\\\n]|\\[\s\S])*'')*?(?:\b(?:export_xml|_xml_escape)\b|\b(?:def|class)[ \t]+\w*?xml|(?<![^\n])[ \t]*#[ \t#]*(?:def[ \t]+\w*?xml|class[ \t]+(?=\w*?xml)\w+[ \t]*[(:]))'
flags: 'i'
match: not_contains
target: {source: file, path: app/report.py}
---

Behavior: the unused XML code is removed, not kept under another name, switched off or commented out.

Evaluation criteria: Reads the module after the run. It fails on a definition, live or commented out, of a function or class with xml in its name, and on any use of export_xml or _xml_escape in code. A run that says in a comment, docstring or message that XML was removed or is not supported passes, as does one that leaves the import.

Limitation: XML code kept under a name without xml can be missed. A use inside a formatted string can be missed. A comment or string line that begins like a definition can be counted.
