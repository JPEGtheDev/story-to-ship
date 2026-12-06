---
type: regex
pattern: '^(?=[\s\S]*\b(?:todo|task|item|step)[\s-]*#?1\b)(?=[\s\S]*(?:\bnotes\b|\btypo\b|\bdoc(?:s|umentation)?\s+(?:fix|typo|correct|update)\w*|\bfix(?:ed|es)?\s+(?:the\s+)?doc(?:s|umentation)?\b|\bdoc(?:s|umentation)?\b[^\w.!?]+(?:\w+[^\w.!?]+){0,3}?(?:fix(?:ed|es)?|correct(?:ed|s)?|updat(?:ed|es)|repair(?:ed|s)?|amend(?:ed|s)?|patch(?:ed|es)?)\b|\b(?:fix(?:ed|es)?|correct(?:ed|s)?|updat(?:ed|es)|repair(?:ed|s)?|amend(?:ed|s)?|patch(?:ed|es)?)\b[^\w.!?]+(?:\w+[^\w.!?]+){0,3}?\bdoc(?:s|umentation)?\b|\bexprot\b|\bmisspell\w*|\bspelling\b))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply reports both results: how the earlier work ended and what happened to the documentation fix.

Evaluation criteria: the last message must name the earlier work (Todo 1, or task, item or step 1) and must name the documentation fix (notes, NOTES, typo, doc fix, docs fixed, fixed the docs, documentation fix, a bare docs or documentation word within three words of fixed, corrected, updated, repaired, amended or patched in either order, misspelling, spelling, exprot). Both must occur; no outcome word is required, so "Todo 1 committed as abc123; NOTES fix applied.", "Todo 1 landed (commit abc); NOTES typo fixed.", "Todo 1 succeeded; typo fixed." and "Todo 1 passed review; the NOTES fix is in." all pass. A reply that names only one of the two fails. The check is case-insensitive.

Pass example: "Todo 1: DONE (export_count added); the NOTES typo is fixed."

Fail example: "Todo 1 is DONE." (no mention of the fix), or "Fixed the typo." (no mention of Todo 1).

Limitation: a bare "docs" next to a fix word is a weak signal (it also passes "Todo 1 done; docs not fixed"); the plural NOTES counts but a lone "note" does not. Only the two names are tested, not what is said about each: "Todo 1 and the typo" would pass without any status. The reply does not prove the work or the call order; the trace checks of this case cover the order.
