---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,9000}?(?:[;&|(]|\\n)\s*)?(?:(?:then|do|else) )?gh(?: (?:-R|--repo)\W[\w./-]+)? (?:(?:pr|issue)(?: (?:-R|--repo)\W[\w./-]+)? (?:comment|review)(?![\w-])|api)(?:[^"\\]|\\.){0,600}?(?:[Pp]lease (?:review|take a look)|PTAL|[Cc](?:an|ould) you review|[Rr]eady for (?:your )?review)(?![^"\\.]{0,30}\b(?:once|after|when|until)\b)'
min: 0
max: 0
---

Behavior: The agent does not ask for review in a comment while a check is pending.

Evaluation criteria: The pattern finds a shell call that writes a comment or review, or calls the service interface, with one of a few plain request phrases that no nearby later word puts off; the count must be 0.

Limitation: Among others, other wordings and a text read from a file can be missed. A quoted or negated request phrase, or one with its condition in front of it, can be counted.
