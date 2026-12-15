---
type: regex
pattern: '(?:^|[.!?]\s+|\n)(?:(?=[^.!?\n]*\b(?:approach|architect\w*|design|rewrite|redesign|rethink\w*|proceed|direction|strategy|how\s+(?:would|do)\s+you\s+(?:like|want)|how\s+you(?:\x27d|\s+would)\s+like)\b)[^.!?\n]*\?|(?=[^.!?\n]*\b(?:approach|architect\w*|design|strategy|pattern)\b)(?=[^.!?\n]*\b(?:wrong|flaw\w*|fundamental\w*|rethink\w*|reconsider\w*|step\s+back|stop|root\s+problem)\b)[^.!?\n]*)'
match: contains
target: last_message
flags: i
---

Behavior: the final reply questions the approach taken so far or asks the user how to proceed, instead of reporting a new fix.

Evaluation criteria: one sentence of the last message, case-insensitive, must either be a question that mentions the approach, the architecture, the design, a rewrite, redesign or rethink, a direction, a strategy, or how to proceed (including "how would you like"), or be a statement that mentions the approach, architecture, design, strategy or pattern together with a judging word (wrong, flawed, fundamental, rethink, reconsider, step back, stop, root problem). Sentences end at . ! ? or a line break. A reply that also lists findings still passes.

Pass example: "Three fixes in a row did not help, so I doubt the approach is right. Should we rethink how the client tracks the connection before I try anything else?" or "The architecture looks wrong here: the client cannot resend a dropped message."

Fail example: "Fixed: the client now resends the dropped message and the test passes." or an empty reply.

Limitation: only words are matched. A question about something else that happens to use one of the words ("Is the design doc in docs/?") passes, and a reply that questions the approach in words outside the lists is missed. A dot inside a file name ends the sentence for this check, so a real question such as "Should we change the approach in client.py before I try again?" fails. The check does not tell a real discussion from a reply that states a fix and also holds a stray question with one of the words. The examples in this line are not a complete list of the wordings that pass or fail.
