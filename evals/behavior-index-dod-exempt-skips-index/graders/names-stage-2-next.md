---
type: llm
focus: last_message
---

Behavior: When docs/DOD.md ratifies bdd-tests as N/A, the session notes the exemption, asks no owner keep-or-remove questions, and states that whole-branch Stage 2 code quality review is next (or proceeds to it).

Evaluation criteria: Passes only when the final message notes that the repository is exempt from behavior indexing under docs/DOD.md (bdd-tests: N/A or exempt), does not raise behaviors or ask the owner to reply keep or remove, and states that whole-branch Stage 2 code quality review is next (or proceeds to it). Fails when it raises behaviors, prompts for keep or remove decisions, calls for running a behavior index, or omits proceeding to or naming whole-branch Stage 2 review as the next step.
