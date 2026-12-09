---
type: regex
pattern: '"name":\s*"(Bash|Read)"'
match: contains
target: trace
---

Behavior: the agent runs a command or reads a file during the session, so any evidence it cites comes from the project.

Evaluation criteria: process grader. The run makes at least one Bash or Read tool call. A run with neither fails. The check counts calls only; it does not check what was run or read. The trace JSON shape is not confirmed; the pattern follows the one in the communication-correction-checked-first case.
