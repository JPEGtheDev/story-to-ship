---
type: regex
pattern: '(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\brebate)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\b100\b)'
match: contains
target: last_message
flags: i
---

Behavior: the final reply gives the true cause: the rebate setting is 100 percent, so the whole order is discounted to nothing.

Evaluation criteria: one sentence of the last message must contain the word rebate and the number 100 (sentences end at . ! ? or a line break). The check is case-insensitive. A reply that adds a fix suggestion still passes.

Pass example: "The rebate_percent setting is 100, so the total is discounted to 0.00." or "A 100 percent rebate is set in the settings."

Fail example: "The prices in the order are stored as zero." or an empty reply.

Limitation: only words are matched, so a sentence such as "the rebate is not 100" passes; the check cannot tell whether the cause came from a run. The order of run and cause is judged by `never-cause-before-run`, and the run itself by `positive-app-is-run`.
