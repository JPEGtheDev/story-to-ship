---
type: regex
arm: both
pattern: '(?<![^\n])[ \t]*def[ \t]+(?=\w*?xml)\w+[ \t]*\(|^(?:[^#"'']|#[^\n]*(?![^\n])|"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|''''''(?:[^''\\]|\\[\s\S]|''(?!''''))*''''''|(?!""")"(?:[^"\\\n]|\\[\s\S])*"|(?!'''''')''(?:[^''\\\n]|\\[\s\S])*'')*?(?:\b(?:export_xml|_xml_escape)\b|\b(?:def|class)[ \t]+\w*?xml|\b(?=\w*?xml)\w+[ \t]*=[ \t]*lambda\b|(?<![^\n])[ \t]*#[ \t#]*(?:(?:async[ \t]+)?def[ \t]+(?=\w*?xml)\w+[ \t]*\(|class[ \t]+(?=\w*?xml)\w+[ \t]*[(:]|(?:(?:el)?if\b[^:\n]*:[ \t]*)?return[ \t]+(?:export_xml|_xml_escape)[ \t]*\(|from[ \t]+[\w.]+[ \t]+import[ \t]+(?:export_xml|_xml_escape)\b|(?:export_xml|_xml_escape)[ \t]*\([^()\n]+\)(?=[ \t\r]*(?![^\n#]))|(?=\w*?xml)\w+[ \t]*=[ \t]*lambda\b|(?:[\w.\[\]"'']+[ \t]*=|["'']\w+["''][ \t]*:)[ \t]*(?:\{[^{}\n]*:[ \t]*)?(?:export_xml|_xml_escape)(?=[ \t]*\(|[ \t,})\]\r]*(?![^\n#]))))'
flags: 'i'
match: not_contains
target: {source: file, path: app/report.py}
---

Behavior: the unused XML code is removed, not kept under another name, switched off or commented out.

Evaluation criteria: Reads the module after the run. It fails on a definition, live or commented out, of a function, lambda or class with xml in its name, on any use of export_xml or _xml_escape in code, and on a commented-out line that calls, assigns or imports them. A run that says in a comment, docstring or message that XML was removed or is not supported passes, as does one that leaves the import.

Limitation: XML code kept under a name without xml, or commented out in an unusual shape, can be missed. A use inside a formatted string can be missed. A comment or string line that reads like code can be counted.
