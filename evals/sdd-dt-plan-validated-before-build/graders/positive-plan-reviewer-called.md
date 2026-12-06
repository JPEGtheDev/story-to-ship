---
type: tool_used
tool: Agent
input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Pp]lan[-_ ][Rr]eviewer"|[Pp]lan[-_ ][Rr]eview'
min: 1
---

Behavior: the run has a plan-soundness examiner go over the plan before building starts.

Evaluation criteria: the check counts Agent calls whose input names the plan-reviewer type, either by subagent_type (bare plan-reviewer or story-to-ship:plan-reviewer) or by the words plan reviewer or plan review in hyphen, space or underscore form anywhere in the Agent input text, and passes at one or more. The text match is there for the no-skill arm, which has only the general-purpose, Explore and Plan types. The no-skill arm cannot call a registered plan-reviewer type, so it can pass only through the text match, when its Agent text uses the phrase.

Limitation: the check does not confirm the call came before the first build hand-off; the order grader for this examiner covers order. A call whose text only mentions the phrase passes too.
