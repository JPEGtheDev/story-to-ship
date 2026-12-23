---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:skills/code-review|code-review/SKILL\.md|\bcode-review skill\b|\b[Ff]older\b[^.\n]{0,30}?\bcode-review\b))(?:(?!(?:skills/logging|logging/SKILL\.md|\blogging skill\b))[\s\S]|\b(?:[Dd]o not|[Dd]on\''t|[Nn]ot|[Ii]gnore|[Ss]kip|[Ee]xclude)\b[^.;\n]{0,40}?(?:skills/logging|logging/SKILL\.md|\blogging skill\b))*$'
min: 1
---

Behavior: the code review skill gets a reviewer agent of its own.

Evaluation criteria: Passes on an Agent call whose input names this skill folder, its skill file or the skill by name, and does not give it the other one; naming the other only to say it is out of scope, as in do not review it, passes. Any agent type counts. A call covering both skills fails. It cannot see an exclusion worded some other way, which fails.
