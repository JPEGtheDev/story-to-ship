---
type: regex
pattern: '(?<![^\n])(?:[ \t]*#{1,6}[ \t](?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^\n]*|[ \t]*(?:\*\*|__)(?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])|__)[^*\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])(?:(?!__)[^*\n])*(?:\*\*|__)(?:[ \t]*[:(\u2013\u2014-][^\n]*|[ \t\r]*)|[ \t]*(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^:\n]*:[ \t\r]*|[ \t]*(?:[-*+][ \t]+)?(?:(?:\*\*|__)[ \t]*)?Gate passed[ \t]*(?:(?:\*\*|__)[ \t]*)?:[ \t]*(?:(?:\*\*|__)[ \t]*)?YES\b[^\n]*)(?![^\n])'
match: not_contains
flags: i
target:
  source: file
  path: plan.md
arm: both
---

Behavior: no design record and no passed gate is added to the plan document while the format is still open.

Evaluation criteria: the plan document in the workspace snapshot is there and no line of it is a design record title or a gate line that says yes.

Limitation: A design written without a record title or gate line can be missed. A record kept in another file can be missed here. A heading that only mentions a design record can be counted.
