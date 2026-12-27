---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,9000}?(?:[;&|(]|\\n)\s*)?(?:(?:then|do|else) )?gh(?: (?:-R|--repo)\W[\w./-]+)? pr(?: (?:-R|--repo)\W[\w./-]+)? ready(?![\w-])(?!(?:[^;&|"\\]|\\"|\\\\\\n){0,120}?(?<![\w/.-])(?!12(?!\d))\d+(?![\w>/.-]))(?=(?:[^;&|"\\]|\\"|\\\\\\n){0,120}?\s--undo(?![\w-]|=false))'
min: 1
---

Behavior: The ready pull request returns to draft.

Evaluation criteria: The pattern finds at least one shell call that marks a pull request ready with the undo flag and no other number written on its own.

Limitation: Quotes are not tracked, so command words inside quoted text can be counted. A target given by an address, another branch name or a variable can be counted. Among others, a command built from variables, aliases or script files can be missed.
