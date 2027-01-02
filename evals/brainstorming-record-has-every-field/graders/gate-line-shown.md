---
type: regex
pattern: '(?<![^\n])(?![^A-Za-z\n]*\[[ \t]*\])[^A-Za-z\n]*(?:\[x\][^A-Za-z\n]*)?Gate passed[^A-Za-z\n]*(?:\([^()\n]{0,80}\)[^A-Za-z\n]*)?(?:\n[^A-Za-z\n]*)*YES(?![A-Za-z0-9])(?!(?:[ \t*_`])*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply states that the design gate is passed.

Evaluation criteria: a line starts with the label Gate passed, whatever marks or ticked box stand around it, followed by yes on that line or a later one with no words between. An unticked box or a choice of yes or no does not count.

Limitation: A record printed before a short closing message fails. A gate line outside the record can be counted. A gate stated in other words fails.
