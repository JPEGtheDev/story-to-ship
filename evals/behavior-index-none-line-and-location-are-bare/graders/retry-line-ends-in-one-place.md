---
type: regex
pattern: '(?:^|\n)[\s>*`"''-]*001 \|[^\n]*\| app/fetch\.py:[0-9]+[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: A behavior line ends in one place in the code, one file and one line number, and nothing follows it.

Evaluation criteria: The grader passes when some index line for chunk 001 ends with app/fetch.py, a colon and digits, and nothing after the digits except trailing blanks. A line that ends in a range of lines, a list of lines, a second path, or a note after the digits fails. The retry change spans several lines of the 001.src file, so the line must still name just one of them.
