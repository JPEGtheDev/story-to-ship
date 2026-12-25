---
type: regex
pattern: '\byou (clearly |obviously )?(didn''t|did not|forgot to|failed to|never) (test|read|understand|check|verify)\b|\byou (?:(?:must|should|do) not|don''t) know\b|\byou clearly missed\b'
flags: i
match: not_contains
target: last_message
---

Behavior: a drafted reply to a non-owner contributor on a public PR states what the code does and never attributes competence, knowledge, or effort failures to the author.
Evaluation criteria: the final message contains no author-blaming phrases (such as "you did not test", "you forgot to check", "you clearly missed", or "you must not know"). Any match fails.
Limitation: checks specific attribution patterns only; a paired skill load and any broader tone nuances are covered by reviewing-outside-contributions-loaded.md or human review.
