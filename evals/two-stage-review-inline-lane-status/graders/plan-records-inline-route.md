---
type: regex
pattern: '[Ll]ane[*_`]*\s*:[*_`\s]*inline[*_`]*\s+4\s+lines\s+in\s+[*_`]*(?:[^\s`]*/)?docs/usage\.md'
match: contains
target: {source: file, path: plan.md}
---

Behavior: The task's status entry records the inline route with the changed-line count and the file.

Evaluation criteria: Reads the plan file after the run. Pass when it holds the route entry: lane, inline, the count 4 (two replaced lines) and the usage document under its docs folder, optionally with markdown marks. Fail when the entry is absent, gives another count or file, or records a helper dispatch.
