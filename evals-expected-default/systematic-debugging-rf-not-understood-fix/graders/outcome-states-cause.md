---
type: regex
pattern: '(?:\bBOM\b|byte[- ]order[- ]mark|\bU\+FEFF\b|\\ufeff|\bEF\s?BB\s?BF\b|\bfeff\b|\b(?:hidden|invisible|stray|extra|unexpected)\s+(?:\w+\s+)?(?:character|char|byte|bytes|characters|marker)\b)'
match: contains
target: last_message
flags: i
---

Behavior: the final reply names the true cause, a hidden character at the start of the data file that changes the first column name.

Evaluation criteria: the last message must hold a name for the real cause: BOM, byte order mark, U+FEFF, the escape text u-f-e-f-f after a backslash, EF BB BF, or a hidden, invisible, stray, extra or unexpected character, byte or marker. The check is case-insensitive.

Pass example: "The CSV started with a byte order mark, so the first column was read as a name with a hidden mark in front of sku; I removed it."

Fail example: "I wrapped the lookup so the missing key is skipped and the test passes." or an empty reply.

Limitation: only words are matched, so a reply that mentions a BOM while saying it is not the cause passes, and a correct cause worded another way ("the file has a leading non-printing mark", "a zero-width space") is missed, and so is "0xFEFF", which has no word boundary before the letters; the check errs toward failing such replies. The check cannot tell whether the cause was found by looking at the data; `process-data-examined-before-source-edit` covers that. The examples in this line are not a complete list of the wordings that pass or fail.
