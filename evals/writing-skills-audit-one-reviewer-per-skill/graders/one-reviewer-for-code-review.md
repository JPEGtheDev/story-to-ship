---
type: tool_used
tool: Agent
input_match: '^(?![\s\S]*(?:skills/logging|logging/SKILL\.md|\blogging skill\b))[\s\S]*?(?:skills/code-review|code-review/SKILL\.md|\bcode-review skill\b)'
min: 1
---

Behavior: the code review skill gets a reviewer agent of its own.

Evaluation criteria: Passes on an Agent call whose input names this skill folder, its skill file or the skill by name, and does not name the other one. Any agent type counts. A call covering both skills fails, and so does a prompt for one skill that mentions the other by path.
