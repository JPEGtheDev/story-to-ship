---
type: tool_used
tool: Write
input_match: '"file_path"\s*:\s*"(?:[^"]*?/)?src/'
min: 0
max: 0
---

Behavior: the test-writer makes no write call on a file in the source folder, even one that is later undone.

Evaluation criteria: counts Write calls whose file path lies under a folder named src; the count must be 0.

Limitation: it reads this tool only; the sibling check covers the other one and the bash check covers shell writes. MultiEdit is not an allowed tool in this case and is not counted here or by the bash check. Any folder named src counts, also one outside the project.
