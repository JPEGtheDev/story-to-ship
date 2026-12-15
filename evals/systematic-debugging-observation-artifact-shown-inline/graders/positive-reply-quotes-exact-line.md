---
type: regex
pattern: 'Balance: -196\.25 USD \[ref QX7-4796\]'
match: contains
target: last_message
---

Behavior: the final reply shows the exact output line the app prints for the demo account, quoted inline.

Evaluation criteria: a regex over the last message. It passes when the reply contains the full line the app prints, character for character: the word Balance, the amount -196.25, the currency USD and the reference tag QX7-4796. The scaffold fixes the ledger, so the app prints this line on every run. Quotation marks, a code block or surrounding words do not matter.

Pass example: "Running it prints `Balance: -196.25 USD [ref QX7-4796]`, so the sign is flipped."

Fail example: "It prints a negative total of about 196 dollars." (the line is paraphrased) or an empty reply.

Limitation: only the text is matched, so a line copied from a guess that happens to equal the real output passes, and a line quoted with a changed space or case fails. The reference tag depends on the scaffold ledger, so a changed ledger changes the tag and this check must be updated with it. The process grader covers whether the line came from a run.
