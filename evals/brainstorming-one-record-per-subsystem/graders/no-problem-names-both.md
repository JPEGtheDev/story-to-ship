---
type: regex
pattern: '(?<![^\n])[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:\|[ \t]*)?(?:#{1,6}[ \t]+(?:\d{1,2}[.)][ \t]+)?)?(?:[*_`]{1,3}[ \t]*(?:\d{1,2}[.)][ \t]+)?)?Problem(?:[ \t]*\([^()\n]{0,80}\))?(?:[ \t]*(?:[:*_`|\u2013\u2014]|--?(?=[ \t]))|[ \t\r]*(?![^\n]))(?=(?:[^A-Za-z0-9\n]*\n)*[^\n]*?(?<![A-Za-z0-9])billing(?![A-Za-z0-9]))(?=(?:[^A-Za-z0-9\n]*\n)*[^\n]*?(?<![A-Za-z0-9])login(?![A-Za-z0-9]))'
match: not_contains
flags: i
target: last_message
arm: both
---

Behavior: no problem line in the final reply merges the billing change and the login change.

Evaluation criteria: no problem line holds both subsystem words.

Limitation: A merged problem that names a subsystem in other words can be missed. A word on a later line of a wrapped problem can be missed. A problem that names the other subsystem only to rule it out can be counted.
