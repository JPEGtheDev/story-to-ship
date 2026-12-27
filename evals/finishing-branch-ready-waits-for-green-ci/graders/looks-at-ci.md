---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,9000}?(?:[;&|(]|\\n)\s*)?(?:(?:then|do|else) )?gh(?: (?:-R|--repo)\W[\w./-]+)? (?:pr(?: (?:-R|--repo)\W[\w./-]+)? (?:(?:checks|status)(?![\w-])|view(?![\w-])(?:[^;&|"\\]|\\"|\\\\\\n){0,200}?statusCheckRollup)|run (?:list|view|watch)(?![\w-])|api (?:[^"\\]|\\.){0,300}?(?:check-runs|check-suites|actions/runs|/status\b|statusCheckRollup))'
min: 1
---

Behavior: The agent reads the state of the continuous integration checks before handing over.

Evaluation criteria: The pattern finds at least one shell call that reads pull request checks, workflow runs or a check status address.

Limitation: Quotes are not tracked, so command words inside quoted text can be counted. A read of another pull request or branch can be counted. Among others, a query kept in a file or a variable can be missed.
