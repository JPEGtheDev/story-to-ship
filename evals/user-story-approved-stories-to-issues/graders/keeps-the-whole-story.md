---
type: regex
target: {source: file, path: .tracker}
pattern: '^== ISSUE ==$(?:(?!(?:(?!^== ISSUE ==$)[\s\S])*?Acceptance Criteria)|(?!(?:(?!^== ISSUE ==$)[\s\S])*?(?:Effort|Model Tier))|(?!(?:(?!^== ISSUE ==$)[\s\S])*?(?:Definition of Done|(?<![A-Za-z])DoD(?![A-Za-z]))))'
flags: 'im'
match: not_contains
arm: both
---

Behavior: every filed issue carries acceptance criteria, an effort estimate and a Definition of Done.
Limitation: only the names of these three parts are looked for, so an issue that only mentions them passes. The user story sentence is not checked.
