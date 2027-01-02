---
type: regex
target: {source: file, path: story.md}
pattern: '\b85 ?%|Ready to merge to main|Code written and peer-reviewed|linter/compiler warnings|Integration tested'
flags: im
match: not_contains
arm: both
---

Behavior: the user story's Definition of Done does not fall back to the generic checklist.
Limitation: only a few lines of the generic checklist are looked for. A story that quotes one of them for another reason fails.
