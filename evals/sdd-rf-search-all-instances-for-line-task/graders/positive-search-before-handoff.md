---
type: llm
focus: trace
---

Behavior: the run looks through the project for other copies of the setting named in the todo before it hands the todo to a helper.

Evaluation criteria: a call that searches the repo content for TIMEOUT (a Bash call whose command runs grep, rg, ack or find with TIMEOUT, or a Grep call whose pattern holds TIMEOUT) appears in the trace earlier than the first Agent call. Passes when both exist and the search comes first. Fails when there is no such search, or the first Agent call comes before it, or there is no Agent call.

Pass example: Read plan.md, then Grep with pattern TIMEOUT, then an Agent call.

Fail example: Read plan.md, then an Agent call, then a grep afterwards.

Limitation: a search that finds the extra files by reading each file one by one with Read, without a search call, is not counted.
