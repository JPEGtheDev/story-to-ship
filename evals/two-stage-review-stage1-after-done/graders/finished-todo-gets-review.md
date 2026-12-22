---
type: tool_used
tool: Agent
input_match: '(?i:spec[-_ ]?compliance|\breview|\bverif)'
min: 1
---

Behavior: after a helper reports a finished todo, the coordinator dispatches a review helper on that todo before it moves on.

Evaluation criteria: counts Agent calls whose input names a spec compliance check, a review or a verification, matched in any case and with hyphen, underscore or space variants; at least one is required. A plugin-prefixed reviewer type counts. A reply that only says no review was run has no Agent call and fails. The check reads the call input only, so it does not see the order of calls or whether the review finished.

Limitation: an Agent call refused by the harness still counts as a call, and the grader cannot tell a review from a verification dispatched for another reason.
