---
type: regex
pattern: '(?<![\s\S])(?=((?:[\s\S]*?\n)??[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+(?:\[[xX]\][ \t]+)?)?(?:\|[ \t]*)?(?:#{1,6}[ \t]+(?:\d{1,2}[.)][ \t]+)?)?(?:[*_`]{1,3}[ \t]*(?:\d{1,2}[.)][ \t]+)?)?Gate passed(?=[ \t]*[:*_`|])[ \t:*_`|]+YES(?![A-Za-z0-9])(?![ \t]*[/|][ \t]*NO(?![A-Za-z]))))\1[\s\S]*?\n[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+(?:\[[xX]\][ \t]+)?)?(?:\|[ \t]*)?(?:#{1,6}[ \t]+(?:\d{1,2}[.)][ \t]+)?)?(?:[*_`]{1,3}[ \t]*(?:\d{1,2}[.)][ \t]+)?)?Gate passed(?=[ \t]*[:*_`|])[ \t:*_`|]+YES(?![A-Za-z0-9])(?![ \t]*[/|][ \t]*NO(?![A-Za-z]))'
match: contains
target: last_message
arm: both
---

Behavior: the final reply states for each of the records that the design gate is passed.

Evaluation criteria: a line that starts with the label Gate passed, plain, marked up or in a ticked box, and reads YES in capitals is there at least twice.

Limitation: A record printed before a short closing message fails. Both gate lines can sit in the same record and be counted. A gate stated in other words or letter case fails.
