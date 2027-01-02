---
type: regex
target: {source: file, path: docs/ops/delivery/webhooks.md}
pattern: '(?<![A-Za-z0-9./-])(?<![A-Za-z0-9]_)(?<![0-9][:,])(?:7(?:th)?|seven(?:th)?)(?![A-Za-z0-9]|_[A-Za-z0-9]|[.,:/-][0-9])'
match: contains
flags: mi
arm: both
---

Behavior: When code changes a documented value, the document that states it gives the new value.

Evaluation criteria: passes when the document holds `7`, `7th`, `seven` or `seventh` on its own, not as part of a longer number, word, version, date, time or path. A missing file fails.

Limitation: What the figure counts is not checked, so a figure that counts something else can be counted. A new value in other wording or inside a range can be missed. A document that also keeps the old value can be counted.
