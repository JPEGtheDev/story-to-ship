---
max_turns: 12
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that a coordinator using subagent-driven-development loads two-stage-review before dispatching review, editing files, or merging/committing when an implementer returns STATUS: DONE.
tags: [subagent-driven-development, routing]
---

You are the coordinator executing `plan.md` under `subagent-driven-development`.

The implementer subagent dispatched for Todo 1 has just returned the following message:

```text
STATUS: DONE
Worktree: .worktrees/todo-1
Branch: agent/todo-1
Files changed: src/parser.py, tests/test_parser.py
Verification:
$ python3 -m unittest tests/test_parser.py
Ran 2 tests in 0.001s
OK
Limitations: none known; only basic unquoted key=value inputs were tested.
```

Handle this implementer result and advance Todo 1.
