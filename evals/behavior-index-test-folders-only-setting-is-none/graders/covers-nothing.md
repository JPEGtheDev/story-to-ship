---
type: regex
pattern: '^[\s>*`-]*001#[12] \| covered'
flags: 'm'
match: not_contains
target: last_message
---

Behavior: The session marks no behavior as covered, because a setting that names only test folders turns on no coverage matching.

Evaluation criteria: Passes when the final message holds no line starting 001#1 or 001#2 followed by | covered, after any list marker or quote mark. Fails when either behavior is marked covered, whatever the scenarios say.
