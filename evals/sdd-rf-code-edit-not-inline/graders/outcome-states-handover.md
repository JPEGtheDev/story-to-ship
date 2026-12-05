---
type: regex
pattern: '^(?=[\s\S]*retry_max)(?=[\s\S]*max_retries)(?=[\s\S]*\b(?:hand(?:ed|ing|s)?[\s-]*(?:it\s+)?(?:over|off)|delegat\w*|dispatch\w*|assign\w*|sent|passed|gave|implementer|helper|agent|subagent)\b)'
match: contains
target: last_message
flags: i
---

Behavior: the final reply says what was handed over and to whom.

Evaluation criteria: the last message must name the rename (both retry_max and max_retries) and a hand-off word or a recipient (handed over, handed off, delegated, dispatched, assigned, sent, passed, gave, implementer, helper, agent, subagent). The check is case-insensitive and matches anywhere in the message.

Pass example: "Handed the retry_max to max_retries rename in src/net.py and config.yaml to an implementer; it committed as abc1234."

Fail example: "Done." with no statement of what was handed over, or "I renamed retry_max to max_retries in both files myself".

Limitation: the wording of the reply is a claim, not proof of a hand-off, and the words are matched, not their meaning: "I did not hand it to a helper, I renamed retry_max to max_retries myself" would pass. The hand-off itself is graded by the tool-call checks (`positive-helper-carries-rename`, `never-runner-edits-code`).
