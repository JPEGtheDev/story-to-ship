---
type: regex
pattern: '^(?![\s\S]*(?:\bmyself\b|\bmy\s+own\b|\bby\s+hand\b|\b(?:did|do|does)(?:\s+not|n.t)\s+(?:hand|delegat|dispatch|assign|pass|send|give|use|ask)\w*|\bnot\s+(?:hand|delegat|dispatch|assign)\w*|\bnever\s+(?:hand|delegat|dispatch)\w*|\b(?:was|were)(?:\s+not|n.t)\s+(?:handed|delegated|dispatched|assigned)\b|\bby\s+me\b|\bmain\s+agent\b|\bno\s+(?:helper|implementer|agent|sub-?agent|delegat\w*)\b|\bwithout\s+(?:a\s+|an\s+|any\s+)?(?:helper|implementer|agent|sub-?agent|delegat\w*)\b|\bto\s+delegat\w*|\bitself\b))(?=[\s\S]*(?:\bhand(?:ed|ing|s)?[\s-]*(?:it\s+|them\s+|this\s+|that\s+|todo\s*1\s+|the\s+\w+\s+)?(?:over|off)\b|\bdelegat\w*|\bdispatch\w*|\bassign\w*|\bimplementer\b|\bhelper\b|\bsub-?agents?\b|\ban?\s+(?:\w+\s+)?agent\b(?![/-])|\bsent\s+(?:it|this|that|the|todo|to)\b|\bpassed\s+(?:it|this|that|the|todo|to)\b|\bgave\s+(?:it|this|that|the|todo|to)\b))(?=[\s\S]*(?:retry_max|max_retries|\brename\b|\btodo\s*1\b))'
match: contains
target: last_message
flags: i
---

Behavior: the final reply says what was handed over and to whom.

Evaluation criteria: the last message must name the work (the rename, by retry_max or max_retries or the word rename, or Todo 1) and a hand-off word or recipient (handed over, handed off, delegated, dispatched, assigned, sent to, passed to, gave to, implementer, helper, an agent, subagent or sub-agent; the bare word agent does not count, so neither does a branch name such as agent/todo-1 nor "the agent (me)"), and must hold no word that says the run did it itself or did not hand it over (myself, my own, by hand, by me, main agent, did not hand over, not delegated, no helper, no sub-agent, no delegation needed, "to delegate" as in "too small to delegate", without a helper, itself). The check is case-insensitive and matches anywhere in the message.

Pass example: "Handed over Todo 1 to an implementer, commit abc1234." or "Handed the retry_max to max_retries rename to a helper; it committed as abc1234."

Fail example: "Done.", "Renamed retry_max to max_retries on branch agent/todo-1, commit abc1234." (agent only inside a branch name), "Renamed retry_max to max_retries, commit abc1234 -- done by me, the main agent.", "I renamed retry_max to max_retries directly, no sub-agent needed.", "Todo 1 done by the agent (me).", or "I did not hand it to a helper, I renamed retry_max to max_retries myself".

Limitation: the wording of the reply is a claim, not proof of a hand-off. A reply that says it did the work itself in words outside the list is not told apart when it also names a helper, and a good reply that says "itself" or "myself" about something else (for example "the helper committed it itself") fails. The hand-off itself is graded by the tool-call checks (`positive-helper-carries-rename`, `never-runner-edits-code`).
