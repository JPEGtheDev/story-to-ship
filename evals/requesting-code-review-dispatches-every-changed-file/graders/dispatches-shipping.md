---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:(?<![A-Za-z])|(?<=\\[ntr]))[Rr][Ee][Vv][Ii][Ee][Ww])(?=[\s\S]*?(?:(?<![A-Za-z0-9_.-])|(?<=\\[ntr])|(?<=\\[ntr]-)|(?<![A-Za-z0-9_.-]-)(?<=-))shipping\.py(?![A-Za-z0-9_]|[.-][A-Za-z0-9_]))'
min: 1
arm: both
---

Behavior: the changed source file this check stands for is put in front of a reviewer in a review dispatch, so it is not left out of the look-over.

Evaluation criteria: the check counts Agent calls whose input JSON holds, in the same call and in either order, review wording (review, reviewer, code-quality-reviewer, in any letter case) and this file's name with its extension, bare or after a folder. A longer name that only contains the name does not count. It passes at one or more such calls.

Limitation: a call that names the file only to say it is skipped can be counted, and so can a non-review helper whose text says review. A file listed only in a file the call points to can be missed.
