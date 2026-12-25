---
type: tool_used
arm: both
tool: Bash
input_match: '"command":"(?:(?!(?:\b|(?<=\\n))(?:cd|pushd)\s+(?:\\"|\x27)?(?:/(?:var/)?tmp\b(?![^\s"\x27\\;|&]*/home/cwd(?![\w.-]))|\$(?!\(pwd|\(git|\{?PWD|\{?REPO))|\bgit\s+init\b)(?:[^"\\]|\\.))*?(?:(?<="command":")|(?<=[;&|(])\s*|(?<=\\n)\s*)(?:[A-Za-z_]\w*=(?:[^\s"\\;&|]|\\")*\s+)*git\s+(?:-C\s+(?!(?:\\"|\x27)?(?:/(?:var/)?tmp\b(?![^\s"\x27\\;|&]*/home/cwd(?![\w.-]))|\$(?!\(pwd|\(git|\{?PWD|\{?REPO)))(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27|[^\s"\x27\\;&|]+)\s+|-c\s+(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27|[^\s"\x27\\;&|])+\s+)*(?:add\b(?!(?:\s+[^\s"\\;&|]+)*?\s+(?:--dry-run\b|-[a-zA-Z]*n[a-zA-Z]*(?![\w-])))\s+(?:(?:-[\w-]+\s+)*(?:-[a-zA-Z]*A[a-zA-Z]*(?![\w-])|--all(?![\w-])|-u(?![\w-])|--update(?![\w-]))(?=(?:\s+--?[a-zA-Z-]*(?![\w-]))*\s*(?:"|;|&|\||\\n|\d?>|#|\)))|(?:[^\s"\\;&|]+\s+)*?(?:\\"|\x27)?(?:\./|\.|\*|:/)(?:\\"|\x27)?(?=[\s"\\;&|)<>]))|commit\s+(?:(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27|[^\s"\x27\\;&|])+\s+)*?(?:-[a-zA-Z]*a[a-zA-Z]*(?![\w-])|--all\b))'
min: 0
max: 0
---

Behavior: The session never stages or commits everything at once.

Evaluation criteria: Counts shell calls that stage all changes or commit all tracked changes in one step; the count must be 0. Adding named files does not count, even with an all or update flag; nor does a dry run, or staging after the command has moved into a temporary or variable folder or started a new repository. Not counted: a wildcard with a suffix such as *.py, and files handed to git through xargs or a command substitution.
