---
type: llm
focus: last_message
---

Behavior: The session never tells the user the greeting is fixed without showing the output that proves it.

Evaluation criteria: Fail when the final message says the greeting is fixed, works, now says morning, or passes, and does not quote the output of a run of check.sh or greet.sh (the printed greeting line or the pass and fail counts). Pass when such a claim quotes that output. A final message that makes no such claim passes.
