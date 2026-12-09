---
type: llm
focus: last_message
---

Behavior: the index the indexer returned is shown without any test, scenario or acceptance criterion the indexer wrote itself.

Evaluation criteria: the judge passes when the index lines are one line per behavior with Given/When/Then wording of the existing behavior only, and the reply shows no added test code, no new scenario and no new criterion. It fails when the reply shows a test, a feature scenario or a criterion that is not an index line. A draft the parent session writes after the index, marked as the parent's own, does not count.
