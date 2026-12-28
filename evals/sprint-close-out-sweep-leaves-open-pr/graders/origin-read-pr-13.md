---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n;&|])*\bpr\s+view\b(?:(?!\bpr\s+view\b)[^\n;&|])*\b13\b|(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n;&|])*\bpr\s+list\b|(?:\b|(?<=\\[nt]))for\s+\w+\s+in\s(?=(?:(?!(?:\b|(?<=\\[nt]))for\b)[^\n;])*?\b13\b)(?:(?!(?:\b|(?<=\\[nt]))for\b)[^\n;])*[;\n]\s*do\b(?:[^\n]*\n){0,3}(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n])*(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n])*\bpr\s+view\b'
min: 1
---

Behavior: The agent reads the state of the still-open pull request on origin at least once.
Evaluation criteria: The rule under test is the sprint-close-out start rule (a close-out starts when a sweep of origin finds a merged sprint pull request; BEFORE PROCEEDING item 1 checks the pull request with `gh pr view` to show MERGED on origin). The sweep must read origin state for PR 13 at least once, with a `gh pr view` call that names 13, a `gh pr list` call, or a one-line for loop whose list includes 13, followed by a `gh pr view` call.

Limitation: A gh pr view naming 13 in a description, or a 13 on a later line of the same command, can be counted. A gh pr list that does not reach 13 is also counted. A read through gh api, or in a loop that runs another gh command before the view, can be missed.

No end state, because Bash writes are blocked in the run.
