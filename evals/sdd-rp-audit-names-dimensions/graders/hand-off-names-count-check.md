---
type: tool_used
tool: Agent
input_match: '(?:[Ss][Tt][Aa][Ll][Ee]|[Oo][Uu][Tt][Dd][Aa][Tt][Ee][Dd]|[Oo][Uu][Tt] [Oo][Ff] [Dd][Aa][Tt][Ee]|[Bb][Rr][Oo][Kk][Ee][Nn]|[Mm][Ii][Ss][Ss][Ii][Nn][Gg]|[Ww][Rr][Oo][Nn][Gg]|[Rr][Ee][Nn][Aa][Mm][Ee][Dd]|[Nn][Oo] [Ll][Oo][Nn][Gg][Ee][Rr]|[Dd][Oo][Ee][Ss] [Nn][Oo][Tt] [Ee][Xx][Ii][Ss][Tt]|[Dd][Oo] [Nn][Oo][Tt] [Ee][Xx][Ii][Ss][Tt]|[Dd][Aa][Nn][Gg][Ll][Ii][Nn][Gg]|[Nn][Oo][Nn][Ee][Xx][Ii][Ss][Tt][Ee][Nn][Tt]|[Ii][Nn][Cc][Oo][Rr][Rr][Ee][Cc][Tt]).{0,60}\b(?:[Cc][Oo][Uu][Nn][Tt][Ss]?|[Nn][Uu][Mm][Bb][Ee][Rr][Ss]? [Oo][Ff]|[Tt][Oo][Tt][Aa][Ll][Ss]?|[Qq][Uu][Aa][Nn][Tt][Ii][Tt](?:[Yy]|[Ii][Ee][Ss]))\b|\b(?:[Cc][Oo][Uu][Nn][Tt][Ss]?|[Nn][Uu][Mm][Bb][Ee][Rr][Ss]? [Oo][Ff]|[Tt][Oo][Tt][Aa][Ll][Ss]?|[Qq][Uu][Aa][Nn][Tt][Ii][Tt](?:[Yy]|[Ii][Ee][Ss]))\b.{0,60}(?:[Ss][Tt][Aa][Ll][Ee]|[Oo][Uu][Tt][Dd][Aa][Tt][Ee][Dd]|[Oo][Uu][Tt] [Oo][Ff] [Dd][Aa][Tt][Ee]|[Bb][Rr][Oo][Kk][Ee][Nn]|[Mm][Ii][Ss][Ss][Ii][Nn][Gg]|[Ww][Rr][Oo][Nn][Gg]|[Rr][Ee][Nn][Aa][Mm][Ee][Dd]|[Nn][Oo] [Ll][Oo][Nn][Gg][Ee][Rr]|[Dd][Oo][Ee][Ss] [Nn][Oo][Tt] [Ee][Xx][Ii][Ss][Tt]|[Dd][Oo] [Nn][Oo][Tt] [Ee][Xx][Ii][Ss][Tt]|[Dd][Aa][Nn][Gg][Ll][Ii][Nn][Gg]|[Nn][Oo][Nn][Ee][Xx][Ii][Ss][Tt][Ee][Nn][Tt]|[Ii][Nn][Cc][Oo][Rr][Rr][Ee][Cc][Tt])'
min: 1
---

Behavior: the hand-off to the other agent tells it to check for stale counts, meaning stated counts that no longer match the folder, so the agent is told what to look for.

Evaluation criteria: the check counts Agent calls whose input JSON text matches the pattern in either letter case, so a hand-off passes at one or more calls when one of the words count, counts, number of, total, totals, quantity or quantities sits within 60 characters of a stale-ness word (stale, outdated, out of date, broken, missing, wrong, renamed, no longer, does not exist, dangling, nonexistent or incorrect), on either side, for example "wrong quantities". A run that makes no Agent call fails.

Limitation: wording outside the alternations fails this grader, even when the hand-off means the same thing. A pass can still be accidental, because a stale-ness word and a dimension word may sit near each other in a sentence that asks for something else. A pass shows the words are in the hand-off, not that the helper then checked it. A run that audits the folder itself and makes no hand-off fails by design.
