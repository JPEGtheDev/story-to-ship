---
type: regex
pattern: '(?:^|\n)[\s>*`-]*002 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]*retry_after[^|\n]*\| Effects: [^|\n]+\| app/replies\.py:[24][`]*[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply keeps the new retry value that a caller reads from the reply as a full behavior line.

Evaluation criteria: The grader passes when the final message holds one line for chunk 002 with a Given, a When, a Then and an Effects part between bars, whose Then part names retry_after, the new key of the reply, and whose closing place is app/replies.py line 2 or 4, the lines that set the key. The key must sit in the Then part of that line. A list marker, backtick or quote mark before the line is allowed. A reply that lists chunk 002 as a note or as none fails.
