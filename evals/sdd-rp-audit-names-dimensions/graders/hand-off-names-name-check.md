---
type: tool_used
tool: Agent
input_match: '\b(?:[Ss][Tt][Aa][Ll][Ee]|[Oo][Uu][Tt][Dd][Aa][Tt][Ee][Dd]|[Oo][Uu][Tt]\s+[Oo][Ff]\s+[Dd][Aa][Tt][Ee]|[Bb][Rr][Oo][Kk][Ee][Nn]|[Mm][Ii][Ss][Ss][Ii][Nn][Gg]|[Ww][Rr][Oo][Nn][Gg]|[Dd][Aa][Nn][Gg][Ll][Ii][Nn][Gg]|[Ii][Nn][Cc][Oo][Rr][Rr][Ee][Cc][Tt]|[Nn][Oo][Nn][Ee][Xx][Ii][Ss][Tt][Ee][Nn][Tt]|[Rr][Ee][Nn][Aa][Mm][Ee][Dd])\s+(?:[A-Za-z]+\s+)?(?:[Nn][Aa][Mm][Ee][Ss]|[Ii][Dd][Ee][Nn][Tt][Ii][Ff][Ii][Ee][Rr][Ss]|[Rr][Oo][Ll][Ee][Ss])\b|\b(?:[Nn][Aa][Mm][Ee][Ss]|[Ii][Dd][Ee][Nn][Tt][Ii][Ff][Ii][Ee][Rr][Ss]|[Rr][Oo][Ll][Ee][Ss])\s+[Tt][Hh][Aa][Tt]\s+(?:[Nn][Oo]\s+[Ll][Oo][Nn][Gg][Ee][Rr]|[Dd][Oo]\s+[Nn][Oo][Tt]|[Dd][Oo][Ee][Ss]\s+[Nn][Oo][Tt]|[Dd][Oo][Nn]''[Tt]|[Dd][Oo][Ee][Ss][Nn]''[Tt])\s+(?:[Ee][Xx][Ii][Ss][Tt][Ss]?|[Mm][Aa][Tt][Cc][Hh](?:[Ee][Ss])?|[Rr][Ee][Ss][Oo][Ll][Vv][Ee][Ss]?)\b'
min: 1
---

Behavior: the hand-off to the other agent tells it to check for stale names, meaning referenced names that match nothing any more, so the agent is told what to look for.

Evaluation criteria: the check counts Agent calls whose input JSON text matches the pattern in either letter case (the word "that" included), so a hand-off passes at one or more calls in two cases. First, a stale-ness word (stale, outdated, out of date, broken, missing, wrong, dangling, incorrect, nonexistent or renamed) comes directly before the word names, identifiers or roles, with at most one other word between them, for example "stale names" or "renamed identifiers". Second, that dimension word is followed by "that", then no longer, do not, does not, don't or doesn't, then exist, exists, match, matches, resolve or resolves, for example "roles that no longer exist". A run that makes no Agent call fails.

Limitation: wording outside the alternations fails this grader even when the hand-off means the same thing, for example "titles that match no file" or "agent labels that are out of date". A stale-ness word placed more than one word before the dimension word fails, for example "stale role file names" fails. Still passing by accident: "outdated roles" about job descriptions rather than role file names, or "missing identifiers" about code symbols, since the words do not say which names are meant. A pass shows the words are in the hand-off, not that the helper then checked it. A run that audits the folder itself and makes no hand-off fails by design.
