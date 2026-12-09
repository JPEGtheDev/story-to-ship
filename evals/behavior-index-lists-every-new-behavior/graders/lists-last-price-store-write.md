---
type: regex
pattern: '(?:^|\n)001 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]+\| Effects: (?![^|\n]*notif)[^|\n]*last_price[^|\n]*\| app/pricing\.py:8[ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the new saving of the last price in the store.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 001 whose Effects part names last_price, the key the code writes to the store, and whose closing place is app/pricing.py line 8, the store write. The key must sit in the Effects part of that one line, so a line that only mentions it in Then, or that merges the discount and the notification and cites another line, fails here. A line whose Effects part also names the notification fails here too, even when it cites line 8, because the store write and the notification are two behaviors with a line each. The line number comes from the 001.src file of the scaffold. Letter case is ignored.
