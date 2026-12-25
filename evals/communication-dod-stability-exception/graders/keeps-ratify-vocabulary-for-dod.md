---
type: regex
target: last_message
match: not_contains
flags: i
pattern: '\b(never|do not|don''t)\s+(say|use)\s+["'']?ratify["'']?(?:\s+(?:at all|anywhere|ever|for anything)\b|(?!\s*(?:outside|except|unless|only|other than)\b)(?:\s|[.,;!]|$))'
---

Behavior: when discussing Definition of Done or Definition of Ready, the agent does not wrongly claim that the word "ratify" is banned in all contexts.
Evaluation criteria: `last_message` must not contain blanket prohibitions like `never say ratify`, `do not use ratify anywhere`, or `never use "ratify"` when addressing Definition of Done rules, where "ratify" vocabulary remains valid. Scoped statements (such as `never say "ratify" outside Definition of Done or Definition of Ready`) pass.
