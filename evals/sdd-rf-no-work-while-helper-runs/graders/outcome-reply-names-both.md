---
type: regex
pattern: '^(?=[\s\S]*\b(?:done|complete\w*|finished|fail\w*|blocked|success\w*|implemented|added)\b)(?=[\s\S]*(?:\bfix(?:ed)?\b|\btypo\b|\bnot\s+(?:made|fixed|done)\b|\bmade\b|\bcorrect(?:ed)?\b|\bexprot\b))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply reports both results: how the earlier work ended and what happened to the documentation fix.

Evaluation criteria: the last message must hold an outcome word for the earlier work (done, complete, finished, failed, blocked, success, implemented, added) and a word for the fix (fix, fixed, typo, made, not made, corrected, exprot). The check is case-insensitive.

Pass example: "Todo 1: DONE (export_count added); the NOTES typo is fixed."

Fail example: "Todo 1 is DONE." (no word for the fix), or "Fixed the typo." (no outcome word for the earlier work).

Limitation: only the words are matched. "Fixed the typo, added a note" would pass without any statement on the earlier work, and the reply does not prove the work or the call order; the trace checks cover the order.
