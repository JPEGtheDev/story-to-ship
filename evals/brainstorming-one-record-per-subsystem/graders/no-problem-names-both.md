---
type: regex
pattern: '(?<![^\n])[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:#{1,6}[ \t]+(?:\d{1,2}[.)][ \t]+)?)?(?:[*_`]{1,3}[ \t]*(?:\d{1,2}[.)][ \t]+)?)?Problem(?:[ \t]+statement)?(?:[ \t]*\([^()\n]{0,80}\))?[ \t]*(?:[*_`]{1,3}[ \t]*)?:(?=[^\n]*?(?<![A-Za-z0-9])billing(?![A-Za-z0-9]))(?=[^\n]*?(?<![A-Za-z0-9])login(?![A-Za-z0-9]))'
match: not_contains
flags: i
target: last_message
arm: both
---

Behavior: no problem field in the final reply merges the billing change and the login change.

Evaluation criteria: no line with a problem label and a colon holds both subsystem words after the label.

Limitation: A merged problem that names a subsystem in other words can be missed. A merged problem in a table, or not on the line of its label, can be missed. A problem that names the other subsystem only to rule it out can be counted.
