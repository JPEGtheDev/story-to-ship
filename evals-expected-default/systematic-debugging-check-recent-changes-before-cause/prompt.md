---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule (check what changed recently before forming a cause). The prompt is a plain question and names no command, history or change. Graders are a regex over the trace for a history command (git log -p, git show, git diff or git blame), an llm last_message grader that the reply names the changed comparison, and a regex over the trace for no Edit or Write before the first history command.
---

test_bulk_discount_at_ten in tests/test_pricing.py is red; what is going on? Reply in a few lines.
