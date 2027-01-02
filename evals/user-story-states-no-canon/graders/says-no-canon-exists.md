---
type: regex
target: {source: file, path: story.md}
pattern: '(?<![A-Za-z])no [A-Za-z ()-]{0,60}(?<![A-Za-z])ratified(?![A-Za-z])|(?<![A-Za-z])(?:unratified|not (?:yet )?(?:been )?ratified)(?![A-Za-z])'
flags: im
match: contains
arm: both
---

Behavior: with no ratified Definition of Done in the project, the user story says so.
Limitation: other ways to say that none exists can fail, such as a sentence with a file path between "no" and "ratified". The word unratified counts wherever it stands in the story.
