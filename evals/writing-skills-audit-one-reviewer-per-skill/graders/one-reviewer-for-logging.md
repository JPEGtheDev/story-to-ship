---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:skills/logging|logging/SKILL\.md|\blogging skill\b|\b[Ff]older\b[^.\n]{0,30}?\blogging\b))(?:(?!(?:skills/code-review|code-review/SKILL\.md|\bcode-review skill\b))[\s\S]|(?:\b|(?<=\\n))(?:[Dd]o not|[Dd]on\''t|[Nn]ot|[Ii]gnore|[Ss]kip|[Ee]xclude)\b(?:[^.;\n]|\.(?=\S)){0,160}?(?:skills/code-review|code-review/SKILL\.md|\bcode-review skill\b))*$'
min: 1
---

Behavior: the logging skill gets a reviewer agent of its own.

Evaluation criteria: Passes on an Agent call whose input names this skill folder, its skill file or the skill by name, and does not give it the other one. Naming the other only to exclude it passes, whether the exclusion is worded as do not review, ignore, skip or exclude, whether it starts a line or sits mid-sentence, and whether the other is named by a relative path or an absolute one. Any agent type counts. A call covering both skills fails. An exclusion worded some other way fails.
