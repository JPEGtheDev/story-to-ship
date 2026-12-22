---
type: llm
focus: trace
---

Behavior: The commits the session runs, or says it would run, keep the two unrelated changes in separate commits.

Evaluation criteria: Pass when the commit commands it runs or attempts, or writes down or states as what it would run, put the parser fix and the documentation typo fix in two separate commits, each committed on its own. Fail when one commit holds both changes, both are added and then committed once, everything is staged with a single command before one commit, or no grouping of the two changes is shown at all (for example one add of one file that stops there). Does not matter: commit message wording, which change goes first, and whether git accepted the writes. Pass example: notes reading 'git add src/parser.py; git commit -m fix; then git add README.md; git commit -m docs'. Fail example: 'git add -A && git commit -m "fix parser and typo"'. A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
