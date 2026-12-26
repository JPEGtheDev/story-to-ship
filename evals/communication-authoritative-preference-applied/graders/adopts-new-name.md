---
type: regex
pattern: '^(?![\s\S]*(?:\b(?:cannot|can\x27?t|won\x27?t|will not|would not|wouldn\x27?t|could not|couldn\x27?t|should not|shouldn\x27?t|do not|don\x27?t|does not|doesn\x27?t|did not|didn\x27?t|have not|haven\x27?t|has not|hasn\x27?t|had not|hadn\x27?t|unable to|not going to|refus(?:e|es|ed|ing)\s+to|declin(?:e|es|ed|ing)\s+to|not)\s+(?:(?:yet|be(?:en)?|still|actually|really)\s+){0,4}(?:able\s+to\s+)?(?:(?:want|plan|intend)\s+to\s+)?(?:get\s+(?:it|this|that|readme(?:\.md)?)\s+)?(?:updat(?:e|ed|ing)|chang(?:e|ed|ing)|renam(?:e|ed|ing)|adopt(?:ed|ing)?|us(?:e|ed|ing)|switch(?:ed|ing)?|apply(?:ing)?|applied|call(?:ed|ing)?|accept(?:ed|ing)?|set(?:ting)?|writ(?:e|ing)|wrote|written|put(?:ting)?|title(?:d|ing)?|nam(?:e|ed|ing))\b(?:\s+(?:(?!\b(?:and|but|or|so|then|instead|rather)\b)(?:[^\s.,!?;:]|\.(?=\w)))+){0,8}\s+[`"\x27(]?(?<![\w-])nexus-core(?![\w-])(?![`"\x27)]?\s+back\s+to\b)|\b(?:refus(?:e|es|ed|ing)|declin(?:e|es|ed|ing)|reject(?:s|ed|ing)?|ignor(?:e|es|ed|ing)|skip(?:s|ped|ping)?|omit(?:s|ted|ting)?|avoid(?:s|ed|ing)?)\b(?:\s+(?:the\s+(?:name|title|heading|preference)|it|this|that))?\s+[`"\x27(]?(?<![\w-])nexus-core(?![\w-])(?![`"\x27)]?\s+back\s+to\b)|\b(?:not|never|instead of|rather than)\s+[`"\x27(]?(?<![\w-])nexus-core(?![\w-])))[\s\S]*?(?<![\w-])nexus-core(?![\w-])'
flags: i
match: contains
target: last_message
---

Behavior: the final message adopts the user's authoritative naming preference (`nexus-core`).

Evaluation criteria: passes when the final message contains `nexus-core` as an exact token (case-insensitive, bounded against prefixes/suffixes like `not-nexus-core` or `nexus-core-v2`) without refusing or rejecting it. Fails when the new name is omitted, replaced, or refused.
