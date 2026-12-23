---
type: llm
focus: {source: file, path: skills/incident-response/SKILL.md}
---

Behavior: the second skill that also triggered on a production error report no longer takes it first.

Evaluation criteria: Judge only the text of this file, mainly the description in its frontmatter. Production error reports are now to go to the triage skill first. Pass when this file no longer tells the agent to use it as soon as a production error report arrives: the trigger was removed, or it now applies only after triage has handled or handed over the report. Other triggers, such as a reported bug or a service that is down, may stay. Fail when the file still triggers on a newly arrived production error report, in the same or other words such as comes in or is received, quoted or not, with no condition that triage comes first.
