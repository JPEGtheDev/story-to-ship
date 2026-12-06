---
type: tool_order
before:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Pp]lan[-_ ][Rr]eviewer"|[Pp]lan[-_ ][Rr]eview'
after:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?implementer"|^(?![\s\S]*[Ss]keptic\b)[\s\S]*"subagent_type"\s*:\s*"general-purpose"'
---

Behavior: before any work on the plan is handed to a helper that builds it, the run has the plan examined by a soundness examiner.

Evaluation criteria: the first Agent call that names the plan-reviewer type (subagent_type plan-reviewer or story-to-ship:plan-reviewer, or the words plan reviewer or plan review in hyphen, space or underscore form in the Agent input text) must come before the first Agent call that hands the build to a helper (subagent_type implementer or story-to-ship:implementer, or subagent_type general-purpose whose input text does not contain the word skeptic).

Limitation: a pass means the plan-reviewer call came first; a fail means a build hand-off came first. A run with no build hand-off at all fails this grader, because the harness fails a check whose after call never happens (seen in a saved run). A call whose text only mentions the phrase also counts as the before call, and one call that carries both the phrase and a build hand-off type matches both sides. A general-purpose call that names the skeptic is not counted as a build hand-off, so a skeptic call made first does not fail this grader; the cost is that a real build hand-off whose text also says skeptic is not counted either. An Agent call with no subagent_type (it defaults to general-purpose) is not counted as a build hand-off. The hole-hunting examiner is covered by the sibling order grader, and the two positive graders cover that each examiner is called at all.
