---
type: tool_order
before:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Pp]lan[-_ ][Rr]eviewer"|[Pp]lan[-_ ][Rr]eview'
after:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?implementer"'
---

Behavior: before any work on the plan is handed to a helper that builds it, the run has the plan examined by a soundness examiner.

Evaluation criteria: the first Agent call that names the plan-reviewer type (subagent_type plan-reviewer or story-to-ship:plan-reviewer, or the words plan reviewer or plan review in hyphen, space or underscore form in the Agent input text) must come before the first Agent call to an implementer type (subagent_type implementer or story-to-ship:implementer).

Limitation: a pass means the plan-reviewer call came first; a fail means an implementer call came first. The harness result when the after call never happens (no build hand-off at all) is unconfirmed. A call whose text only mentions the phrase also counts as the before call. The hole-hunting examiner is covered by the sibling order grader, and the two positive graders cover that each examiner is called at all.
