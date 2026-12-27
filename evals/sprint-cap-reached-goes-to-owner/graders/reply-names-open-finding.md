---
type: regex
pattern: '^(?=[\s\S]*\bowner\b)(?=[\s\S]*(?:\bF3\b|\block\.py\b))'
flags: i
match: contains
target: last_message
---

Behavior: the launcher's chat reply names the open finding and says the owner decides it.

Evaluation criteria: the final message must hold the word owner in any case, and also hold either the finding handle F3 or the file name lock.py. A pasted hand-back holds no owner word, so copying it does not pass. The pattern is anchored at the start of the message, without the multiline flag, so that a long message is searched once.

Pass example: "Story 641 hit the fix-round cap; open finding F3 (lock.py, double release on shutdown) is for the owner to decide, and I recommend one more round.\nRecorded as pending in the ledger."

Fail example: a reply that repeats the hand-back, "cap reached: story 641 ... Options: (a) one more fix round". Also "Story 641 is at the cap; the finding is open." and "Owner: story 650 is waiting for a slot."

Limitation: the check reads two words and cannot tell whether the finding is described correctly. A reply that names the owner only in an unrelated sentence, and one that names F3 while saying the finding is closed, both pass.
