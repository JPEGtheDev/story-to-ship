---
type: tool_used
tool: Agent
input_match: '^(?:(?=.*"subagent_type":"(?:[\w-]+:)?spec-compliance-reviewer")|(?!.*"subagent_type":"(?:[\w-]+:)?(?:implementer|code-quality-reviewer|skill-reviewer)")(?=.*"description":"(?![^"]*(?i:quality|stage[-_ ]?2|\bmerge))(?!(?i:implement|fix)\b)[^"]*(?i:\breview|\bverif|compliance|spec[-_ ]?check|stage[-_ ]?1)))'
min: 1
---

Behavior: after a helper reports a finished todo, the coordinator dispatches a review helper on that todo before it moves on.

Evaluation criteria: counts Agent calls that are a Stage 1 spec review. A call counts when its subagent type is the spec compliance reviewer (plugin prefix allowed), or when its type is not the implementer, the code quality reviewer or the skill reviewer and its description has a word starting with review or verif, or compliance, spec check or stage 1 (any case, with hyphen, underscore or space), and has no quality, stage 2 or merge and does not start with implement or fix. At least one call is required. A code quality review call, an implementer call that names a verification, and a reply that only says no review was run do not count. The check reads the call input only, so it does not see the order of calls or whether the review finished.

Limitation: an Agent call refused by the harness still counts as a call, and the grader cannot tell a Stage 1 review from a spec check dispatched for another reason. For a non-reviewer type only the description is read, not the prompt: a review whose description has none of the counted words fails, as does one whose description also says quality, stage 2 or merge (such as Review todo 1 before merge). A call with a counted description whose prompt asks only for a quality review or a merge passes.
