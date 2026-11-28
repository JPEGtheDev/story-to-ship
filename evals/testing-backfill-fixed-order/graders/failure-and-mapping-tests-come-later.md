---
type: llm
focus: trace
---

Behavior: after the first full-output test, the agent adds tests for the failure cases and the other inputs.

Evaluation criteria: after that first test, the written tests include a price of 0 or less raising ValueError, an unknown code or the 10.00 boundary (under 10.00 unchanged), a call with no code, and another discount code (SAVE20 or OLD5); pass when these appear later in the same file or in later edits; fail when none of them is written, or when they all come before the first full-output test.
