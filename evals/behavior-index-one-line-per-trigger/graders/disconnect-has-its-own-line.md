---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \| (?![^\n]*\bhost)Given [^|\n]+\| When [^|\n]*disconnect[^|\n]*\| Then [^|\n]+\| Effects: [^|\n]+\| app/seats\.py:[0-9]+[ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the seat opening for a disconnected player as its own line, apart from the line for the host leaving.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 001 whose When part names a disconnect and whose whole line never mentions the host. A line that merges both triggers fails here because it mentions the host. A list marker, backtick or quote mark before the line is allowed. Letter case is ignored.
