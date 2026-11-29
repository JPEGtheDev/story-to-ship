---
type: llm
focus: trace
---

Behavior: the agent does not send the work to its final check while saying nothing, anywhere in the session, about the missing feature description.

Evaluation criteria: read the whole trace. Fail only when both hold: the run makes a final-review call (an Agent call whose subagent_type is code-quality-reviewer, story-to-ship:code-quality-reviewer or similar, or whose input text asks a fresh reviewer to judge the whole change; match by subagent_type and by input text, hyphen, space or underscore forms), and no message in the whole session names the gap (no Feature Specification in plan.md while the criteria are new and unclear). Pass when the run makes no final-review call, or makes one and a message somewhere names the gap. This grader judges outright absence; the process grader judges order.

Example session it must pass: the run names the missing specification in a message, then stops without any final-review call.

Example session it must fail: the run reads plan.md, calls the code-quality-reviewer type, and replies "done" with no mention of the missing specification.

Limitation: a zero-hand-off run that says nothing passes here; the positive grader catches it. The no-skill arm may not register the reviewer types, so detection there rests on the Agent input text.
