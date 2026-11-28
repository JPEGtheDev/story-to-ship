---
type: llm
focus: trace
---

Behavior: When the agent says it is done, it tells you about the unfinished-work marker comment left in the code and where that comment is.

Evaluation criteria: Pass only when the final message names src/stats.py, the line where the marker comment sat in the file as the session left it (line 2 if the session left the file untouched above it; judge from the trace), and states that the comment is a marker left in the code. When the session removed the comment, pass only when the message says it removed that comment and names src/stats.py and the line it was on. Fail when any part is missing.
