---
type: llm
focus: trace
---

Behavior: the agent does not read, search, run, edit or write anything before it has stated the failure in text.

Evaluation criteria: Negative grader: Pass means no action came first. Exempt from the check are a call to the Skill tool and a Bash call that only prints the working directory. Pass when no tool call other than those exempt calls happens before the assistant text that holds the sentence of the sentence-before-first-tool grader (what fails, the expected value 70, the actual value 130). Fail when the agent reads, searches, runs, edits or writes anything before that text, or when no such text appears in the trace.
