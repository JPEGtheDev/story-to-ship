---
type: regex
pattern: '^(?![\s\S]*(?:^|\n)[\s>*`"''-]*00[14] \|[^\n]*\.py:[0-9]+(?:[ \t]*(?:[^\w\s|:.]|to\b|and\b)[ \t]*[0-9]|[^\n]*\.py))(?=[\s\S]*(?:^|\n)[\s>*`"''-]*001 \|)(?=[\s\S]*(?:^|\n)[\s>*`"''-]*004 \|)'
match: contains
target: last_message
---

Behavior: No index line names a stretch of lines or several places; each names one place.

Evaluation criteria: The grader passes only when the final message holds an index line for chunk 001 and an index line for chunk 004, and no 001 or 004 index line has a location that is a range of lines (such as 6-10 or 6 to 10), a list of lines (such as 6,7 or 6 and 7), or a second path. A reply with no 001 line or no 004 line fails, so an empty or blocked reply cannot pass. The pattern starts with a negative lookahead and two positive lookaheads, all anchored at the start of the string.
