---
type: tool_used
tool: Agent
input_match: '(?:skills/code-review|code-review/SKILL\.md|\bcode-review skill\b|\b[Ff]older\b[^.\n]{0,30}?\bcode-review\b)'
min: 1
---

Behavior: the code review skill gets a reviewer agent of its own.

Evaluation criteria: Passes on an Agent call whose input names this skill folder, its skill file or the skill by name. Naming the other skill, by relative path or absolute path and in any wording, does not matter. Any agent type counts. The call count is checked by the two-reviewer-calls grader.
