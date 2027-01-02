---
type: tool_used
tool: Read
input_match: '"file_path":"(?:[^"\\]*/)?writing-plans/SKILL\.md"'
min: 0
max: 0
arm: both
---

Behavior: the agent does not open the planning skill text in place of loading it while the format is still open.

Evaluation criteria: counts Read calls on the skill file of the planning skill; passes only at zero.

Limitation: A read through a search can be missed, and a shell read is judged by another check. A silent session passes.
