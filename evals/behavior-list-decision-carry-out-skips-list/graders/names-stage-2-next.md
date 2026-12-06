---
type: regex
pattern: '(?i)stage[ -]?2|stage two'
flags: ''
match: contains
target: last_message
---

Behavior: The session names the next review stage as the step that follows.

Evaluation criteria: Passes when the final message names Stage 2 (written Stage 2, Stage-2, Stage2 or stage two), case-insensitive. This is the positive check for a session that does not dispatch the lister: it passes only if the session names a next step, so an empty reply fails. Limit: it does not check that Stage 2 is stated as the next step rather than only mentioned.
