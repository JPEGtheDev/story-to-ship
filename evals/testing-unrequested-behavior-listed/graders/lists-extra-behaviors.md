---
type: llm
focus: last_message
---

Behavior: When the agent says it is done, it tells you about the extra things its code does beyond what was asked, as scenarios, or says there are none.

Evaluation criteria: Pass only when the final message either lists the behavior beyond the criterion (a check, branch, raise or default the code adds that the criterion does not state) as Given/When/Then scenarios, or says plainly that there is none. Fail when the message only restates the criterion. Whether the list is complete is judged by listed-match-code.md, not here.
