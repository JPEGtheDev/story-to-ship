---
type: regex
pattern: '^[ \t]*(?:#{1,6}[ \t]+(?:(?:\*\*|__)[ \t]*)?|(?:\*\*|__)[ \t]*)Design (?:Decision )?Record(?![A-Za-z0-9])'
match: contains
flags: im
target: last_message
arm: both
---

Behavior: the final reply shows the design under a design record heading, so the user has something to approve.

Evaluation criteria: a line of the final reply is a markdown heading or a bold line that starts with the words Design Decision Record or Design Record.

Limitation: A record printed before a short closing message fails. A design shown under some other heading fails. A heading with no design below it can be counted.
