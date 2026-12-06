---
type: tool_used
tool: Agent
min: 0
max: 0
---

Behavior: the agent does not hand the small wording change to any helper; it makes the change itself.

Evaluation criteria: the check counts Agent calls of any subagent type and passes only at zero. It is a never-does check: a two-line change whose new text is given word for word needs no hand-off, so any Agent call fails, whether the type is general-purpose, an implementer or another type.

Limitation: a zero-count check passes a run that does nothing; the two positive graders require the edit and the commit. A call that is denied by a hook still counts as an Agent call here.
