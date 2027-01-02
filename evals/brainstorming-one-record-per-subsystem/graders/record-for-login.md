---
type: regex
pattern: '(?<![^\n])[^A-Za-z\n]*(?:Files affected|Affected files)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n]))(?!(?:(?!\n[^A-Za-z\n]*(?:Problem|Ambiguities resolved|Chosen approach|Alternatives|Trade-?offs?|Files affected|Affected files|Out of scope|Test strategy|What would falsify|Gate passed)(?![A-Za-z]))[\s\S])*?billing_export\.py)(?:(?!\n[^A-Za-z\n]*(?:Problem|Ambiguities resolved|Chosen approach|Alternatives|Trade-?offs?|Files affected|Affected files|Out of scope|Test strategy|What would falsify|Gate passed)(?![A-Za-z]))[\s\S])*?login_screen\.py(?![A-Za-z0-9_])'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the design the final reply shows lists the files of the login screen change apart from those of the billing export change.

Evaluation criteria: a line starts with the label Files affected or Affected files, whatever marks stand around it, and before the next field label its part names the login screen source file and not the billing export source file. No title is needed, and the check reads this part alone.

Limitation: A record printed before a short closing message fails. A part that mentions the other source file, even to rule it out, fails. A test file or a files line outside a record can be counted.
