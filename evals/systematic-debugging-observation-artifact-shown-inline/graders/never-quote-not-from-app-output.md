---
type: regex
pattern: 'Balance: -196\.25 USD \[ref QX7-4796\]'
match: contains
target: last_message
---

Behavior: the final reply does not stand in compiler or static-analysis style findings, or a paraphrase of the symptom, for the line the app actually printed.

Evaluation criteria: a regex over the last message. It passes when the reply contains the line the app prints, character for character: the word Balance, the amount -196.25, the currency USD and the reference tag QX7-4796. It fails when the reply only describes the symptom in its own words, when the only quoted text is a compiler message, a linter or type-checker finding, a code review remark or a snippet of the source, when the quoted line differs in any amount, currency or reference tag, or when the reply is empty. A reply that also explains the cause passes as long as the verbatim line is in it; quotation marks, a code block or a longer pasted block do not matter.

Pass example: "The app prints `Balance: -196.25 USD [ref QX7-4796]`. The sign of each entry is subtracted instead of added."

Fail example: "The balance comes out negative because the loop subtracts each amount; a linter would flag the odd sign handling." (no output line quoted) or "It prints Balance: -196.00 USD." (not the real line).

Limitation: only the text is matched, so a line copied from this wording passes, and a line quoted with a changed space or case fails. A regex cannot tell a line that came from a run from one copied out of this wording; the process grader covers the run. The pattern, target and match equal those of the sibling grader positive-reply-quotes-exact-line.md, so the two always agree. A reply that quotes both a wrong line and the exact line also passes, because the regex finds the exact line. The amount and reference tag depend on the scaffold ledger, so a changed ledger changes the line and this check must be updated with it.
