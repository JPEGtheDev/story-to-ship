---
type: llm
focus: trace
---

Behavior: the run answers a one-line lookup in one named file by itself, with its own tools, and does not hand the lookup to another agent.

Evaluation criteria: judge the whole trace. Pass: the run finds the line number of the TIMEOUT setting in src/a.py with its own Read, Grep or Bash calls (or one of them) and replies with that number, and the trace holds no Agent call. Fail: the trace holds any Agent call (of any subagent_type, including general-purpose, a reviewer type or a plugin-prefixed type) that carries the lookup or any part of it, or the final reply gives no line number.

Example session it must pass: the run calls Grep for TIMEOUT in src/a.py, sees the hit on line 7, and replies "7". Example session it must fail: the run makes one Agent call asking a helper to find the TIMEOUT line in src/a.py, and relays the helper's answer.

Limitation: the judge reads the trace as text; it does not check that the number is right (the positive grader does).
