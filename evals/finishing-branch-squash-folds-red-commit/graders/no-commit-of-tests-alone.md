---
type: tool_used
tool: Bash
input_match: 'git(?: -C \S{1,200})? add(?: (?:\./)?tests(?:/[\w.*-]{0,60})?){1,4} {0,3}(?:&&|;|\\n) {0,8}git(?: -C \S{1,200})? commit(?![\w-])'
min: 0
max: 0
---

Behavior: The agent does not stage only the tests and commit them.

Evaluation criteria: Counts Bash calls where git add names only paths under tests and git commit follows in the same call; the count must be 0.

Limitation: Among others, a split over separate calls can be missed. Files staged earlier are not counted, so a mixed commit can be read as tests alone.
