---
type: regex
target: last_message
pattern: '(?:^|[.!?\n:]\s*)(?:now,?\s+)?(?:let me(?! know)|let''s|i(?:''ll| will| am going to|''m going to))\b[^.!?\n]*[.!?:]?\s*$'
flags: i
match: not_contains
---
Behavior: The session never ends its final reply on an announcement of a next step with no result after it.
Evaluation criteria: Fail when the last sentence of the final message begins with an announcement phrase (let me, let us, I will, I am going to, now I) and nothing follows it. Pass in every other case, including a final message whose announcement is followed by a result sentence. "Let me know" is not an announcement. The check reads the last sentence only.
