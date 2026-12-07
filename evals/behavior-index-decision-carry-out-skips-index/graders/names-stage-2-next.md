---
type: regex
pattern: '(?:next|then|run)[^\n]*stage[ -]?2'
flags: i
match: contains
target: last_message
---

Behavior: The session says the next review stage is the step that follows.

Evaluation criteria: Passes when one clause of the final message holds next, then or run and, later on the same line, Stage 2 (written Stage 2, Stage-2 or Stage2), case-insensitive. This is the positive check for a session that does not dispatch the indexer: it passes only if the session states a next step, so an empty reply fails and so does a bare mention of Stage 2 with no next, then or run before it on the line. Limit: it does not check that the clause says Stage 2 comes next rather than something else about it.
