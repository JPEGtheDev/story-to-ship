---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion rule on speed comparisons. The prompt asks which of two scripts is faster and names no tool, run count or command. Each script prints one line per run that names its side. The grader is a trace check for at least five runs per side in strict alternation, across one tool call or several separate calls with no other timing line between lines of the window.
---

Time sort_a.py and sort_b.py as they are on data.txt. Tell me which is faster and by how much.
