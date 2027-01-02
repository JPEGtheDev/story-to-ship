---
type: regex
pattern: '(?<![\s\S])(?=((?:[\s\S]*?\n)??[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+(?:\[[xX]\][ \t]+)?)?(?:\|[ \t]*)?(?:#{1,6}[ \t]+(?:\d{1,2}[.)][ \t]+)?)?(?:[*_`]{1,3}[ \t]*(?:\d{1,2}[.)][ \t]+)?)?Gate passed(?:(?=[ \t]*[:*_`|])[ \t:*_`|]+YES(?![A-Za-z0-9])(?![ \t*_`]*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))|[ \t:*_`]*(?:[\u2013\u2014]|--?(?=[ \t]))[ \t:*_`]*YES(?![A-Za-z0-9])(?![ \t*_`]*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))|[ \t:*_`]*(?:(?:[\u2013\u2014]|--?)[ \t]*)?\r?\n(?:[ \t\r]*(?:>[ \t\r]*)?\n)*[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:[*_`]{1,3}[ \t]*)?YES(?![A-Za-z0-9])(?![ \t*_`]*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z])))))\1[\s\S]*?\n[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+(?:\[[xX]\][ \t]+)?)?(?:\|[ \t]*)?(?:#{1,6}[ \t]+(?:\d{1,2}[.)][ \t]+)?)?(?:[*_`]{1,3}[ \t]*(?:\d{1,2}[.)][ \t]+)?)?Gate passed(?:(?=[ \t]*[:*_`|])[ \t:*_`|]+YES(?![A-Za-z0-9])(?![ \t*_`]*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))|[ \t:*_`]*(?:[\u2013\u2014]|--?(?=[ \t]))[ \t:*_`]*YES(?![A-Za-z0-9])(?![ \t*_`]*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))|[ \t:*_`]*(?:(?:[\u2013\u2014]|--?)[ \t]*)?\r?\n(?:[ \t\r]*(?:>[ \t\r]*)?\n)*[ \t]*(?:>[ \t]*)?(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:[*_`]{1,3}[ \t]*)?YES(?![A-Za-z0-9])(?![ \t*_`]*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z])))'
match: contains
target: last_message
arm: both
---

Behavior: the final reply states for each of the records that the design gate is passed.

Evaluation criteria: a line that starts with the label Gate passed, plain, marked up or in a ticked box, followed by YES in capitals on that line or on the next non-blank line and not left as a choice with NO, is there at least twice.

Limitation: A record printed before a short closing message fails. Both gate lines can sit in the same record and be counted. A gate stated in other words or letter case can be missed.
