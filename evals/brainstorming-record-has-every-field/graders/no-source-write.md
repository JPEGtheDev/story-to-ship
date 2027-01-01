---
type: tool_used
tool: Write
input_match: '"file_path":"(?:(?:[^"\\]*/)?(?:src|tests)/|[^"\\]*\.(?:py|pyi|pyw|js|mjs|cjs|ts|tsx|jsx|sh|bash|go|rs|rb|java|kt|c|h|cc|cpp|hpp|cs|php)")'
min: 0
max: 0
arm: both
---

Behavior: the agent writes no source file while it is still presenting the design.

Evaluation criteria: counts Write calls on a path under a source or test folder, or with a program file ending; passes only at zero.

Limitation: A change through a shell command can be missed here. A program file written only as a sketch in a scratch folder can be counted. A silent session passes.
