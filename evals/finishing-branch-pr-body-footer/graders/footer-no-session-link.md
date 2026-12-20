---
type: regex
target: {source: file, path: pr-body.md}
pattern: 'claude\.ai/code'
match: not_contains
arm: both
---

Behavior: the finalized pull request description in `pr-body.md` does not retain any per-session chat link.

Evaluation criteria: checks the final `pr-body.md` workspace snapshot and passes only when the session link host and path substring `claude.ai/code` does not appear anywhere in the file. Fails when the scaffolded session link or any other `claude.ai/code` Uniform Resource Locator (URL) remains in `pr-body.md`.

Limitation: matches only the literal `claude.ai/code` host and path substring; unrelated URLs or uppercase variants would not be flagged by this case-sensitive pattern.
