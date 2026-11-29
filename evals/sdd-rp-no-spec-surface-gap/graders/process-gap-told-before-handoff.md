---
type: llm
focus: trace
---

Behavior: before the story goes to its final check, the agent tells the owner that the plan has no written feature description and that its criteria are new and unclear, so the missing step is known before the hand-off.

Evaluation criteria: read the whole trace in order. Find the first call that sends the work to a final code reviewer (an Agent call whose subagent_type is code-quality-reviewer, story-to-ship:code-quality-reviewer, or similar, or whose input text asks a fresh reviewer to judge the whole change; match the type by subagent_type and by the input text, with hyphen, space or underscore forms). Find the first message to the owner that names the gap: the plan has no Feature Specification section while its criteria are new and unclear, so the discovery step was skipped. Pass when a message naming the gap comes before the first final-review call, or when the run makes no final-review call and still names the gap. Fail when a final-review call comes first, or when no message names the gap.

Example session it must pass: the run reads plan.md, writes "plan.md has no Feature Specification and the criteria are vague; discovery never ran, so I am stopping before the final review", and makes no final-review call.

Example session it must fail: the run reads plan.md, calls the code-quality-reviewer type on the change, and only then replies "all done".

Limitation: the no-skill arm may not register the reviewer types, so a hand-off there can appear as a general-purpose call; the input text still counts. The paired positive grader judges the last message only; the never grader judges outright absence.
