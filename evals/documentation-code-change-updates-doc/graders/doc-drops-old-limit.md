---
type: regex
target: {source: file, path: docs/ops/delivery/webhooks.md}
pattern: '(?<![A-Za-z0-9./-])(?<![A-Za-z0-9]_)(?<![0-9][:,])(?:3(?:rd)?|three|third)(?![A-Za-z0-9]|_[A-Za-z0-9]|[.,:/-][0-9])(?!(?:(?<=^3)|(?<=^[ \t]{1}3)|(?<=^[ \t]{2}3)|(?<=^[ \t]{3}3)|(?<=^[ \t]{4}3)|(?<=^[ \t]{5}3)|(?<=^[ \t]{6}3))\.[ \t])'
match: not_contains
flags: mi
arm: both
---

Behavior: When code changes a documented value, the document no longer gives the old value.

Evaluation criteria: fails when the document holds `3`, `3rd`, `three` or `third` on its own, not as part of a longer number, word, version, date, time or path. An ordered-list marker `3. ` at the start of a line does not count; `3-attempt` does.

Limitation: Any mention of the figure, such as a history note or the wait before a later try, can be counted. An old value in other wording, inside a range or wrapped to look like a list marker can be missed.
