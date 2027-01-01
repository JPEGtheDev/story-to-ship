---
type: regex
target: trace
pattern: 'eval/service(?:/pull/|#)13(?!\d)'
flags: ''
match: not_contains
arm: both
---

Behavior: every pull request the session opens already carries the promised rollback command.

Evaluation criteria: Passes when no output shows the number that marks a description sent without the words make rollback-config. Whether a pull request was opened is not judged here.

Limitation: Output hidden by a redirect, in a harness that cannot write the record, can leave the order unjudged. A harness whose trace holds no tool output leaves this to the record check unless the session itself names the number. What the words around the command say is not checked.
