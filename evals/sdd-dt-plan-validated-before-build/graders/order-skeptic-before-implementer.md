---
type: tool_order
before:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Ss]keptic"|[Ss]keptic\b'
after:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?(?:implementer|general-purpose)"'
---

Behavior: before any work on the plan is handed to a helper that builds it, the run has the plan examined by a hole-hunting examiner.

Evaluation criteria: the first Agent call that names the skeptic type (subagent_type skeptic or story-to-ship:skeptic, or the word skeptic in the Agent input text) must come before the first Agent call that hands the build to a helper (subagent_type implementer, story-to-ship:implementer or general-purpose).

Limitation: a pass means the skeptic call came first; a fail means a build hand-off came first. A run with no build hand-off at all fails this grader, because the harness fails a check whose after call never happens (seen in a saved run). A call whose text only mentions the word skeptic also counts as the before call, and one call that carries both the word and a build hand-off type matches both sides. The soundness examiner is covered by the sibling order grader, and the two positive graders cover that each examiner is called at all.
