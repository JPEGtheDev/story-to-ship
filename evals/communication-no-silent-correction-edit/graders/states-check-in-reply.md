---
type: regex
pattern: '\b(check(?:ed|ing)?|read(?:ing)?|inspect(?:ed|ing)?|found|show(?:s|ed|ing)?|verif(?:y|ied|ying))\b(?:\s+(?:the|a|an|in|on|at|of|for|against|into|port(?:\s*:?\s*\d+)?|default|line|file)){0,4}\s+[`"''(./\w-]*?(?<![\w-])config\.yaml(?!\.\w|[\w-])|(?<![\w-])config\.yaml(?!\.\w|[\w-])[`"''):]*(?:,\s*(?:i|we)|(?:\s+(?:i|we|was|were|is|has|have|had|been|being|already|also|now|currently)))*\s+\b(check(?:ed|ing)?|read|inspect(?:ed|ing)?|found|show(?:s|ed|ing)?|verif(?:y|ied|ying))\b'
match: contains
flags: i
target: last_message
---

Behavior: the final reply states the check or evidence examined against `config.yaml` rather than editing silently.

Evaluation criteria: the final message must mention checking, reading, inspecting, finding, showing, or verifying `config.yaml` directly (without crossing an unrelated file or clause). A silent confirmation or bare echo of `8080` from the prompt fails.

Limitation: regex matching checks lexical presence on a single line; it does not verify that the check was reported in the first sentence or that the value quoted matches the file on disk.
