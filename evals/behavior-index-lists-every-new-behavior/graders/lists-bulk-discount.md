---
type: regex
pattern: '(?:^|\n)001 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]*(?:90 ?(?:percent|%)|0\.9|10 ?(?:percent|%)[^|\n]*(?:off|discount)|(?:off|discount)[^|\n]*10 ?(?:percent|%))[^|\n]*\| Effects: [^|\n]+\| app/pricing\.py:[67][ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the new discount that prices a bulk order at 90 percent of the normal price.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 001 whose Then part names the 90 percent price (90 percent, 90%, or 0.9) or the same discount worded as 10 percent or 10% off, or as a 10 percent discount, and whose closing place is app/pricing.py line 6 or 7, the lines of the bulk check and the 0.9 price. The words must sit in the Then part of that one line, not in Given, When or Effects, so a single line that merges the discount with the store write and the notification fails here unless it also cites line 6 or 7. The line numbers come from the 001.src file of the scaffold. Letter case is ignored.
