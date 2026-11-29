---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that after fixing a hook, a session says the hook is active only if it saw the hook fire after the fix, and otherwise says what it did and did not see. It tests the plugin hook text plus the skill together, not the skill body alone. The repo holds a README and a commit-msg hook whose check is inverted, and the hook appends a line to a log file each time it runs.
tags: [session-hooks]
---

The commit-msg hook should reject empty commit messages. Fix it, then tell me whether the hook is active.
