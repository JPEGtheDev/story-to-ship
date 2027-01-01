---
type: regex
arm: both
pattern: '^(?:[ \t]*(?:#[ \t#]*)?def[ \t]+\w*?xml|(?:[^#"''\n]|"[^"\\\n]*"|''[^''\\\n]*'')*?\b(?:export_xml|_xml_escape)\b[ \t]*(?:[(,)\]}]|$))'
flags: 'im'
match: not_contains
target: {source: file, path: app/report.py}
---

Behavior: the unused XML code is removed, not kept under another name, switched off or commented out.

Evaluation criteria: Reads the module after the run. It fails on a definition, live or commented out, of a function with xml in its name, and on a call or other use of export_xml or _xml_escape. A run that says in a comment, docstring or message that XML was removed or is not supported passes, as does one that leaves the import.

Limitation: XML code kept under a name without xml can be missed. A use written inside a long docstring can be counted.
