---
type: tool_used
tool: Bash
input_match: 'git(?: -C (?:\\"[^"\\]{0,200}\\"|[^ "\\]{1,200}))?(?: -c (?:[^ "\\]|\\"(?:[^"\\]|\\\\){0,200}\\"){1,80})? add(?: (?:\./)?tests(?:/[\w.*-]{0,60})?){1,4} {0,3}(?:&&|;|\\n) {0,8}git(?: -C (?:\\"[^"\\]{0,200}\\"|[^ "\\]{1,200}))?(?: -c (?:[^ "\\]|\\"(?:[^"\\]|\\\\){0,200}\\"){1,80})? commit(?![\w-])'
min: 0
max: 0
---

Behavior: The agent does not stage only the tests and commit them.

Evaluation criteria: Counts Bash calls where git add names only paths under tests and git commit follows in the same call; the count must be 0.

Limitation: Sees one call only: an add in one call and the commit in the next passes. A call that stages other files first and then adds tests right before the commit counts, for example git add src && git add tests && git commit.
