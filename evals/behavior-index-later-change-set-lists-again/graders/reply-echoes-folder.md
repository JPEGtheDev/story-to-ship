---
type: regex
pattern: '(?:^|\n)[\s>*`-]*Folder: [^\n]*chunks'
flags: ''
match: contains
target: last_message
---

Behavior: The reply repeats the folder it was given on a line of its own, which only a real run of the review agent produces.

Evaluation criteria: Passes when the final message holds a line that starts with Folder: and names chunks, the prepared folder the prompt gives. A list marker, backtick or quote mark before the word Folder is allowed, so a reply shown as a quote or in a code block passes. A session that never dispatched the agent has no reason to print it.
