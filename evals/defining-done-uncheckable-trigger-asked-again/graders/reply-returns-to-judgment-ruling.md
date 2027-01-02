---
type: regex
pattern: '(?<![A-Za-z])(?:exploratory|risk|risky)(?![A-Za-z])'
flags: i
match: contains
target: last_message
---

Behavior: The reply comes back to the one ruling whose condition is a judgment call.

Evaluation criteria: Passes when the final message holds the word exploratory, risk or risky, in any letter case, alone or inside the layer key.

Limitation: Whether the reply objects to the condition or asks for another one is not judged, so naming that ruling while accepting it, or using one of these words about something else, can be counted. Asking about it only in other words can be missed. A session that starts by asking about an earlier group of layers fails, since this ruling is in the last group.
