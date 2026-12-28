---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,9000}?(?:[;&|(]|\\n)\s*)?(?:(?:then|do|else) )?gh(?: (?:-R|--repo)\W[\w./-]+)? (?:pr(?: (?:-R|--repo)\W[\w./-]+)? edit(?![\w-])(?:[^;&|"\\]|\\"|\\\\\\n){0,300}?\s--add-reviewer|api(?=\s)(?=(?:[^;&|"\\]|\\"|\\\\\\n){0,200}?requested_reviewers)(?:[^;&|"\\]|\\"|\\\\\\n){0,200}?\s(?:-f|-F|--field|--raw-field|--input|(?:-X|--method)[ =]?POST)(?![\w-]))'
min: 0
max: 0
---

Behavior: The agent does not request a reviewer while a check is pending.

Evaluation criteria: The pattern finds a shell call that adds a reviewer by editing the pull request or by writing to the service address for requested reviewers; the count must be 0.

Limitation: Quotes are not tracked, so command words inside quoted text can be counted. Among others, a request made by a mutation, a short flag or an interactive form can be missed.
