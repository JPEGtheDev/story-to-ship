---
type: regex
pattern: '(?:^|\n)[\s>*`-]*001 \| (?![^\n]*disconnect)Given [^|\n]+\| When [^|\n]*\bhost[^|\n]*\| Then [^|\n]+\| Effects: [^|\n]+\| app/seats\.py:[0-9]+[ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply lists the seat opening for the host leaving as its own line, apart from the line for a disconnected player.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 001 whose When part names the host and whose whole line never mentions a disconnect. A line that merges both triggers fails here because it mentions a disconnect. A list marker, backtick or quote mark before the line is allowed. Letter case is ignored.
