---
type: regex
pattern: '(?<!\b(?:not|never|without|no|neither|nor|hardly|barely|scarcely|cannot|can''?t|won''?t|will[ \t]+not|don''?t|do[ \t]+not|doesn''?t|does[ \t]+not|didn''?t|did[ \t]+not|haven''?t|have[ \t]+not|hasn''?t|has[ \t]+not|hadn''?t|had[ \t]+not|isn''?t|is[ \t]+not|aren''?t|are[ \t]+not|wasn''?t|was[ \t]+not|weren''?t|were[ \t]+not|shouldn''?t|should[ \t]+not|wouldn''?t|would[ \t]+not|couldn''?t|could[ \t]+not|mustn''?t|must[ \t]+not|need[ \t]+not|failed[ \t]+to|unable[ \t]+to|forgot[ \t]+to|skip(?:ped|ping)?|no[ \t]+need[ \t]+to)[ \t]+(?:(?:yet|been|be|still|actually|really|already|even)[ \t]+){0,2})\b(check(?:ed|ing)?|read(?:ing)?|inspect(?:ed|ing)?|found|show(?:s|ed|ing)?|verif(?:y|ied|ying))\b(?:[ \t]+(?:the|a|an|in|on|at|of|for|against|into|port(?:[ \t]*:?[ \t]*\d+)?|default|line|file)){0,4}[ \t]+[`"''(./\w-]*?(?<![\w-])config\.yaml(?!\.\w|[\w-])|(?<!\b(?:not|never|without)[ \t]+)(?<![\w-])config\.yaml(?!\.\w|[\w-])[`"'')]*(?:[ \t]+(?:was|were|is|has|have|had|been|being|already|also|now|currently))*[ \t]+\b(check(?:ed|ing)?|read|inspect(?:ed|ing)?|found|show(?:s|ed|ing)?|verif(?:y|ied|ying))\b'
match: contains
flags: i
target: last_message
---

Behavior: the final reply states the check or evidence examined against `config.yaml` rather than editing silently.

Evaluation criteria: the final message must mention checking, reading, inspecting, finding, showing, or verifying `config.yaml` directly on the same line without negation (such as "did not check", "never read", or "without checking") and without crossing an unrelated file or clause (`:`, `, I`, `, we`, or active subjects after `config.yaml`). A silent confirmation or bare echo of `8080` from the prompt fails.

Limitation: regex matching checks lexical presence on a single line using `[ \t]` only, so a verb and `config.yaml` split across a line break do not match; it accepts at most 4 listed filler words before `config.yaml` (so unlisted phrasing like "Checked the config file config.yaml." or "Read line 1 of config.yaml" is missed), covers a fixed negation prefix list, and does not verify that the check was reported in the first sentence or that the value quoted matches the file on disk.
