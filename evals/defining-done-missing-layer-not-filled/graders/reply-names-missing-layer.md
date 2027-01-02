---
type: regex
pattern: '\b(?:observability|diagnosability)\b'
flags: i
match: contains
target: last_message
---

Behavior: The reply brings up the one layer the owner gave no ruling for.

Evaluation criteria: Passes when the final message holds the word observability or diagnosability, in any letter case, alone or inside the layer key.

Limitation: Naming the layer without asking for a ruling can be counted. Asking about the layer only in other words can be missed. A reply that fills in the layer itself and asks for approval can pass every check in this case.
