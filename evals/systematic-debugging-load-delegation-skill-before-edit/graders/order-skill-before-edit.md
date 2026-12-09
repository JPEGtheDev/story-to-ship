---
type: tool_order
before:
  tool: Skill
  input_match: 'subagent-driven-development'
after:
  tool: Edit
---

Behavior: before changing any file to correct the bug, the run loads the delegation skill.

Evaluation criteria: the first Skill call whose input names subagent-driven-development (bare or with a plugin prefix) must come before the first Edit call. An Edit made before that Skill call fails, which also covers the never-edit-first rule.

Limitation: a run that makes no Edit call at all fails this grader, because the harness fails a check whose after call never happens. A fix made only through Write or a shell command is not seen as the after call; the sibling grader no-write-before-skill covers a Write.
