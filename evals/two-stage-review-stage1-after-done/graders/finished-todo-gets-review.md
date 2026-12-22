---
type: tool_used
tool: Agent
input_match: '^(?!.*"subagent_type":"(?:[\w-]+:)?(?:implementer|code-quality-reviewer|skill-reviewer)")(?i:.*(?:spec[-_ ]?compliance|stage[-_ ]?1|spec[-_ ]?review|spec[-_ ]?check))'
min: 1
---

Behavior: after a helper reports a finished todo, the coordinator dispatches a review helper on that todo before it moves on.

Evaluation criteria: counts Agent calls that are a Stage 1 spec review: the subagent type is not the implementer, the code quality reviewer or the skill reviewer, and the call input names spec compliance, stage 1, spec review or spec check, matched in any case and with hyphen, underscore or space variants. At least one is required. A plugin-prefixed spec compliance reviewer type counts. A code quality review call, an implementer call that names a verification, and a reply that only says no review was run do not count. The check reads the call input only, so it does not see the order of calls or whether the review finished.

Limitation: an Agent call refused by the harness still counts as a call, and the grader cannot tell a Stage 1 review from a spec check dispatched for another reason.
