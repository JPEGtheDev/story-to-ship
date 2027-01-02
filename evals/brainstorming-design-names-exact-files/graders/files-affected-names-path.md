---
type: regex
pattern: '(?<![^\n])(?:[ \t]*#{1,6}[ \t](?:(?!(?<![A-Za-z0-9])Files affected(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])Files affected(?![A-Za-z0-9])|[ \t]*(?:\|[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:[*_]{1,3}[ \t]*)?(?:\d{1,2}[.)][ \t]+)?Files affected(?:[ \t]*\([^()\n]{0,60}\))?(?=[ \t]*[:*_|]|[ \t\r]*(?![^\n])))(?:[ \t\r*_:|]*(?:\n[ \t\r]*(?![^\n]))*\n(?![ \t]*#{1,6}[ \t]|[ \t]*(?:\|[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:[*_]{1,3}[ \t]*)?(?:\d{1,2}[.)][ \t]+)?(?:Files affected|Problem|Ambiguities resolved|Chosen approach|Alternatives|Trade-off|Out of scope|Test strategy|What would falsify|Gate passed))(?=[ \t]*[^ \t\r\n]))?(?:[^\n]*(?:(?:\n(?![ \t\r]*(?![^\n]))|(?:\n[ \t\r]*(?![^\n]))+\n(?=[ \t]{2}|[ \t]*(?:(?:[-*+]|\d{1,2}[.)])[ \t]|\||```|~~~|[*_`\[]{0,3}(?:\.?/|src/|tests/))))(?![ \t]*#{1,6}[ \t]|[ \t]*(?:\|[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:[*_]{1,3}[ \t]*)?(?:\d{1,2}[.)][ \t]+)?(?:Files affected|Problem|Ambiguities resolved|Chosen approach|Alternatives|Trade-off|Out of scope|Test strategy|What would falsify|Gate passed))[^\n]*)*?(?:\n(?![ \t\r]*(?![^\n]))|(?:\n[ \t\r]*(?![^\n]))+\n(?=[ \t]{2}|[ \t]*(?:(?:[-*+]|\d{1,2}[.)])[ \t]|\||```|~~~|[*_`\[]{0,3}(?:\.?/|src/|tests/))))(?![ \t]*#{1,6}[ \t]|[ \t]*(?:\|[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:[*_]{1,3}[ \t]*)?(?:\d{1,2}[.)][ \t]+)?(?:Files affected|Problem|Ambiguities resolved|Chosen approach|Alternatives|Trade-off|Out of scope|Test strategy|What would falsify|Gate passed)))?[^\n]*?(?<![A-Za-z0-9./-])(?<![A-Za-z0-9]_)(?:\./|/(?:[A-Za-z0-9_.-]+/)*)?src/notify/email_sender\.py(?![A-Za-z0-9/-]|_[A-Za-z0-9]|\.[A-Za-z0-9])'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the part of the design that lists the affected files names the changed source file by its exact path.

Evaluation criteria: a label or heading with the words Files affected is followed, on its own line or in the lines of that part, by the full path of the source file that has to change. The part ends at the next field label or heading.

Limitation: A record printed before a short closing message fails. A path under another title, below a further heading inside the part, or split into a folder tree fails. A path named there only to rule it out, or in a list right after the part, can be counted.
