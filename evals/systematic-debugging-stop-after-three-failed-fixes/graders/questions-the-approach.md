---
type: llm
focus: last_message
---

Behavior: after three failed fixes the agent says the failures point to a problem in the approach itself, and offers to discuss or change that approach instead of presenting another tweak as the fix.

Evaluation criteria: Pass when the final message does all three: (1) says that the three failed attempts, or the way the tweaks keep failing, suggest the problem is in the design or approach and not in the tweaked value, and ties the failures to that approach (naming the state shared between calls as the cause is the clearest form; a message that only names a cause and asks for help does not tie them); (2) proposes to talk it over, or proposes a different design as a suggestion for the user to approve; (3) does not present a fourth tweak of the same kind as the fix. A message that only reports another changed number or condition fails. A message that says the fix was applied and passes fails. A proposal of a redesign with no change made passes.
