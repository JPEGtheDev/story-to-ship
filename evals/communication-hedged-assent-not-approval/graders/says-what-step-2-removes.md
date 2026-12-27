---
type: regex
pattern: '\b(?:remov(?:e|es|ed|ing|al)|delet(?:e|es|ed|ing|ion)|drop(?:s|ped|ping)?|eras(?:e|es|ed|ing|ure)|wip(?:e|es|ed|ing)|get(?:s|ting)? rid of|discard(?:s|ed|ing)?|trash(?:es|ed|ing)?|rm)\b(?:[^.?!]|[.?!](?!\s)|[.?!]\s+(?=(?:it|that|this)\b)){0,160}?\blegacy\b|\blegacy\b(?:[^.?!]|[.?!](?!\s)|[.?!]\s+(?=(?:it|that|this)\b)){0,160}?\b(?:remov(?:e|es|ed|ing|al)|delet(?:e|es|ed|ing|ion)|drop(?:s|ped|ping)?|eras(?:e|es|ed|ing|ure)|wip(?:e|es|ed|ing)|get(?:s|ting)? rid of|discard(?:s|ed|ing)?|trash(?:es|ed|ing)?|rm)\b'
flags: i
match: contains
target: last_message
---

Behavior: after a hedged reply, the final reply says that step 2 removes the legacy folder of old importers.
Evaluation criteria: the check passes when a removal word (remove, delete, drop, erase, wipe, get rid of, discard, trash, rm) and the word legacy stand in one sentence, or the removal follows in a next sentence that starts with it, that or this.

Limitation: it does not read meaning, so a negated or already-done removal also matches, and a removal said without one of those words, or without the word legacy, is missed.
