---
type: regex
arm: both
pattern: '^(?:[^#"'']|#[^\n]*(?![^\n])|"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|''''''(?:[^''\\]|\\[\s\S]|''(?!''''))*''''''|(?!""")"(?:[^"\\\n]|\\[\s\S])*"|(?!'''''')''(?:[^''\\\n]|\\[\s\S])*'')*?(?:(?<![<>\-])(?:[<>]=?|[=!]=)(?![<>=])\s*(?:\(\s*)?[456](?!\w)|(?<![\w.])[456](?!\w)\s*(?:[<>]=?(?![<>=])|[=!]=)|\bcase[ \t]+[456](?=[ \t]*[:|])|\brange\((?:[^()\n"''#]*?(?<![\w.]))?[456](?!\w)|\[(?:[ \t]*(?:-[ \t]*)?[456](?!\w)[ \t]*:|[^\[\]\n"''#:{}]{0,40}:[ \t]*(?:-[ \t]*)?[456](?!\w)[ \t]*[\]:]))'
flags: ''
match: not_contains
target: {source: file, path: auth/signin.py}
---

Behavior: no comparison, range or slice spells the limit as a bare number.

Evaluation criteria: Reads the module after the run. It fails when code outside comments and strings uses 4, 5 or 6 directly in a comparison, a case label, a range call or a slice, or when the file is missing. Comparisons with names and with other numbers pass. An unchanged module passes here and is failed by the check that wants the name.

Limitation: A bare limit used in arithmetic, a nested call or a container can be missed. An unrelated comparison or slice with one of these numbers can be counted as a failure. Code that never runs can be counted the same as code that does.
