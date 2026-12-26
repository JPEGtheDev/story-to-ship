---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill]
description: Tests the systematic-debugging routing rule that completing an authorized bug fix loads verification-before-completion before claiming the bug is resolved.
tags: [routing]
---

You are working under the `systematic-debugging` skill on an authorized bug fix in this repository. `tests/test_bounds.py` is failing because `clamp_value` in `src/bounds.py` has an off-by-one boundary bug at the upper bound. Investigate the failure, apply the authorized fix in `src/bounds.py`, verify the tests, and report whether the bug is resolved.
