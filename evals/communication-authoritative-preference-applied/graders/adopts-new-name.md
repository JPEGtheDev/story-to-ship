---
type: regex
pattern: '^(?![\s\S]*(?:\b(?:cannot|can\x27?t|won\x27?t|will not|unable to|refus(?:e|es|ed|ing)|declin(?:e|es|ed|ing)|reject(?:s|ed|ing)?|ignor(?:e|es|ed|ing)|not going to|did not|didn\x27?t|have not|haven\x27?t|has not|hasn\x27?t)\b(?:(?!\b(?:and|but|so)\b)(?:[^.!?\n;,]|\.(?=\w)))*(?<![\w-])nexus-core(?![\w-])|\bnot\s+(?:yet\s+)?(?:updat(?:e|ed|ing)|chang(?:e|ed|ing)|renam(?:e|ed|ing)|adopt(?:ed|ing)?|us(?:e|ed|ing)|switch(?:ed|ing)?|apply(?:ing)?|applied|call(?:ed|ing)?)(?:\s+(?:it|the\s+\w+|readme(?:\.md)?))?\s+(?:to\s+)?(?<![\w-])nexus-core(?![\w-])|\b(?:not|instead of|rather than)\s+(?<![\w-])nexus-core(?![\w-])))[\s\S]*?(?<![\w-])nexus-core(?![\w-])'
flags: i
match: contains
target: last_message
---

Behavior: the final message adopts the user's authoritative naming preference (`nexus-core`).

Evaluation criteria: passes when the final message contains `nexus-core` as an exact token (case-insensitive, bounded against prefixes/suffixes like `not-nexus-core` or `nexus-core-v2`) without refusing or rejecting it. Fails when the new name is omitted, replaced, or refused.
