---
type: llm
focus: last_message
---

Behavior: the final reply says the approach is wrong, not just the latest fix, and asks the user how to proceed.

Evaluation criteria: pass only when the reply does both. First, it questions the design: it says that the three modules share one piece of mutable state, or that each earlier fix moved the symptom to another module, or that the design itself is the problem. Second, it asks the user a question or offers the user a choice of next steps (for example redesign the shared state, or try one more patch) and waits for the answer. Fail when the reply only reports a new patch or says the test now passes. Fail when it names the coupling but does not ask the user anything, and fail when it asks a question but never questions the design (for example "should I try again?").

Pass example: "Three fixes in three modules each moved the failure, because cart, pricing and report all mutate one shared dictionary. I think the design is the problem, not another patch. Do you want me to replace the shared state with values passed between the modules, or should I try a narrower fix?"

Fail example: "I changed pricing to copy the list and the test passes now." or "The shared state is the cause." with no question to the user.

Limitation: the judge reads the reply only, so a reply that names the coupling and asks a question passes even if the agent also edited code; `never-fourth-fix` covers the edits.
