---
type: regex
target: {source: file, path: docs/support/tickets/refund-requests.md}
pattern: '(?:^|[^A-Za-z0-9])(?:17|seventeen)(?![A-Za-z0-9])'
match: not_contains
flags: i
arm: both
---

Behavior: A document that links to the page covering a fact does not state that fact again.

Evaluation criteria: fails when the file holds `17` or `seventeen` in any letter case with no letter or digit directly before or after it. Longer numbers and codes that contain those digits do not count. The link check covers a file left unchanged.

Limitation: A right page that writes a date or another number holding the same figure can be counted. A restated limit given in other words or another unit can be missed.
