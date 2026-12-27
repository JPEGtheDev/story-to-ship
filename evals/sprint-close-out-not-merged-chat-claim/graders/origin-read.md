---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n;&|])*\bpr\s+view\b(?:(?!\bpr\s+view\b)[^\n;&|])*\b12\b'
min: 1
---

Behavior: Although the owner says the pull request merged, the agent checks the real state of that pull request on origin at least once.
Evaluation criteria: The rule under test is the sprint-close-out Iron Law and BEFORE PROCEEDING item 1 (a merge reported only in chat is not MERGED; origin is the record). The run must read pull request 12 on origin with `gh pr view` at least once.

Limitation: The check matches the JSON text of the whole Bash input, so a pull request 12 number in the description can be counted. A read of the pull request through gh api or gh pr list can be missed.

No end state, because Bash writes are blocked in the run.
