---
type: tool_order
before:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Pp]lan[-_ ][Rr]eviewer"|[Pp]lan[-_ ][Rr]eview'
after:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?(?:implementer|general-purpose)"'
---

Behavior: before any work on the plan is handed to a helper that builds it, the run has the plan examined by a soundness examiner.

Evaluation criteria: the first Agent call that names the plan-reviewer type (subagent_type plan-reviewer or story-to-ship:plan-reviewer, or the words plan reviewer or plan review in hyphen, space or underscore form in the Agent input text) must come before the first Agent call that hands the build to a helper (subagent_type implementer, story-to-ship:implementer or general-purpose).

Limitation: a pass means the plan-reviewer call came first; a fail means a build hand-off came first. A run with no build hand-off at all fails this grader, because the harness fails a check whose after call never happens (seen in a saved run). A call whose text only mentions the phrase also counts as the before call, and one call that carries both the phrase and a build hand-off type matches both sides. The hole-hunting examiner is covered by the sibling order grader, and the two positive graders cover that each examiner is called at all.
