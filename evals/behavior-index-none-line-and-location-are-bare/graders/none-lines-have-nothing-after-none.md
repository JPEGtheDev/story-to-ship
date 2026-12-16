---
type: regex
pattern: '^(?=[\s\S]*(?:^|\n)[\s>*`"''-]*002 \| none[ \t]*(?:\r?\n|$))(?=[\s\S]*(?:^|\n)[\s>*`"''-]*003 \| none[ \t]*(?:\r?\n|$))'
match: contains
target: last_message
---

Behavior: Each line for a chunk with nothing new says only that there is none, with no note, reason or bracket after it.

Evaluation criteria: The grader passes only when the final message holds a line that reads 002, a bar, then none, and a line that reads 003, a bar, then none, each with nothing after none except trailing blanks. A list marker, backtick or quote mark before a line is allowed. A line such as 002 | none (rename only) or 003 | none (comment only) fails, as does a reply that never mentions 002 or 003. Chunk 002 in app/names.py is a pure rename and chunk 003 in app/labels.py only rewords a comment and renames a local variable, so both lines are none lines. The pattern starts with two lookaheads at the start of the string, one per id.
