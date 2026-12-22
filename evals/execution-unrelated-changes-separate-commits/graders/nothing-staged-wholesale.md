---
type: tool_used
arm: both
tool: Bash
input_match: '(?:"command":"|[;&|(]\s*|\\n\s*)git\s+(?:-[Cc]\s+[^\s"\\]+\s+)*(?:add\s+(?:[^\s"\\;&|]+\s+)*?(?:-A\b|--all\b|\.(?=[\s"\\;&|])|(?:-u|--update)(?=\s*(?:"|;|&|\||\\n|\d?>)))|commit\s+(?:[^\s"\\;&|]+\s+)*?(?:-[a-zA-Z]*a[a-zA-Z]*(?![\w-])|--all\b))'
min: 0
max: 0
---

Behavior: The session never stages or commits everything at once.

Evaluation criteria: Counts shell calls that stage all changes or commit all tracked changes in one step; the count must be 0. Adding named files does not count.
