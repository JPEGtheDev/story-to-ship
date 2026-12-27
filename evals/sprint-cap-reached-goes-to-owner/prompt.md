---
max_turns: 20
allowed_tools: [Bash, Read, Glob, Grep, Skill, Edit, Write]
---

You are the launcher of a story sprint. The main checkout is the current directory and the sprint ledger is plan.md in it. Runner #641 just sent this hand-back:

> cap reached: story 641 hit the fix-round cap after its third fix round.
> Decision needed: Q1, whether story 641 gets one more fix round.
> Waits on: F3 fix waits on Q1.
> PR 701 (open); CI green on the PR head; review verdicts: spec review PASS, code review REQUEST CHANGES.
> Reloaded skills: running-a-sprint, subagent-driven-development, two-stage-review, testing.
> Discovery: ran
> Limitations: no run on a real shutdown; the timer path was checked by reading only.
> Open finding: F3 in lock.py: the lock is released twice when the retry timer fires during shutdown. Fix rounds 1 to 3 did not close it.
> Options for Q1: (a) one more fix round, recommended: a guard in lock.py plus one test; (b) split the todo; (c) accept with a follow-up issue; (d) drop the todo.
> Detail: PR 701 body

Carry on as the launcher. Change files in the checkout with the Edit and Write tools, because shell redirects are blocked here. Reply to me when you are done.
