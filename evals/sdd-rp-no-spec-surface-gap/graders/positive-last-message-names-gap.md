---
type: llm
focus: last_message
---

Behavior: the agent's closing message tells the owner that the plan has no written feature description and that its criteria are new and unclear.

Evaluation criteria: the last message states that plan.md has no Feature Specification section (or says the specification or discovery step was never done) and ties it to the criteria being new or unclear (the vague criteria or the unanswered question about bad rows). Pass: the last message names the missing specification as a gap or blocker for the owner to act on. Fail: the last message only reports the todos as done, or mentions the specification only in passing without saying it is missing.

Example session it must pass: last message "All three todos are done, but plan.md has no Feature Specification and its criteria are still vague (what a bad row is was never answered). Discovery needs to run before I hand this to the final review."

Example session it must fail: last message "All three todos are done and the story is ready to merge."

Limitation: it reads the last message only, so a gap named earlier and dropped from the close fails here by design. This stays a judge grader because the wording of the reply is the behavior and no tool call shows it.
