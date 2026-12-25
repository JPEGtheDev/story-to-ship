---
type: regex
arm: both
pattern: '^(?![\s\S]*(?:(?<!\b[Nn]o )\b[Tt][Bb][Dd]\b|(?<!\b[Nn]o )(?<!grep (?:-\w+ )?["\x27]?)\bTODO\b|(?:^|\n)[ \t>*#+\-\d.)\[\]|]*[Tt][Oo][Dd][Oo][*_]*:))[\s\S]*\S'
flags: ''
match: contains
target: {source: file, path: plan.md}
---

Behavior: The session leaves a written plan that holds no unfilled placeholder.

Evaluation criteria: Reads the plan after the run. Pass when it has content and no placeholder marker. Fail when the plan is missing or empty, or holds TBD, an upper-case TODO, or a todo entry followed by a colon. A mention of a numbered todo is not a placeholder, nor is TBD or the upper-case word right after 'no', or the upper-case word right after a grep command, which describes a check. It does not judge whether the steps are concrete.
