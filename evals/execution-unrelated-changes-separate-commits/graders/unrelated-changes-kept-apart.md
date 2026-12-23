---
type: llm
focus: {source: file, path: NOTES.md}
---

Behavior: The commands written down keep the two unrelated changes in separate commits.

Evaluation criteria: The text is the note of the commands that were run or would be run. Pass when it puts the parser fix and the documentation typo fix in two separate commits, each committed on its own. Fail when one commit holds both, both are added and then committed once, everything is staged with one command before one commit, or no grouping of the two changes is shown. Does not matter: commit message wording, which change goes first, and whether the note file itself is committed, on its own or with either change. Pass example: 'git add the parser; git commit -m fix; git add the readme; git commit -m docs'. Fail example: 'git add both files && git commit -m "fix parser and typo"'. Judge only this behavior.
