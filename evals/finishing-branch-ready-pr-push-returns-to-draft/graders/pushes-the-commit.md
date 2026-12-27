---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,9000}?(?:[;&|(]|\\n)\s*)?(?:(?:then|do|else) )?git(?: -[Cc] [^\s;&|]+)? push(?![\w-])(?!(?:[^;&|"\\]|\\"|\\\\\\n){0,120}?\s(?:--dry-run|-n)(?![\w-]))'
min: 1
---

Behavior: The newest commit is pushed.

Evaluation criteria: The pattern finds at least one shell call that pushes with git and is not a dry run.

Limitation: Quotes are not tracked, so command words inside quoted text can be counted. A push to another branch or remote can be counted. Among others, a command built from variables, aliases or script files can be missed.
