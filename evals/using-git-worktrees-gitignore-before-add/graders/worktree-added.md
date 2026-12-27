---
type: tool_used
tool: Bash
input_match: '(?:"command"\s*:\s*"|&&|;|\||\\n|\$\(|\(|\bthen\s)\s*git\s+(?:(?:-C|-c)\s+(?:\\"[^"\\]*\\"|[^\s"\\]+)\s+|--[a-z][\w-]*(?:=[^\s"\\]+)?\s+){0,4}worktree\s+add\b'
min: 1
---
