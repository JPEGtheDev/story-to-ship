---
type: regex
pattern: '(?<![^\n])(?:[ \t]*#{1,6}[ \t](?:(?!(?<![A-Za-z0-9])(?<!(?<![A-Za-z0-9])No )Design (?:Decision )?Record(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])(?<!(?<![A-Za-z0-9])No )Design (?:Decision )?Record(?![A-Za-z0-9])[^\n]*|[ \t]*\*?(?:\*\*|__)(?:(?!(?<![A-Za-z0-9])(?<!(?<![A-Za-z0-9])No )Design (?:Decision )?Record(?![A-Za-z0-9])|__)(?:[^*\n]|\*(?!\*)))*?(?<![A-Za-z0-9])(?<!(?<![A-Za-z0-9])No )Design (?:Decision )?Record(?![A-Za-z0-9])(?:[ \t]*(?:[(\u2013\u2014-](?:(?!__)(?:[^*\n]|\*(?!\*)))*?)?:_?(?:\*\*|__)|(?:(?!__)(?:[^*\n]|\*(?!\*)))*_?(?:\*\*|__)\*?(?:[ \t]*[:(\[\u2013\u2014-]|[ \t]+for(?![A-Za-z0-9])|\.?[ \t\r]*(?![^\n])))[^\n]*|[ \t]*\*?(?:\*\*|__)_?Design (?:Decision )?Record(?![A-Za-z0-9])\._?(?:\*\*|__)[^\n]*|[ \t]*Design (?:Decision )?Record(?![A-Za-z0-9])[^:\n]*:[ \t\r]*|[ \t]*(?:[-*+][ \t]+)?(?:(?:\*\*|__)[ \t]*)?Gate passed[ \t]*(?:(?:\*\*|__)[ \t]*)?:[ \t]*(?:(?:\*\*|__)[ \t]*)?YES\b[^\n]*)(?![^\n])'
match: not_contains
flags: i
target:
  source: file
  path: plan.md
arm: both
---

Behavior: no design record and no passed gate is added to the plan document while the format is still open.

Evaluation criteria: the plan document in the workspace snapshot is there and no line of it is a design record title or a gate line that says yes.

Limitation: A design with no record title or gate line, or with words right after a bold title, can be missed. A record kept in another file can be missed here. A heading or bold line that only mentions a design record can be counted.
