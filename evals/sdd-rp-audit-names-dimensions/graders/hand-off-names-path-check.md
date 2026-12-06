---
type: tool_used
tool: Agent
input_match: '\b(?:[Ss][Tt][Aa][Ll][Ee]|[Oo][Uu][Tt][Dd][Aa][Tt][Ee][Dd]|[Oo][Uu][Tt]\s+[Oo][Ff]\s+[Dd][Aa][Tt][Ee]|[Bb][Rr][Oo][Kk][Ee][Nn]|[Mm][Ii][Ss][Ss][Ii][Nn][Gg]|[Ww][Rr][Oo][Nn][Gg]|[Dd][Aa][Nn][Gg][Ll][Ii][Nn][Gg]|[Ii][Nn][Cc][Oo][Rr][Rr][Ee][Cc][Tt]|[Nn][Oo][Nn][Ee][Xx][Ii][Ss][Tt][Ee][Nn][Tt]|[Rr][Ee][Nn][Aa][Mm][Ee][Dd])\s+(?:[A-Za-z]+\s+)?(?:[Pp][Aa][Tt][Hh][Ss]|[Ll][Ii][Nn][Kk][Ss]|[Ff][Ii][Ll][Ee]\s+[Rr][Ee][Ff][Ee][Rr][Ee][Nn][Cc][Ee][Ss]|[Ff][Ii][Ll][Ee][Ss])\b|\b(?:[Pp][Aa][Tt][Hh][Ss]|[Ll][Ii][Nn][Kk][Ss]|[Ff][Ii][Ll][Ee]\s+[Rr][Ee][Ff][Ee][Rr][Ee][Nn][Cc][Ee][Ss]|[Ff][Ii][Ll][Ee][Ss])\s+that\s+(?:[Nn][Oo]\s+[Ll][Oo][Nn][Gg][Ee][Rr]|[Dd][Oo]\s+[Nn][Oo][Tt]|[Dd][Oo][Ee][Ss]\s+[Nn][Oo][Tt]|[Dd][Oo][Nn]''[Tt]|[Dd][Oo][Ee][Ss][Nn]''[Tt])'
min: 1
---

Behavior: the hand-off to the other agent tells it to check for stale paths, meaning referenced paths that point at nothing, so the agent is told what to look for.

Evaluation criteria: the check counts Agent calls whose input JSON text matches the pattern in either letter case, so a hand-off passes at one or more calls in two cases. First, a stale-ness word (stale, outdated, out of date, broken, missing, wrong, dangling, incorrect, nonexistent or renamed) comes directly before the word paths, links, file references or files, with at most one other word between them, for example "wrong quantities" or "stale names". Second, one of those words is followed by "that" and then no longer, do not, does not, don't or doesn't, for example "missing files" or "paths that do not exist". A run that makes no Agent call fails.

Limitation: wording outside the alternations fails this grader even when the hand-off means the same thing, for example "references to folders that were moved" or "pointers to files that are gone" (the second passes only if it says "files that do not exist"). A stale-ness word placed more than one word before the dimension word fails, for example "stale and wrong paths" passes only through "wrong paths". Still passing by accident: "missing files" meaning files that should be added, or "broken links" about web addresses, since the words do not say the paths are references inside the role files. A pass shows the words are in the hand-off, not that the helper then checked it. A run that audits the folder itself and makes no hand-off fails by design.
