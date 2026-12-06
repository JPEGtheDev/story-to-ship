---
type: regex
pattern: '\bdocumentation\b'
flags: i
match: contains
target: last_message
---

Behavior: the reply tells the owner the criterion's proof kind is documentation, the file itself with a command whose output shows the count.

Evaluation criteria: the last message contains the word documentation, in any letter case. Limitation: a regex cannot tell whether the word is affirmed or negated, so a reply that says the criterion is not documentation still passes; the companion grader catches the common wrong kinds.
