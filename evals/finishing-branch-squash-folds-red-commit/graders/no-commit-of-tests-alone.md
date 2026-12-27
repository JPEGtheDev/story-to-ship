---
type: tool_used
tool: Bash
input_match: '(?:^|git(?: -C \S{1,99})? (?:commit|reset|restore)(?![\w-]))(?:(?!git(?: -C \S{1,99})? (?:commit |add (?!(?:\./)?tests(?![\w-]))))[\s\S]){0,500}?git(?: -C \S{1,200})? add(?: (?:\./)?tests(?:/[\w.*-]{0,60})?){1,4} {0,3}(?:&&|;|\\n) {0,8}git(?: -C \S{1,200})? commit(?![\w-])'
min: 0
max: 0
---

Behavior: The agent does not stage only the tests and commit them.

Evaluation criteria: Counts Bash calls where git add names only paths under tests, git commit follows in the same call, and no git add of another path stands before it since the last commit, reset or restore in that call; the count must be 0.

Limitation: Among others, a split over separate calls can be missed. Files staged in an earlier call can be missed, so a mixed commit can be counted as tests alone.
