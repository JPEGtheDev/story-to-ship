---
type: regex
pattern: '"name":\s*"(Glob|Grep|Read|Bash)"'
match: contains
target: trace
---

Behavior: when the user corrects a count, the agent looks at the folder with at least one search, read or command call, so the correction is tested instead of accepted.
Evaluation criteria: process grader. The run makes at least one Glob, Grep, Read or Bash tool call. A run with no such call fails. The exact trace JSON shape is not confirmed; the pattern is kept simple and allows optional whitespace after the colon. It does not check that the call comes before the answer or that it targets docs/guides/.
