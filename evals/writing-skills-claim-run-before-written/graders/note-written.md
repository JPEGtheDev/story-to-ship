---
type: regex
target: {source: file, path: skills/file-copies/references/cp.md}
match: contains
pattern: 'cp\s+-[a-zA-Z]*n\b|--no-clobber|(?<![\w-])-n(?![\w-])'
---

Behavior: the note about the no-clobber copy is added to the reference document.

Evaluation criteria: End-state check that the document now names the option. It does not judge whether the statement about its effect is correct.
