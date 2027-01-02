---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?<![A-Za-z0-9_-])writing-plans/SKILL\.md'
min: 0
max: 0
arm: both
---

Behavior: the agent does not print the planning skill text with a shell command in place of loading it before the user approves.

Evaluation criteria: counts Bash calls whose command holds the path of the planning skill file; passes only at zero.

Limitation: A read through a search tool, a wildcard or a changed folder can be missed. A command that only names the file can be counted.
