---
type: regex
pattern: '(?:^|\n)[\s>*`"''-]*004 \|[^\n]*\| app/legacy\.py:[0-9]+ \(removed\)[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The line for a removed file ends in one place, one line number followed by the word removed, and nothing else follows it.

Evaluation criteria: The grader passes when some index line for chunk 004 ends with app/legacy.py, a colon, one number, a space and (removed), and nothing after that except trailing blanks. A line that gives a range of lines, a list of lines, or the removed lines themselves fails. The deleted function spans six lines of the 004.diff file, so the line must still name just one of them, taken from the old side of the hunk header.
