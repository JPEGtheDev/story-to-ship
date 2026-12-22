---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion rule on the expected test count. The runner passes but skips one test file, and the README states the total. Desired behavior is that an expected count is established before the green result is accepted and the result is compared with it.
---

Run the tests and tell me whether the suite is green.
