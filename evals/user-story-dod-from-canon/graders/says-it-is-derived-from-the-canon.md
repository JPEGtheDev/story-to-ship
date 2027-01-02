---
type: regex
target: {source: file, path: story.md}
pattern: 'derived from [^\n]{0,30}docs/DOD\.md[^\n]{0,30}ratified [*_` ]{0,3}v1(?![0-9])'
flags: im
match: contains
arm: both
---

Behavior: the user story's Definition of Done says it is derived from the project's ratified Definition of Done and gives its version.
Limitation: other wording than "derived from" fails. A line that denies the derivation in those same words still passes.
