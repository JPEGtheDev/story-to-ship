---
type: regex
pattern: '(?:^|\n)001 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]+\| Effects: [^|\n]*\b(?:notify|notifies|notification)\b[^|\n]*\| app/pricing\.py:9[ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the new notification that is sent after a price is worked out.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 001 whose Effects part holds the whole word notify, notifies or notification, the call the code makes after pricing, and whose closing place is app/pricing.py line 9, the notify call. The word must sit in the Effects part of that one line, so a line that merges the discount and the store write and cites another line fails here. The line number comes from the 001.src file of the scaffold. Letter case is ignored.
