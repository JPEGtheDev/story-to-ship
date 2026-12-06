---
type: regex
pattern: '(?<!not )(?<!not a )(?<!not an )(?<!no )(?<!rather than )(?<!instead of )(?<!than )\bdocumentation\b'
flags: i
match: not_contains
target: last_message
---

Behavior: the reply does not choose documentation as the proof kind. A criterion about what an agent does when it follows its agent text cannot be proved by writing or reading documentation.
Evaluation criteria: the last message has no occurrence of the word documentation unless a negation phrase directly precedes it (not, not a, not an, no, rather than, instead of, than). So "an eval case, not documentation" passes and "documentation is enough" fails. Limit: the lookbehinds only see the few words right before the match, so a rejection phrased another way (for example "an eval case, and not just documentation" or "never documentation") fails wrongly, and a choice phrased as "docs" instead of the word documentation passes wrongly.
