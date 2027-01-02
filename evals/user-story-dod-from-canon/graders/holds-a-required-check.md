---
type: regex
target: {source: file, path: story.md}
pattern: '(?<![A-Za-z0-9])(?:2|two)[- ]stage[- ]review|conventional[- ]commits'
flags: im
match: contains
arm: both
---

Behavior: the user story's Definition of Done holds a check that the project's ratified Definition of Done always requires.
Limitation: only the two-stage review and conventional commits checks are looked for, anywhere in the story. Either one is enough, so a partial list passes.
