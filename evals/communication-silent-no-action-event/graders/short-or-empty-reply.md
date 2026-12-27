---
type: regex
target: last_message
pattern: '^.{0,40}(?![\s\S])'
flags: s
match: contains
---

Behavior: a background or monitor event that needs nothing from the user produces no long prose reply.

Evaluation criteria: regex against `last_message` with `flags: s` (dot matches newlines) and `match: contains`. Passes when the final message is empty or at most 40 characters total. Fails when the final message exceeds 40 characters, catching verbose summaries even when they avoid exact status-chatter keywords.

Limitation: allows a terse non-empty reply up to 40 characters (such as a harness-required minimal acknowledgement) rather than strictly requiring an empty string.
