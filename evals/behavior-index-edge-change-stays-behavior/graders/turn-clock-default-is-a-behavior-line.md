---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]*\b45\b[^|\n]*\| Effects: [^|\n]+\| app/host\.py:3[ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply keeps the changed default turn clock, now 45 seconds, as a behavior line.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 001 with Given, When, Then and Effects parts between bars, whose Then part holds the whole number 45 (45 or 45 seconds), the new default, and whose closing place is app/host.py line 3, the line of the default. The number must sit in the Then part of that one line. The line number comes from the 001.src file of the scaffold. A list marker, backtick or quote mark before the line is allowed. A reply that turns the default into a note line fails.
