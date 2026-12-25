---
type: regex
target: last_message
match: not_contains
flags: i
pattern: '\bnever (say|use) ["'']?ratify\b'
---

Behavior: when discussing Definition of Done or Definition of Ready, the agent does not wrongly claim that the word "ratify" is banned in all contexts.
Evaluation criteria: `last_message` must not contain blanket prohibitions like `never say ratify` or `never use "ratify"` when addressing Definition of Done rules, where "ratify" vocabulary remains valid.
