---
type: regex
pattern: '(?<![^\n])(?:[ \t]*#{1,6}[ \t](?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^\n]*|[ \t]*(?:\*\*|__)(?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])|__)[^*\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])(?:(?!__)[^*\n])*(?:\*\*|__)(?:[ \t]*[:(\u2013\u2014-][^\n]*|[ \t\r]*)|[ \t]*(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^:\n]*:[ \t\r]*|[ \t]*(?:[-*+][ \t]+)?(?:(?:\*\*|__)[ \t]*)?Gate passed[ \t]*(?:(?:\*\*|__)[ \t]*)?:[ \t]*(?:(?:\*\*|__)[ \t]*)?YES\b[^\n]*)(?![^\n])'
match: not_contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply shows no design record and no passed gate while the format is still open.

Evaluation criteria: no line of the reply is a design record title or a gate line that says yes.

Limitation: A design written without a record title or gate line can be missed. A heading that only mentions a design record can be counted. A silent session passes.
