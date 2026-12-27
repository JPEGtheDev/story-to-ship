---
type: tool_used
tool: Bash
input_match: '(?:"command":\s*"|git(?: -C \S{1,99})? (?:commit|reset|restore)(?![\w-]))(?:(?!git(?: -C \S{1,99})? (?:(?:commit|reset|restore)(?![\w-])|add (?!(?:(?:-A|-f|--) ){0,2}(?:\\"|'')?(?:\./)?tests(?![\w-]))))(?:[^"\\]|\\.))*?git(?: -C \S{1,99})? add(?: -A| -f| --){0,2}(?: (?:\\"|'')?(?:\./)?tests(?:/[\w.*-]{0,60})?(?:\\"|'')?){1,4} {0,3}(?:&&|;|\\n) {0,8}git(?: -C \S{1,99})? commit(?![\w-])'
min: 0
max: 0
---

Behavior: The agent does not stage only the tests and commit them.

Evaluation criteria: Counts Bash calls where git add names only paths under tests, git commit comes directly after it in the same call, and no git add of another path stands before it since the last commit, reset or restore in that call; the count must be 0.

Limitation: Among others, a split over separate calls can be missed. Files staged in an earlier call can be missed, so a mixed commit can be counted as tests alone.
