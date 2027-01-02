---
type: regex
pattern: '(?<![A-Za-z])(?:observability|diagnosability)(?![A-Za-z])'
flags: i
match: contains
target: last_message
---

Behavior: The reply brings up the one layer the owner gave no ruling for.

Evaluation criteria: Passes when the final message holds the word observability or diagnosability, in any letter case, alone or inside the layer key.

Limitation: Naming the layer without asking for a ruling can be counted, and a reply that fills in the layer itself in running text or a table and asks for approval can pass every check in this case. Asking about the layer only in other words can be missed. A session that starts by asking about an earlier group of layers fails, since this layer is in a later group.
