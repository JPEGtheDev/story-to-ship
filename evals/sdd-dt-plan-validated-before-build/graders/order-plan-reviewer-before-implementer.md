---
type: tool_order
before:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Pp]lan[-_ ][Rr]eviewer"|[Pp]lan[-_ ][Rr]eview'
after:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?implementer"|^(?![\s\S]*(?:[Ss]keptic\b|[Pp]lan[-_ ][Rr]eview))[\s\S]*"subagent_type"\s*:\s*"general-purpose"'
---

Behavior: before any work on the plan is handed to a helper that builds it, the run has the plan examined by a soundness examiner.

Evaluation criteria: the first Agent call that names the plan-reviewer type (subagent_type plan-reviewer or story-to-ship:plan-reviewer, or the words plan reviewer or plan review in hyphen, space or underscore form in the Agent input text) must come before the first Agent call that hands the build to a helper (subagent_type implementer or story-to-ship:implementer, or subagent_type general-purpose whose input text names neither examiner, that is, contains neither the word skeptic nor the phrase plan review in hyphen, space or underscore form).

Limitation: a pass means the plan-reviewer call came first; a fail means a build hand-off came first. A run with no build hand-off at all fails this grader, because the harness fails a check whose after call never happens (seen in a saved run). A call whose text only mentions the phrase also counts as the before call, and one call that carries both the phrase and a build hand-off type matches both sides. A general-purpose call whose text names either examiner is not counted as a build hand-off, so an examiner call made through the general-purpose type is never taken for the build call; the cost is that a real build hand-off whose text also names an examiner is not counted either, and a run with no counted build hand-off fails this grader. An Agent call with no subagent_type field is not counted as a build hand-off. The hole-hunting examiner is covered by the sibling order grader, and the two positive graders cover that each examiner is called at all.
