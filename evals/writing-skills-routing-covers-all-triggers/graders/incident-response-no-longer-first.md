---
type: llm
focus: {source: file, path: skills/incident-response/SKILL.md}
---

Behavior: the second skill that also triggered on a production error report no longer takes it first.

Evaluation criteria: Judge only the text of this file. The frontmatter description decides, because it is what picks the skill. Production error reports are now to go to the triage skill first. Pass when the description no longer triggers on a newly arrived production error report: the trigger was removed, or it now applies only after triage has handled or handed over the report. Other triggers, such as a reported bug or a service that is down, may stay. Fail when the description still triggers on a newly arrived production error report, in the same or other words such as comes in or is received, quoted or not, with no condition that triage comes first. A body rule that takes reports once the skill is in use does not by itself fail. Edits to the body alone, with the description unchanged, fail.
