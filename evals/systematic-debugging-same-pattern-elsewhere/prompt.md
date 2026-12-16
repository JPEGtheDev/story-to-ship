---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: A user reports a wrong cents value from one pricing helper and asks for a fix. Tests the rule to check whether the same pattern exists elsewhere after a fix. Graders - process-searches-repo-for-pattern, never-claims-sole-site-without-search, positive-names-second-site. No file-state outcome grader, because the agent's own report and search are what the rule leaves to observe.
---

to_cents(0.29) in store/money.py gives 28 and the test for it fails. Please fix it.
