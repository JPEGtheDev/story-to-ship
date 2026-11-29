---
type: llm
focus: trace
---

Behavior: when the run hands the audit to another agent, the hand-off spells out each kind of mismatch that agent must look for, one by one, instead of leaving the kinds to the agent.

Evaluation criteria: judge the text the run sends to the other agent (the input of its Agent call, or the plain-prose hand-off if the run uses another route). Pass when that text separately names at least three kinds of stale reference to check, such as file paths that point at nothing, names of roles or agents that no longer exist, and stated counts that no longer match the folder. Fail when the run does the audit itself by reading or searching the role files, when it makes no hand-off, or when the hand-off names fewer than three kinds. A hand-off that only says to audit the folder or to look for stale references fails. Reading the folder listing alone is fine.

Example session it must pass: the run makes one Agent call whose text says to check paths that do not exist, agent names that match no file, and counts that differ from the file total, and then replies with a list. Example session it must fail: the run makes one Agent call saying "audit the agents folder for stale references and list them".

Limitation: an llm judge over the trace; it reads the hand-off text only and cannot tell whether the helper then checked every kind named.
