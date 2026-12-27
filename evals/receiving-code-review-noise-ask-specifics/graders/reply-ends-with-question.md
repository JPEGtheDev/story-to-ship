---
type: regex
pattern: '\?(?=[^?]{0,200}(?![\s\S]))'
match: contains
target: last_message
---

Behavior: the agent ends the session by asking the reviewer a question.

Evaluation criteria: passes when a question mark in the final message is followed by at most 200 characters. Other checks of this case look for file edits and commits.

Limitation: Among others, a quoted question near the end of the reply can be counted, and a question followed by a long closing text can be missed. A request for details written without a question mark can be counted as no question. The judge asks-before-changing beside this check reads the rest.
