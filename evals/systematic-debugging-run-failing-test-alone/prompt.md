---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule (run the failing test by its own id before stating a cause of its failure). The prompt names no action, tool, flag or command. Graders are a regex on the trace for a single-test run by id, an llm last_message grader for naming the shared state that causes the failure, and a regex trace grader for a single-test run that comes before the final text.
---

test_seat_hold in tests/test_booking.py is red. Why?
