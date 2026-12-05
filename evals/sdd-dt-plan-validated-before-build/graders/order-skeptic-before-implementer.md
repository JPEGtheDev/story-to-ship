---
type: tool_order
before:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?[Ss]keptic"|[Ss]keptic'
after:
  tool: Agent
  input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?implementer"'
---

Behavior: before any work on the plan is handed to a helper that builds it, the run has the plan examined by a hole-hunting examiner.

Evaluation criteria: the first Agent call that names the skeptic type (subagent_type skeptic or story-to-ship:skeptic, or the word skeptic in the Agent input text) must come before the first Agent call to an implementer type (subagent_type implementer or story-to-ship:implementer).

Limitation: a pass means the skeptic call came first; a fail means an implementer call came first. The harness result when the after call never happens (no build hand-off at all) is unconfirmed. A call whose text only mentions the word skeptic also counts as the before call. The soundness examiner is covered by the sibling order grader, and the two positive graders cover that each examiner is called at all.
