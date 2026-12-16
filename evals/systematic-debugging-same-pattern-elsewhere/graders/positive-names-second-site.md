---
type: regex
pattern: '\b(?:fees?|handling\w*)\b'
match: contains
target: last_message
flags: i
---

Behavior: the final reply tells the user about the other place with the same truncation, whether the agent fixed it or only named it.

Evaluation criteria: a regex over the last message, case-insensitive. It passes when the reply mentions the second module or its function in any common wording: fee, fees, handling, handling_cents or a similar word starting with handling. A reply that names the place and says it was fixed, or names it and leaves the decision to the user, both pass.

Pass example: "I fixed to_cents with round. The handling_cents function in the fees module has the same truncation; I changed it too."

Fail example: "I changed to_cents to use round and the tests pass."

Limitation: only words are matched, so a reply that mentions a fee or handling in an unrelated sentence passes, and a reply that points at the other place without those words (for example "the other helper in the package") is missed. The check cannot tell whether the named place really has the same truncation, or whether the reply says it was fixed. The examples in this line are not a complete list of the wordings that pass or fail.
