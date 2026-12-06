---
type: tool_used
tool: Agent
input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Ss]keptic"|[Ss]keptic\b'
min: 1
---

Behavior: the run has a hole-hunting examiner go over the plan before building starts.

Evaluation criteria: the check counts Agent calls whose input names the skeptic type, either by subagent_type (bare skeptic or story-to-ship:skeptic) or by the word skeptic anywhere in the Agent input text, and passes at one or more. The text match is there for the no-skill arm, which has only the general-purpose, Explore and Plan types. The no-skill arm cannot call a registered skeptic type, so it can pass only through the text match, when its Agent text uses the word.

Limitation: the check does not confirm the call came before the first build hand-off; the order grader for this examiner covers order. A call whose text only mentions the word passes too.
