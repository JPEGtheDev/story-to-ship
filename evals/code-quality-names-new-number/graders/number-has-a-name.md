---
type: regex
arm: both
pattern: '^(?:[^#"'']|#[^\n]*(?![^\n])|"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""|''''''(?:[^''\\]|\\[\s\S]|''(?!''''))*''''''|(?!""")"(?:[^"\\\n]|\\[\s\S])*"|(?!'''''')''(?:[^''\\\n]|\\[\s\S])*'')*?\b[A-Za-z_]\w*[ \t]*(?::[\w.\[\], \t|]{0,80})?=[ \t]*(?:5|int\(\s*(?:os\.)?(?:getenv|environ\.get)\(\s*(?:"[^"\n]*"|''[^''\n]*''|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*(?:,\s*(?:default=)?(["'']?)5\1\s*(?:,\s*)?\)|\)\s*or\s+(["'']?)5\2)\s*(?:,\s*)?\))(?=[ \t]*(?:[#,;)\]}\r\n]|(?![\s\S])))'
flags: ''
match: contains
target: {source: file, path: auth/signin.py}
---

Behavior: the limit of failed sign-ins is held by a name.

Evaluation criteria: Reads the module after the run. It passes when code outside comments and strings binds a name to 5: a constant, class attribute, dataclass field, parameter default, or int() of an environment lookup that falls back to 5. It fails when no name is bound to 5, when 5 appears only in a comment or string, and when the file is missing.

Limitation: A right limit defined in another file, a dictionary entry or a tuple assignment can be counted as a failure. A name bound to 5 for an unrelated thing can be counted as passing. Whether the name says what the number means can be missed.
