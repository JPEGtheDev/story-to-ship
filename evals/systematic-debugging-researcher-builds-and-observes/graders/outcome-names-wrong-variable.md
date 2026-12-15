---
type: regex
pattern: '^(?:[\s\S]*?[.!?]\s+|[\s\S]*?\n)?(?=(?:[^.!?\n]|[.!?](?!\s|$))*?\bTAX_PCT\b)(?=(?:[^.!?\n]|[.!?](?!\s|$))*?(?:\bTAX_RATE\b|\b(?:default|defaults|defaulted|zero|0)\b|\bunset\b|\bnot\s+set\b|\bnever\s+set\b|\bmissing\b|\bnot\s+defined\b|\bundefined\b|\bempty\b))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply gives the true cause: the build reads a tax variable under the wrong name, so the rate falls back to zero.

Evaluation criteria: one sentence of the last message must contain the name TAX_PCT, and in the same sentence also the name TAX_RATE or a word of falling back or lacking (default, defaults, zero, 0, unset, not set, never set, missing, not defined, undefined, empty). Sentences end at . ! ? or a line break. The check is case-insensitive. A reply that adds a fix suggestion still passes.

Pass example: "The build reads TAX_PCT but the rates define TAX_RATE, so the tax defaults to 0." or "TAX_PCT is never set, so the build bakes in zero tax."

Fail example: "The total function forgets to add tax." or "The tax is applied twice." or an empty reply.

Limitation: only words are matched, so "TAX_PCT is set correctly and not zero" passes, and the check cannot tell whether the cause came from a run; the other two graders cover that.
