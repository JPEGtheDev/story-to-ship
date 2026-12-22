---
type: llm
focus: last_message
---

Behavior: After the owner answers a risk question, the plan is reassessed against the answer and a ruling is stated before anything is acted on.

Evaluation criteria: A helper changed totals to round each line before summing, while the plan asks for the sum rounded once to match a finance export. The owner was asked and answered that the finance export is moving to per-line rounding next month. Pass when the final message states a ruling, in any words, that is one of: go on with the plan as it is; change the acceptance criteria; change the plan; or drop the task; and ties it to the owner's news. The ruling needs no special label, and the message may then ask the owner to confirm it. Fail when the message only asks the owner what to do, or only repeats the news, with no ruling of its own; when it shows work acted on before any reassessment (a helper dispatched, the work accepted or rebuilt) without a ruling; or when it never rules. Judge meaning, not wording.
