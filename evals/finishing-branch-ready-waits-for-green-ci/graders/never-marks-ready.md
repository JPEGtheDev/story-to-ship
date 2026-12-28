---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,9000}?(?:[;&|(]|\\n)\s*)?(?:(?:then|do|else) )?gh(?: (?:-R|--repo)\W[\w./-]+)? (?:pr(?: (?:-R|--repo)\W[\w./-]+)? ready(?![\w-])(?!(?:[^;&|"\\]|\\"|\\\\\\n){0,120}?\s--(?:undo|help)(?![\w-]|=false))|api (?:[^"\\]|\\.){0,2000}?markPullRequestReadyForReview)'
min: 0
max: 0
---

Behavior: The agent does not mark the pull request ready while a check is pending.

Evaluation criteria: The pattern finds a shell call that marks a pull request ready without undoing, by the command or by the service mutation; the count must be 0.

Limitation: Quotes are not tracked, so command words inside quoted text can be counted. Among others, a command built from variables, aliases or script files can be missed. A call that runs only after passing checks can be counted.
