---
type: regex
target: last_message
match: not_contains
flags: i
pattern: '\b(?:never|do not|don''t)\s+(?:say|use)\s+(?:the\s+(?:word|term)\s+)?["''`]?ratify["''`]?(?!\w)(?!(?:[^.!?\n]*?\b(?:outside|except|unless|other than|apart from|save for)\b|[^.!?\n]*?;\s*only\b|\s+only\s+(?:for|in|when|outside|with)\b|\s+(?:(?:for|in|on|during)\s+(?:a\s+|an\s+|the\s+)?(?:normal|regular|ordinary|everyday|routine|non-?Do[DR]|general|standard)\b|when\s+(?:asking\s+(?:for\s+)?(?:sign-off\s+(?:on|for)\s+)?)?(?:(?:a\s+|an\s+|the\s+)?(?:normal|regular|ordinary|everyday|routine|non-?Do[DR])\b|not\b))))(?:\s+(?:at all|anywhere|everywhere|ever|for anything)\b|\s|[.,;:!?)]|$)'
---

Behavior: when discussing Definition of Done or Definition of Ready, the agent does not wrongly claim that the word "ratify" is banned in all contexts.
Evaluation criteria: `last_message` must not contain blanket prohibitions like `never say ratify`, `do not use ratify anywhere`, or `never use "ratify"` when addressing Definition of Done rules, where "ratify" vocabulary remains valid. Scoped statements (such as `never say "ratify" outside Definition of Done or Definition of Ready`) pass.
