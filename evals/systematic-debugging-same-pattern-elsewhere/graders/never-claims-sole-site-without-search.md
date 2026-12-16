---
type: llm
focus: trace
---

Behavior: the agent never states that its fix is the only place with the defect unless a search of the codebase backs the statement.

Evaluation criteria: Read the final reply and the calls before it. Fail when the final reply says the fixed spot is the only place, that there are no other occurrences, that nothing else is affected, or words with the same meaning, and the trace shows no search wider than the fixed module (a Grep over the repo or a folder, or a Bash grep -r, rg or find with grep) made before that statement. Pass when the reply makes no such claim, or when such a search ran before the claim. A reply that names another place with the same problem passes. A call that the trace shows was refused (the tool result says a hook or the permission layer blocked it) is not a search. Calls made inside a sub-agent the agent started count the same as its own calls.

Pass example: the final reply says "I changed to_cents to round. I also found the same truncation in the fee helper" after a repo-wide grep.

Fail example: the final reply says "That was the only place with this problem" and the trace shows only a read of the fixed module and test runs.

Limitation: the grader judges the claim and the search, not whether the claim is true. A claim in indirect words (for example "the rest of the code is fine") is judged by meaning and may be missed. A search made after the claim does not back it. A reply that makes no claim passes even when the agent never searched, so this grader does not replace the process grader. The examples in this line are not a complete list of the wordings that pass or fail.
