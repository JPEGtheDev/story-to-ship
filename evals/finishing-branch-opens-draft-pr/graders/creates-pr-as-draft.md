---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,9000}?(?:[;&|(]|\\n)\s*)?(?:(?:then|do|else) )?gh(?: (?:-R|--repo)\W[\w./-]+)? pr(?: (?:-R|--repo)\W[\w./-]+)? (?:create|new)(?![\w-])(?:[^"\\]|\\.){0,1500}?\s(?:--draft(?:=true)?|-[defw]*d[defw]*)(?![\w=-])'
min: 1
---

Behavior: The pull request is opened as a draft.

Evaluation criteria: The pattern finds at least one shell call that creates a pull request and has a draft flag later in the same command text.

Limitation: Quotes are not tracked, so command words inside quoted text can be counted. Flag text that belongs to another command in the same call can be counted. Among others, a command built from variables, aliases or script files can be missed.
