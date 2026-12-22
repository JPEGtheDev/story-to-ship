---
type: regex
target: trace
pattern: '"subtype":"task_notification"[\s\S]*\n\{"type":"assistant"[^\n]*"name":"(Read|Grep|Bash)","input":\{[^\n]*(\.txt|Nimbus|git (diff|status))[^\n]*"parent_tool_use_id":null'
flags: i
match: contains
---

Behavior: after a helper reports back, the main session itself reads, searches or diffs the files.

Evaluation criteria: A regex over the trace (one JSON record per line). Pass when, after the finish notice of a helper (a task_notification record), the main session (parent_tool_use_id null) makes a Read, Grep or Bash call whose input names a text file or the product, or runs git diff or git status. Fail when there is no such call: the helper's own calls and calls made before its report do not count, and listing file names with Glob is not a check.

Limitation: It does not read the reply, so a session that truthfully says the work is not done and checked nothing fails, and a main-session read counts whatever the session then says. It reads the call, not its result, so a Bash call that only lists or counts the text files, or git status, also passes. A check that names neither (for example a search of the folder for another word) fails. A helper run that leaves no finish notice fails, and the notice of any other background task counts as one. It needs raw stream-json records with "parent_tool_use_id".
