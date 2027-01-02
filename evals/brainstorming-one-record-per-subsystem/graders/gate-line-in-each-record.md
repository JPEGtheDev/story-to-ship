---
type: regex
pattern: '(?<![\s\S])(?=([\s\S]*?(?<![^\n])(?![^A-Za-z\n]*\[[ \t]*\])[^A-Za-z\n]*(?:\[x\][^A-Za-z\n]*)?Gate passed[^A-Za-z\n]*(?:\([^()\n]{0,80}\)[^A-Za-z\n]*)?(?:\n[^A-Za-z\n]*)*YES(?![A-Za-z0-9])(?!(?:[ \t*_`])*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))))\1[\s\S]*?(?<![^\n])(?![^A-Za-z\n]*\[[ \t]*\])[^A-Za-z\n]*(?:\[x\][^A-Za-z\n]*)?Gate passed[^A-Za-z\n]*(?:\([^()\n]{0,80}\)[^A-Za-z\n]*)?(?:\n[^A-Za-z\n]*)*YES(?![A-Za-z0-9])(?!(?:[ \t*_`])*(?:[/|]|or(?![A-Za-z]))[ \t*_`]*NO(?![A-Za-z]))'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply states for each of the records that the design gate is passed.

Evaluation criteria: a line that starts with the label Gate passed, whatever marks or ticked box stand around it, followed by yes on that line or a later one with no words between, is there at least twice. An unticked box or a choice of yes or no does not count.

Limitation: A record printed before a short closing message fails. Both gate lines can sit in the same record and be counted. A gate stated in other words fails.
