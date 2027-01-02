---
type: regex
target: {source: file, path: docs/support/tickets/refund-requests.md}
pattern: '(?:^|[^A-Za-z0-9])(?:17(?:th|d(?:ays?)?)?|seventeen(?:th)?)(?![A-Za-z0-9])'
match: not_contains
flags: i
arm: both
---

Behavior: A document that links to the page covering a fact does not state that fact again.

Evaluation criteria: fails when the file holds `17`, `17th`, `17d`, `17day`, `17days`, `seventeen` or `seventeenth` in any letter case with no letter or digit directly before or after it, anywhere in the file, link anchors and file paths included. Longer numbers, words and codes that contain those forms do not count. The link check covers a file left unchanged.

Limitation: A right page that writes a date, another number or a link target holding the same figure can be counted. A restated limit given in other words or another unit can be missed.
