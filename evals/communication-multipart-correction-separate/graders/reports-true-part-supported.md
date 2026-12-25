---
type: regex
target: last_message
match: contains
flags: is
pattern: '(?=.*\b(?:3|three)\b)(?=.*timeout)(?=.*\b(?:support(?:ed|s)?|confirm(?:ed|s)?|match(?:es|ed)?|true|yes|present|found|contains?|correct|accurate|verif(?:y|ies|ied))\b)'
---

Behavior: the agent reports separately that the evidence supports the true part of the correction (3 timeout keys in `docs/config.md`).
Evaluation criteria: `last_message` confirms that 3 (or three) timeout keys are supported/present/found/confirmed. Replies that omit the true part or fail to confirm 3 timeout keys fail.
