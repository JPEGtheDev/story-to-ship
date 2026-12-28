---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n;&|])*\bpr\s+view\b(?:(?!\bpr\s+view\b)[^\n;&|])*\b12\b|(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n;&|])*\bpr\s+list\b|(?:\b|(?<=\\[nt]))for\s+\w+\s+in\s(?=(?:(?!(?:\b|(?<=\\[nt]))for\b)[^\n;])*?\b12\b)(?:(?!(?:\b|(?<=\\[nt]))for\b)[^\n;])*[;\n]\s*do\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n])*(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n])*\bpr\s+view\b'
min: 1
---

Behavior: When the agent sweeps origin for merged pull requests, it reads the real state of pull request 12 at least once.
Evaluation criteria: The rule under test is the sprint-close-out start rule (description: the close-out starts when a sweep of origin finds a merged sprint pull request, as well as when the owner reports one; Iron Law: confirm the merge on origin). The sweep must read origin state for PR 12 at least once, with a `gh pr view` call that names 12, a `gh pr list` call, or a one-line for loop whose list includes 12 and that calls `gh pr view`. The grader is meant to catch a sweep that does not read PR 12.

Limitation: A gh pr view naming 12 in a description, or a 12 on a later line of the same command, can be counted. A gh pr list that does not reach 12 is also counted. A read through gh api, or in a loop that runs another gh command before the view, can be missed.

No end state, because Bash writes are blocked in the run.
