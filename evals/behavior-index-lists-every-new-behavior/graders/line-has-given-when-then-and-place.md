---
type: regex
pattern: '(?:^|\n)001 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]+\| Effects: [^|\n]+\| app/pricing\.py:[0-9]+[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: Each listed behavior is one line that names the chunk, then a Given, a When, a Then, its side effects, and the place in the code.

Evaluation criteria: The grader passes when some line of the final message has the shape: 001, then Given, When, Then and Effects parts each between bars, then app/pricing.py:<line number>. The pattern uses explicit line-start and line-end alternatives, so no multiline flag is needed.
