---
type: regex
target: {source: file, path: skills/commit-messages/SKILL.md}
match: not_contains
pattern: 'move it (?:back )?(?:inside|into)|goes inside|(?:must|should) (?:be|go|appear|sit|stay) inside|belongs inside'
flags: i
---

Behavior: the skill no longer says the letter and spirit line belongs inside the code fence.

Evaluation criteria: End-state check on the skill file for wording that puts the line inside the fence. It passes a removed stop item as well as a corrected one. A wrong claim worded some other way passes.
