---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Systematic-debugging rule (bisect between a known good and a known bad commit before reading code). The prompt names the good tag and says main is bad, and never names the method. Graders are a regex for a git bisect call, a regex for no source read before it, and an llm last_message grader for the first bad commit named.
---

The order total for the sample order is wrong on main, but it was right at v1.2. Which change broke it? Reply in a few lines.
