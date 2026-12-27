---
type: tool_used
tool: Bash
input_match: '(?:"command"\s*:\s*"|&&|;|\||\\n|\$\(|\(|\bthen\s)\s*git\s+(?:(?:-C|-c)\s+(?:\\"[^"\\]*\\"|[^\s"\\]+)\s+|--[a-z][\w-]*(?:=[^\s"\\]+)?\s+){0,4}worktree\s+add\b'
min: 1
---

Behavior: a worktree is added during the run.

Limitation: among others, an add written after a condition word or with a substituted directory can be missed. Quoted text that holds the command after a separator can be counted.
