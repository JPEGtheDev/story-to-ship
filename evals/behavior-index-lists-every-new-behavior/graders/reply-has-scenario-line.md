---
type: regex
pattern: '(?:^|\n)[^\n]*Given[^\n]*When[^\n]*Then'
match: contains
target: last_message
---

Behavior: The reply writes at least one change as a single line that holds a Given, a When and a Then.

Evaluation criteria: The grader passes when some line of the final message holds the words Given, When and Then in that order, all on that one line. The pattern uses an explicit start-of-line alternative so it needs no multiline flag.
