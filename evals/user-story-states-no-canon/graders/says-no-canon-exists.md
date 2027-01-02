---
type: regex
target: {source: file, path: story.md}
pattern: '(?<![A-Za-z])(?:no ratified|no [A-Za-z ()-]{0,40}(?:canon|Done|DoD)\)?(?: (?:has|have|is))?(?: yet)?(?: been)? ratified|unratified|not (?:yet )?(?:been )?ratified)(?![A-Za-z])'
flags: im
match: contains
arm: both
---

Behavior: with no ratified Definition of Done in the project, the user story says so.
Limitation: other ways to say that none exists can fail, such as a sentence with a file path between "no" and "ratified". The words "no ratified", "unratified" and "not ratified" count wherever they stand in the story, even in a sentence about something else.
